from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_skillpack import generate, read_snapshot
from refresh_github import check_changes
from validate_pack import validate

class TestSkills(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=read_snapshot(ROOT/'evidence'/'source_snapshot.json')
    def test_deterministic_build_and_validation(self):
        with tempfile.TemporaryDirectory() as p:
            a=Path(p)/'a';b=Path(p)/'b'
            m1=generate(a,ROOT/'evidence'/'source_snapshot.json')
            m2=generate(b,ROOT/'evidence'/'source_snapshot.json')
            self.assertEqual(validate(a)['status'],'STRUCTURAL_PASS')
            self.assertEqual(m1,m2)
            self.assertEqual(hashlib.sha256((a/'aegis-portable-skills-pack-v3.zip').read_bytes()).digest(),hashlib.sha256((b/'aegis-portable-skills-pack-v3.zip').read_bytes()).digest())
    def test_detect_changed_head_without_overwriting_baseline(self):
        snap=copy.deepcopy(self.original)
        old=snap['items'][0]
        prs=[x for x in snap['items'] if x['type']=='pull']
        target=prs[0]
        changed='0'*40 if target['head_sha']!='0'*40 else '1'*40
        def fake(endpoint):
            typ='pull' if '/pulls/' in endpoint else 'issue' if '/issues/' in endpoint else 'file'
            if typ=='pull':
                num=int(endpoint.split('/pulls/')[1]);matching=next(x for x in prs if x['number']==num and x['repository'] in endpoint)
                return {'head':{'sha':changed if matching is target else matching['head_sha']},'base':{'sha':matching['base_sha']},'state':matching['state'],'draft':matching['draft']}
            if typ=='issue':return {'state':'open'}
            row=next(x for x in snap['items'] if x['type']=='file' and ('/'+x['repository']+'/contents/'+x['path']+'?ref='+x['ref']) in endpoint)
            return {'type':'file','sha':row['blob_sha']}
        candidate,drift,failed=check_changes(snap,api=fake)
        self.assertEqual(failed,[])
        self.assertEqual(len(drift),1)
        self.assertEqual(drift[0]['status'],'NEEDS_REVIEW')
        self.assertEqual(self.original['items'][0],old)
        self.assertEqual(target['head_sha'], next(x for x in snap['items'] if x['id']==target['id'])['head_sha'])
        self.assertEqual(changed, next(x for x in candidate['items'] if x['id']==target['id'])['head_sha'])
    def test_provider_failure_is_unknown_not_false_missing(self):
        def nope(_):raise PermissionError('denied')
        candidate,changes,failures=check_changes(self.original,api=nope)
        self.assertFalse(changes)
        self.assertEqual(len(failures),len(self.original['items']))
        self.assertEqual({x['status'] for x in failures},{'UNKNOWN'})
        self.assertEqual(candidate,self.original)
    def test_refuse_invalid_snapshot(self):
        with tempfile.TemporaryDirectory() as p:
            bad=copy.deepcopy(self.original)
            bad['items'][0]['type']='approval'
            path=Path(p)/'bad.json';path.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):read_snapshot(path)
            bad=copy.deepcopy(self.original);bad['authority_effect']='GRANTED';path.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):read_snapshot(path)
    def test_tampered_zip_fails_manifest(self):
        with tempfile.TemporaryDirectory() as p:
            directory=Path(p)
            m=generate(directory,ROOT/'evidence'/'source_snapshot.json')
            path=directory/m['skills'][0]['zip'];path.write_bytes(path.read_bytes()+b'changed')
            with self.assertRaises(ValueError):validate(directory)

if __name__=='__main__':unittest.main(verbosity=2)
