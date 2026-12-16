#!/usr/bin/env python3
"""Read-only GitHub HEAD/blob refresh. Writes a candidate + drift; never auto-admits.

Requires network access to api.github.com. Optional GITHUB_TOKEN read from environment
and never persisted. Does not call mutation endpoints or run any issue/PR body.
"""
from __future__ import annotations
import argparse
import copy
import json
import os
from pathlib import Path
import re
import urllib.request
import urllib.error
from build_skillpack import read_snapshot, SHA40

BASE='https://api.github.com'

def api_get(endpoint):
    headers={'Accept':'application/vnd.github+json','User-Agent':'AEGIS-Skills-ReadOnly/2','X-GitHub-Api-Version':'2022-11-28'}
    token=os.environ.get('GITHUB_TOKEN','')
    if token: headers['Authorization']='Bearer '+token
    req=urllib.request.Request(BASE+endpoint,headers=headers,method='GET')
    with urllib.request.urlopen(req,timeout=25) as resp:
        return json.load(resp)

def identity(item, api=api_get):
    repo=item['repository']
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):
        raise ValueError('INVALID_REPO')
    typ=item['type']
    if typ=='pull':
        payload=api('/repos/'+repo+'/pulls/'+str(int(item['number'])))
        return {'head_sha':payload['head']['sha'],'base_sha':payload['base']['sha'],'state':payload['state'],'draft':payload['draft']}
    if typ=='issue':
        payload=api('/repos/'+repo+'/issues/'+str(int(item['number'])))
        if 'pull_request' in payload: raise ValueError('ISSUE_IS_PR')
        return {'state':payload['state']}
    if typ=='file':
        path=item['path']
        if '..' in Path(path).parts or path.startswith('/') or '?' in path or '#' in path:
            raise ValueError('INVALID_PATH')
        ref=item['ref']
        payload=api('/repos/'+repo+'/contents/'+path+'?ref='+ref)
        if payload.get('type')!='file' or not SHA40.fullmatch(payload.get('sha','')):
            raise ValueError('BAD_FILE_RESPONSE')
        return {'blob_sha':payload['sha']}
    raise ValueError('INVALID_KIND')

def check_changes(snapshot,api=api_get):
    candidate=copy.deepcopy(snapshot)
    changes=[];failed=[]
    for obj in candidate['items']:
        try:
            new=identity(obj,api)
            changes.extend({'id':obj['id'],'field':k,'old':obj.get(k),'new':v,'status':'NEEDS_REVIEW'}
                           for k,v in new.items() if obj.get(k)!=v)
            # Only update candidate observations when all fields pass shape validation.
            if any(k.endswith('_sha') and not SHA40.fullmatch(v) for k,v in new.items()):
                raise ValueError('INVALID_SHA_RESPONSE')
            obj.update(new)
        except Exception as e:
            failed.append({'id':obj.get('id'),'status':'UNKNOWN','reason':type(e).__name__})
    return candidate,changes,failed

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--snapshot',default=str(Path(__file__).resolve().parents[1]/'evidence'/'source_snapshot.json'))
    ap.add_argument('--out',default=str(Path(__file__).resolve().parents[1]/'dist'/'refresh-candidate.json'))
    args=ap.parse_args()
    prev=read_snapshot(args.snapshot)
    candidate,changes,failed=check_changes(prev)
    if failed:
        report={'status':'UNKNOWN_INCOMPLETE','changes':changes,'failed':failed,'base_snapshot_unchanged':True}
        Path(args.out).with_suffix('.drift.json').write_text(json.dumps(report,indent=2)+'\n')
        raise SystemExit('SOURCE_REFRESH_INCOMPLETE: baseline unchanged')
    dest=Path(args.out);dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(candidate,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    dest.with_suffix('.drift.json').write_text(json.dumps({'status':'NEEDS_REVIEW' if changes else 'UNCHANGED','changes':changes,'failed':[],'base_snapshot_unchanged':True},indent=2)+'\n')
    print(json.dumps({'status':'NEEDS_REVIEW' if changes else 'UNCHANGED','changed_fields':len(changes),'candidate':str(dest),'baseline_modified':False}))

if __name__=='__main__':main()
