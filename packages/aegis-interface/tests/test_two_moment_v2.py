"""Exact two-moment normal form: source-bound mathematical expansion tests."""
from __future__ import annotations

import copy
from fractions import Fraction as F
import hashlib
import json
import random
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aegis_interface import math_rh as math

FIXTURE = Path(__file__).parent / 'fixtures' / 'two_moment_mixed_v2.json'
RECEIPT = Path(__file__).parent / 'fixtures' / 'receipts' / 'two_moment_mixed_v2_receipt.json'
NODE = ROOT / 'tools' / 'mira_rh_node' / 'verify.js'


def request(P):
    return {'schema': math.SCHEMA, 'kind': 'two_moment_polynomial',
            'statement': {'coefficients_s_ascending': [math.fmt(v) for v in P]}}


class TwoMomentNormalFormV2Tests(unittest.TestCase):
    def test_exact_mixed_fixture(self):
        r = math.compile_statement(json.loads(FIXTURE.read_text()))
        c = r['checked']
        self.assertEqual(c['P_s_ascending'], ['0','-1','1','-1','1'])
        self.assertEqual(c['E_u_ascending'], ['5/4','1'])
        self.assertEqual(c['O_u_ascending'], ['1'])
        self.assertEqual(c['reflection_class'], 'MIXED')
        self.assertTrue(math.verify_receipt(r))
        self.assertEqual(r,json.loads(RECEIPT.read_text()))
        self.assertFalse(r['lean_kernel_checked'])
        self.assertFalse(r['riemann_hypothesis_proven'])

    def test_previous_even_counterexample_now_covered(self):
        P = (F(0),F(-1),F(1))
        c = math.compile_statement(request(P))['checked']
        self.assertEqual(c['E_u_ascending'], ['1'])
        self.assertEqual(c['O_u_ascending'], ['0'])
        self.assertEqual(c['reflection_class'], 'EVEN')
        with self.assertRaises(math.ProofHold):
            math.compile_statement({'schema':math.SCHEMA,'kind':'reflection_polynomial',
               'statement':{'coefficients_s_ascending':['0','-1','1']}})

    def test_previous_odd_included(self):
        prior = json.loads((Path(__file__).parent/'fixtures'/'v7_reflection.json').read_text())
        P = math.poly(prior['statement']['coefficients_s_ascending'])
        old_R = math.inverse_normal_form(P)
        even,odd = math.inverse_two_moment(P)
        self.assertEqual(even,(F(0),))
        self.assertEqual(odd,old_R)
        c = math.compile_statement(request(P))['checked']
        self.assertEqual(c['reflection_class'],'ODD')

    def test_polynomial_moment_counterexamples(self):
        for P in [(F(1),), (F(0),F(1)),(F(1),F(-1)),(F(0),)]:
            with self.subTest(P=P):
                with self.assertRaises(math.ProofHold):
                    math.compile_statement(request(P))

    def test_rand_exact_both_parities(self):
        rng = random.Random(20261120)
        for n in range(500):
            dE=rng.randrange(1,15);dO=rng.randrange(1,15)
            E=math.trim(tuple(F(rng.randrange(-30,31),rng.randrange(1,11)) for _ in range(dE)))
            O=math.trim(tuple(F(rng.randrange(-30,31),rng.randrange(1,11)) for _ in range(dO)))
            if E == (F(0),) and O == (F(0),):
                E=(F(1),)
            P=math.forward_two_moment(E,O)
            e,o=math.inverse_two_moment(P)
            self.assertEqual((e,o),(E,O))
            self.assertEqual(math.ev(P,F(0)),0)
            self.assertEqual(math.ev(P,F(1)),0)
            if len(P)<=65:
                r=math.compile_statement(request(P))
                self.assertTrue(math.verify_receipt(r))
                self.assertFalse(r['riemann_hypothesis_proven'])

    def test_reflection_even_odd_relation(self):
        rng=random.Random(471)
        for _ in range(100):
            E=(F(rng.randrange(-9,10)),F(rng.randrange(-9,10)))
            O=(F(rng.randrange(-9,10)),F(rng.randrange(-9,10)))
            P=math.forward_two_moment(E,O)
            Pr=math.compose(P,(F(1),F(-1)))
            sum_=math.add(P,Pr)
            diff_=math.add(P,tuple(-x for x in Pr))
            self.assertEqual(sum_,tuple(2*x for x in math.forward_two_moment(E,(F(0),))))
            self.assertEqual(diff_,tuple(2*x for x in math.forward_two_moment((F(0),),O)))

    def test_tamper_even_rehashed_fails(self):
        r=json.loads(RECEIPT.read_text())
        r['checked']['E_u_ascending'][0]='9/4'
        r['receipt_sha256']=hashlib.sha256(math.canonical({k:v for k,v in r.items() if k!='receipt_sha256'})).hexdigest()
        with self.assertRaises(math.ProofHold):math.verify_receipt(r)

    def test_tamper_reflection_class_rehashed_fails(self):
        r=json.loads(RECEIPT.read_text());r['checked']['reflection_class']='ODD'
        r['receipt_sha256']=hashlib.sha256(math.canonical({k:v for k,v in r.items() if k!='receipt_sha256'})).hexdigest()
        with self.assertRaises(math.ProofHold):math.verify_receipt(r)

    def test_tamper_authority_rehashed_fails(self):
        r=json.loads(RECEIPT.read_text());r['lean_kernel_checked']=True
        r['receipt_sha256']=hashlib.sha256(math.canonical({k:v for k,v in r.items() if k!='receipt_sha256'})).hexdigest()
        with self.assertRaises(math.ProofHold):math.verify_receipt(r)

    def test_wrong_kind_rejected(self):
        r=json.loads(FIXTURE.read_text());r['kind']='riemann_hypothesis'
        with self.assertRaises(math.ProofHold):math.compile_statement(r)

    def test_node_independent_receipt_replay(self):
        p=subprocess.run(['node',str(NODE),str(RECEIPT)],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertIn('RH_OPEN',p.stdout)

    def test_node_tampered_both_components_rehashed_fails(self):
        import tempfile
        r=json.loads(RECEIPT.read_text())
        r['checked']['O_u_ascending'][0]='7'
        r['receipt_sha256']=hashlib.sha256(math.canonical({k:v for k,v in r.items() if k!='receipt_sha256'})).hexdigest()
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'rehashed_forgery.json';f.write_text(json.dumps(r))
            p=subprocess.run(['node',str(NODE),str(f)],capture_output=True,text=True)
            self.assertEqual(p.returncode,2)
            self.assertIn('HOLD_TWO_MOMENT_REPLAY',p.stderr)


if __name__=='__main__':unittest.main()
