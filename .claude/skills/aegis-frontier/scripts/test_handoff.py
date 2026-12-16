"""Offline handoff export regression tests. No external store or agent runs."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from audit import CHECKS, Invalid, handoff_audit

NOW = dt.datetime(2026, 12, 15, 1, tzinfo=dt.timezone.utc)
URL = 'https://linear.app/aegis-omega/issue/TAR-12/deploy-department-level-autonomous-agent-operating-model'


def fixture():
    return dict(schema='aegis.handoff.v1', checkpoint_id='TAR-12:fixture-2',
                previous_checkpoint_sha256='a'*64,task_id='TAR-12',canonical_url=URL,
                source_version='fixture-revision',observed_at='2026-12-15T00:30:00Z',
                actor='fixture',host='fixture',objective='Resume read-only work',
                acceptance=['recheck pinned source'],scope='synthetic read-only',target='fixture',
                source_refs=['fixture-ref'],authority_effect='NONE',constraints=['read only','no spend'],
                action='inspect',result='fixture result',claims=[{'id':'C1','claim':'fixture',
                'status':'OPEN','evidence_ref':None}],failures=[],obligations=['fresh readback'],
                next_step='inspect source',expected_result='source matches',falsifier='changed source',
                checklist={k:{'state':'UNKNOWN','evidence_ref':None} for k in CHECKS},
                storage_status='STORAGE_UNCONFIRMED')


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'handoff.json';self.record=fixture()
    def write(self, record=None, raw=None):
        if raw is None: raw=json.dumps(self.record if record is None else record).encode()
        self.path.write_bytes(raw);return hashlib.sha256(raw).hexdigest()
    def verify(self, **changes):
        digest=hashlib.sha256(self.path.read_bytes()).hexdigest()
        args=dict(expected_sha256=digest,task_id='TAR-12',canonical_url=URL,
                  source_version='fixture-revision',previous_sha256='a'*64,now=NOW)
        args.update(changes);return handoff_audit(self.path,**args)
    def reject(self,reason,**changes):
        with self.assertRaisesRegex(Invalid,reason):self.verify(**changes)
    def test_valid_no_authority(self):
        self.write();r=self.verify();self.assertEqual(r['resume_disposition'],'REVIEW_READ_ONLY');self.assertFalse(r['claims_verified']);self.assertFalse(r['storage_readback_verified']);self.assertFalse(r['operational_admission'])
    def test_wrong_digest(self):self.write();self.reject('HANDOFF_DIGEST_MISMATCH',expected_sha256='b'*64)
    def test_wrong_task(self):self.write();self.reject('TASK_OR_LOCATOR_MISMATCH',task_id='TAR-11')
    def test_wrong_locator(self):self.write();self.reject('TASK_OR_LOCATOR_MISMATCH',canonical_url='https://example.org/other')
    def test_wrong_version(self):self.write();self.reject('SOURCE_VERSION_MISMATCH',source_version='new')
    def test_wrong_predecessor(self):self.write();self.reject('PREDECESSOR_MISMATCH',previous_sha256='b'*64)
    def test_genesis(self):self.record['previous_checkpoint_sha256']=None;self.write();self.assertEqual(self.verify(previous_sha256='GENESIS')['status'],'VERIFIED')
    def test_stale(self):self.record['observed_at']='2026-12-13T00:00:00Z';self.write();self.reject('STALE_OR_FUTURE_HANDOFF')
    def test_future(self):self.record['observed_at']='2026-12-16T00:00:00Z';self.write();self.reject('STALE_OR_FUTURE_HANDOFF')
    def test_invalid_time(self):self.record['observed_at']='2026-12-15';self.write();self.reject('UTC_REQUIRED')
    def test_date_only_z_rejected(self):self.record['observed_at']='2026-12-15Z';self.write();self.reject('UTC_REQUIRED')
    def test_no_self_grant(self):self.record['authority_effect']='ALLOW';self.write();self.reject('AUTHORITY_SELF_ASSERTION')
    def test_missing_next_step(self):self.record['next_step']='';self.write();self.reject('MISSING_HANDOFF_FIELD')
    def test_missing_checks(self):del self.record['checklist']['C12'];self.write();self.reject('CHECKLIST_INCOMPLETE')
    def test_done_requires_evidence(self):self.record['checklist']['C01']['state']='DONE';self.write();self.reject('DONE_WITHOUT_REFERENCE')
    def test_done_is_reported_only(self):self.record['checklist']['C01']={'state':'DONE','evidence_ref':'fixture evidence'};self.write();self.assertEqual(self.verify()['checklist_done_reported'],1);self.assertFalse(self.verify()['claims_verified'])
    def test_verified_requires_reference(self):self.record['claims'][0]['status']='VERIFIED';self.write();self.reject('VERIFIED_CLAIM_WITHOUT_REFERENCE')
    def test_duplicate_claim(self):self.record['claims']*=2;self.write();self.reject('CLAIM_ID_INVALID')
    def test_unknown_field(self):self.record['access_token']='fixture';self.write();self.reject('HANDOFF_SCHEMA_INVALID')
    def test_duplicate_key(self):self.write(raw=b'{"schema":"a","schema":"b"}');self.reject('HANDOFF_JSON_INVALID')
    def test_oversize(self):self.write(raw=b'x'*1048577);self.reject('HANDOFF_SIZE_INVALID')
    def test_symlink(self):self.write();link=self.path.with_name('alias');link.symlink_to(self.path);self.path=link;self.reject('UNSAFE_INPUT')
    def test_missing(self):
        with self.assertRaisesRegex(Invalid,'HANDOFF_UNAVAILABLE'):
            handoff_audit(self.path,expected_sha256='a'*64,task_id='TAR-12',canonical_url=URL,source_version='fixture-revision',previous_sha256='a'*64,now=NOW)
    def test_readback_claim_is_not_verification(self):self.record['storage_status']='READBACK_REPORTED';self.write();self.assertFalse(self.verify()['storage_readback_verified'])
    def test_two_process_resume_and_tamper(self):
        self.record['observed_at']=dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00','Z')
        digest=self.write();cli=[sys.executable,str(Path(__file__).with_name('audit.py')),'handoff',str(self.path),'--expected-sha256',digest,'--task-id','TAR-12','--canonical-url',URL,'--source-version','fixture-revision','--previous-sha256','a'*64]
        first=subprocess.run(cli,capture_output=True,text=True);second=subprocess.run(cli,capture_output=True,text=True)
        self.assertEqual(first.returncode,0,first.stdout+first.stderr);self.assertEqual(second.returncode,0,second.stdout+second.stderr);self.assertEqual(first.stdout,second.stdout)
        self.path.write_bytes(self.path.read_bytes()+b' ');bad=subprocess.run(cli,capture_output=True,text=True)
        self.assertNotEqual(bad.returncode,0);self.assertEqual(json.loads(bad.stdout)['resume_disposition'],'HOLD');self.assertIn('HANDOFF_DIGEST_MISMATCH',bad.stdout)

if __name__=='__main__':unittest.main()
