from __future__ import annotations
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from provider_intake import run
from compose_handoff import compose,verify

class TestHandoff(unittest.TestCase):
    def test_durable_provider_neutral_handoff(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            receipt=d/'github-intake.json'
            run('github',out=receipt,snapshot=ROOT/'evidence/source_snapshot.json')
            h=compose(ROOT/'evidence/source_snapshot.json',[receipt])
            self.assertTrue(verify(h))
            self.assertEqual(h['admission'],'DENIED')
            self.assertEqual(h['knowledge_promotion'],'NOT_PERFORMED')
            self.assertGreater(len(h['historical_source_refs']),10)
            self.assertTrue(all(s['evidence_class']=='SNAPSHOT_METADATA_ONLY' for s in h['historical_source_refs']))
            other=copy.deepcopy(h);other['admission']='GRANTED'
            with self.assertRaises(ValueError):verify(other)
            other=copy.deepcopy(h);other['historical_source_refs'][0]['decision']='CHANGED'
            self.assertFalse(verify(other))
    def test_must_not_use_fake_proof_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);p=d/'r.json'
            r=run('github',out=p,snapshot=ROOT/'evidence/source_snapshot.json')
            r['promotion']='VERIFIED'
            p.write_text(json.dumps(r))
            with self.assertRaises(ValueError):compose(ROOT/'evidence/source_snapshot.json',[p])

if __name__=='__main__':unittest.main()
