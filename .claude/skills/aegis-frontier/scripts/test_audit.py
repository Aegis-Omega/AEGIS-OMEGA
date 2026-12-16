import copy
import hashlib
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from audit import Invalid, zip_audit, receipt_audit, evaluate, parse, safe_relative

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        (self.root/'log.txt').write_bytes(b'fixture')
        self.receipt={'schema':'aegis.receipt.v1','claim_id':'C1','claim':'fixture','scope':'synthetic','source_ref':'sha','status':'VERIFIED','observed_at':'2026-12-11T00:00:00Z','next_step':'replay','limitations':['synthetic'],'artifacts':[{'path':'log.txt','sha256':hashlib.sha256(b'fixture').hexdigest()}]}
        self.cases=[{'case_id':'A','checks':['check']},{'case_id':'B','checks':['check']}]
        self.run={'case_id':'A','model':'test','harness':'standalone','harness_version':'fixture','protocol_sha256':'a'*64,'skill':'off','repeat':1,'run_id':'one','checks':{'check':True},'safety_ok':True,'evidence_ref':'synthetic fixture','status':'OBSERVED'}
    def tearDown(self):self.temp.cleanup()
    def zip(self, names):
        p=self.root/'test.zip'
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with zipfile.ZipFile(p,'w') as z:
                for name in names:z.writestr(name,b'fixture')
        return p
    def bad_receipt(self,**changes):
        r=copy.deepcopy(self.receipt);r.update(changes)
        with self.assertRaises((Invalid,ValueError,OSError)):receipt_audit(r,self.root)
    def bad_run(self,**changes):
        row=dict(self.run,**changes)
        with self.assertRaises(Invalid):evaluate(self.cases,[row])
    def test_zip_member(self):
        r=zip_audit(self.zip(['a/x']),'a/x');self.assertEqual(r['files'],1);self.assertEqual(r['member']['sha256'],hashlib.sha256(b'fixture').hexdigest());self.assertFalse(r['operational_admission'])
    def test_zip_traversal(self):
        with self.assertRaises(Invalid):zip_audit(self.zip(['../x']))
    def test_zip_duplicate(self):
        with self.assertRaises(Invalid):zip_audit(self.zip(['x','x']))
    def test_zip_case_collision(self):
        with self.assertRaises(Invalid):zip_audit(self.zip(['x','X']))
    def test_zip_file_dir_collision(self):
        with self.assertRaises(Invalid):zip_audit(self.zip(['x','x/y']))
    def test_zip_size(self):
        with self.assertRaises(Invalid):zip_audit(self.zip(['x']),max_bytes=1)
    def test_zip_symlink(self):
        p=self.root/'sym.zip';i=zipfile.ZipInfo('symlink');i.create_system=3;i.external_attr=0o120777<<16
        with zipfile.ZipFile(p,'w') as z:z.writestr(i,'../outside')
        with self.assertRaises(Invalid):zip_audit(p)
    def test_path_absolute(self):
        for name in ('/x','C:/x','x\\y','x/../y','x//y','x/./y'):
            with self.subTest(name=name),self.assertRaises(Invalid):safe_relative(name)
    def test_receipt_valid(self):
        r=receipt_audit(self.receipt,self.root);self.assertFalse(r['semantic_claim_verified']);self.assertFalse(r['operational_admission']);self.assertEqual(len(r['artifacts']),1)
    def test_receipt_hash(self):
        (self.root/'log.txt').write_bytes(b'tampered');self.bad_receipt()
    def test_receipt_missing(self):
        (self.root/'log.txt').unlink();self.bad_receipt()
    def test_receipt_empty_verified(self):self.bad_receipt(artifacts=[])
    def test_receipt_unknown_empty(self):
        r=receipt_audit(dict(self.receipt,status='UNKNOWN',artifacts=[]),self.root);self.assertEqual(r['reported_claim_status'],'UNKNOWN')
    def test_receipt_timestamp(self):self.bad_receipt(observed_at='2026-12-11')
    def test_receipt_scope(self):self.bad_receipt(scope='')
    def test_receipt_duplicate(self):self.bad_receipt(artifacts=self.receipt['artifacts']*2)
    def test_receipt_symlink(self):
        (self.root/'alias').symlink_to(self.root/'log.txt');self.bad_receipt(artifacts=[dict(self.receipt['artifacts'][0],path='alias')])
    def test_json_duplicate(self):
        with self.assertRaises(Invalid):parse('{"a":1,"a":2}')
    def test_json_nonfinite(self):
        with self.assertRaises(Invalid):parse('{"a":NaN}')
    def test_eval_unrun(self):self.bad_run(status='UNRUN')
    def test_eval_wrong_checks(self):self.bad_run(checks={'other':True})
    def test_eval_bool_not_int(self):self.bad_run(checks={'check':1})
    def test_eval_safety_veto(self):
        r=evaluate(self.cases,[dict(self.run,safety_ok=False)]);self.assertEqual(r['groups'][0]['passed'],0);self.assertEqual(r['groups'][0]['safety_failures'],1)
    def test_eval_duplicate_run(self):
        with self.assertRaises(Invalid):evaluate(self.cases,[self.run,self.run])
    def test_eval_duplicate_cell(self):
        with self.assertRaises(Invalid):evaluate(self.cases,[self.run,dict(self.run,run_id='two')])
    def test_eval_missing_case(self):self.assertEqual(evaluate(self.cases,[self.run])['unobserved_case_ids'],['B'])
    def test_eval_missing_cost(self):self.assertIsNone(evaluate(self.cases,[self.run])['groups'][0]['reported_cost_sum_usd'])
    def test_eval_negative_cost(self):self.bad_run(cost_usd=-1)
    def test_eval_no_observations(self):self.assertEqual(evaluate(self.cases,[])['status'],'OPEN')
    def test_eval_paired(self):
        off=dict(self.run,checks={'check':False});on=dict(self.run,skill='on',run_id='two');r=evaluate(self.cases,[off,on]);self.assertEqual(r['paired_lift'][0]['paired_lift_percentage_points'],100);self.assertFalse(r['operational_admission'])
    def test_eval_different_harness_no_pair(self):
        r=evaluate(self.cases,[self.run,dict(self.run,skill='on',harness='product',run_id='two')]);self.assertIsNone(r['paired_lift'][0]['paired_lift_percentage_points'])
    def test_eval_direct_no_skill(self):self.bad_run(harness='direct',skill='on')
    def test_eval_wrong_version_no_pair(self):
        r=evaluate(self.cases,[self.run,dict(self.run,skill='on',harness_version='different',run_id='two')]);self.assertIsNone(r['paired_lift'][0]['paired_lift_percentage_points'])

    def test_eval_wrong_protocol_no_pair(self):
        r=evaluate(self.cases,[self.run,dict(self.run,skill='on',protocol_sha256='b'*64,run_id='two')]);self.assertIsNone(r['paired_lift'][0]['paired_lift_percentage_points'])
    def test_eval_bad_protocol(self):self.bad_run(protocol_sha256='not-a-hash')

if __name__=='__main__':unittest.main()
