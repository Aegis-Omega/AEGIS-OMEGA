from __future__ import annotations
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from normalize_export_context import normalize,parse_chatgpt_conversations,parse_claude_conversations

class TestNormalize(unittest.TestCase):
    def test_claude_recognized_and_permission_protected(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            manifest={'version':'1.0','total_files':1,'data_files':[{'category':'conversations','part':0,'filename':'conversations-000.zip','export_url':('https://claude.ai/'+'export/'+'dummy-token')}]}
            (d/'manifest.json').write_text(json.dumps(manifest))
            with zipfile.ZipFile(d/'conversations-000.zip','w') as f:
                f.writestr('conversations.json',json.dumps([{'uuid':'t1','chat_messages':[
                 {'uuid':'m1','sender':'human','text':'We need exact source SHA','created_at':'2026-10-24'},
                 {'uuid':'m2','sender':'assistant','text':'Use key '+('sk'+'-proj-'+'abcdefghijklmnopqrstuvwxy')}]}]))
            output=d/'private'/'context.jsonl'
            r=normalize('claude',output,manifest=d/'manifest.json',archives=d)
            self.assertEqual(r['normalized_records'],2)
            lines=[json.loads(x) for x in output.read_text().splitlines()]
            self.assertEqual([x['role'] for x in lines],['user','assistant'])
            self.assertEqual(lines[1]['parent_ref'],lines[0]['message_ref'])
            self.assertEqual(lines[1]['text'],'Use key [REDACTED_SECRET_OR_CAPABILITY_URL]')
            self.assertEqual(stat.S_IMODE(output.stat().st_mode),0o600)
            self.assertNotIn('token',json.dumps(r))
            with self.assertRaises(FileExistsError):normalize('claude',output,manifest=d/'manifest.json',archives=d)
    def test_chatgpt_mapping(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d); z=d/'chatgpt.zip'
            content=[{'id':'thread1','mapping':{
              'node1':{'parent':None,'message':{'author':{'role':'user'},'create_time':1.0,'content':{'parts':['hello']}}},
              'node2':{'parent':'node1','message':{'author':{'role':'assistant'},'create_time':2.0,'content':{'parts':['world']}}}
            }}]
            with zipfile.ZipFile(z,'w') as f:f.writestr('conversations.json',json.dumps(content))
            r=normalize('chatgpt',d/'private'/'c.jsonl',archive=z)
            self.assertEqual(r['normalized_records'],2)
            rows=[json.loads(x) for x in (d/'private'/'c.jsonl').read_text().splitlines()]
            self.assertEqual(rows[0]['text'],'hello')
            self.assertEqual(rows[1]['text'],'world')
            self.assertEqual(rows[1]['parent_ref'],rows[0]['message_ref'])
    def test_unrecognized_layout_no_claim_of_import(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);z=d/'x.zip'
            with zipfile.ZipFile(z,'w') as f:f.writestr('conversations.json',json.dumps({'not_conversations':42}))
            r=normalize('chatgpt',d/'private'/'c.jsonl',archive=z)
            self.assertEqual(r['normalized_records'],0)
            self.assertEqual(r['status'],'NO_RECOGNIZED_MESSAGES')
    def test_cross_provider_canonical_shape(self):
        claude=parse_claude_conversations([{'uuid':'a','chat_messages':[{'uuid':'1','sender':'human','text':'hello'}]}])[0]
        chatgpt=parse_chatgpt_conversations([{'id':'a','mapping':{'1':{'parent':None,'message':{'author':{'role':'user'},'content':{'parts':['hello']}}}}}])[0]
        self.assertEqual(set(claude),set(chatgpt))
        self.assertEqual(claude['role'],chatgpt['role'])
        self.assertEqual(claude['schema'],chatgpt['schema'])
        self.assertNotEqual(claude['message_ref'],chatgpt['message_ref'])

if __name__=='__main__':unittest.main()
