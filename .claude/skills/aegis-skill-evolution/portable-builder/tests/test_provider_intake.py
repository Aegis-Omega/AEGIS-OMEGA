from __future__ import annotations
import json
import sys
from pathlib import Path
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from provider_intake import inventory_claude_manifest,inventory_archive,inventory_github_snapshot,parse_claude_manifest,run

class TestProviderPortability(unittest.TestCase):
    def test_claude_manifest_reports_missing_without_sending_urls(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            m={'version':'1.0','total_files':2,'created_at':'2026-10-24T01:02:27Z','data_files':[
                {'part':0,'category':'conversations','filename':'conversations-000.zip','export_url':'https://claude.ai/bearer/private-A'},
                {'part':0,'category':'memories','filename':'memories-000.zip','export_url':'https://claude.ai/bearer/private-B'}]}
            (d/'manifest.json').write_text(json.dumps(m))
            with zipfile.ZipFile(d/'conversations-000.zip','w') as z:
                z.writestr('conversations.json','{"messages":[{"text":"AEGIS RH sorryAx Supabase"}]}')
            r=run('claude',out=d/'receipt.json',manifest=d/'manifest.json',archives=d)
            self.assertEqual(r['counts'],{'INDEXED_METADATA_ONLY':1,'MISSING':1})
            self.assertEqual(r['sources'][0]['topic_hits']['formal_rh'],1)
            s=(d/'receipt.json').read_text()
            self.assertNotIn('private-A',s)
            self.assertNotIn('messages',s)
            self.assertNotIn('conversations.json',s)
            self.assertNotIn('bearer',s)
            self.assertEqual(r['promotion'],'NOT_ADMITTED')
    def test_generic_and_chatgpt_same_neutral_contract(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);z=d/'export.zip'
            with zipfile.ZipFile(z,'w') as f:f.writestr('chat.json','{"text":"AEGIS Skills"}')
            for provider in ('chatgpt','generic','codex','other'):
                r=run(provider,out=d/(provider+'.json'),archive=z)
                self.assertEqual(r['schema'],'aegis.provider_neutral_intake.v1')
                self.assertEqual(r['counts']['INDEXED_METADATA_ONLY'],1)
                self.assertEqual(r['sources'][0]['topic_hits']['skills'],1)
                self.assertEqual(r['authority_effect'],'NONE')
    def test_zip_traversal_refused(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);z=d/'unsafe.zip'
            with zipfile.ZipFile(z,'w') as f:f.writestr('../../secrets.txt','danger')
            r=run('generic',out=d/'r.json',archive=z)
            self.assertEqual(r['counts'],{'REJECTED':1})
            self.assertEqual(r['sources'][0]['reason'],'UNSAFE_ZIP_PATH')
    def test_extreme_compression_refused(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);z=d/'bomb.zip'
            with zipfile.ZipFile(z,'w',compression=zipfile.ZIP_DEFLATED) as f:
                f.writestr('bomb.txt',b'0'*1024*1024)
            r=run('generic',out=d/'r.json',archive=z)
            self.assertEqual(r['counts'],{'REJECTED':1})
            self.assertEqual(r['sources'][0]['reason'],'EXCESSIVE_COMPRESSION_RATIO')
    def test_manifest_counts_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d); p=d/'m.json'
            p.write_text(json.dumps({'version':'1.0','total_files':2,'data_files':[{'category':'conversations','filename':'conversations-000.zip','part':0}]}))
            with self.assertRaisesRegex(ValueError,'MANIFEST_COUNT_MISMATCH'):
                parse_claude_manifest(p)
    def test_github_index_not_reverified(self):
        meta,rows=inventory_github_snapshot(ROOT/'evidence/source_snapshot.json')
        self.assertEqual(meta['provider'],'github')
        self.assertGreater(rows[0]['source_count'],10)
        self.assertEqual(rows[0]['status'],'INDEXED_METADATA_ONLY')
        self.assertEqual(rows[0]['data_state'],'UNREVIEWED_CONTEXT')

if __name__=='__main__':unittest.main()
