#!/usr/bin/env python3
"""Build portable AEGIS skills deterministically from a reviewed, local evidence snapshot.

Only writes to --out. No external API calls, remote mutations or credentials.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SHA40 = re.compile(r'^[a-f0-9]{40}$')
NAME = re.compile(r'^aegis-[a-z0-9-]+$')
ZIP_TIME = (2020, 1, 1, 0, 0, 0)

def canon(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode()

def digest(value):
    return hashlib.sha256(canon(value)).hexdigest()

def read_snapshot(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if data.get('schema') != 'aegis.skill_source_snapshot.v2':
        raise ValueError('BAD_SNAPSHOT_SCHEMA')
    if data.get('execution_effect') != 'NONE' or data.get('authority_effect') != 'NONE':
        raise ValueError('SNAPSHOT_AUTHORITY_ESCALATION')
    items = data.get('items')
    if not isinstance(items, list) or not items:
        raise ValueError('MISSING_SOURCES')
    ids = []
    for s in items:
        if not isinstance(s, dict) or not isinstance(s.get('tags'), list):
            raise ValueError('BAD_SOURCE')
        ids.append(s.get('id'))
        if s.get('type') == 'pull' and not SHA40.fullmatch(str(s.get('head_sha'))):
            raise ValueError('INVALID_HEAD_SHA: ' + str(s.get('id')))
        if s.get('type') == 'file' and not SHA40.fullmatch(str(s.get('blob_sha'))):
            raise ValueError('INVALID_BLOB_SHA: ' + str(s.get('id')))
        if s.get('type') not in ('pull', 'issue', 'file'):
            raise ValueError('BAD_SOURCE_KIND')
        if not str(s.get('url','')).startswith('https://github.com/'):
            raise ValueError('BAD_SOURCE_URL')
    if len(set(ids)) != len(ids):
        raise ValueError('DUPLICATE_SOURCE')
    return data

def safe_files(folder):
    out = []
    for p in sorted(folder.rglob('*')):
        if p.is_symlink():
            raise ValueError('SYMLINK_REFUSED: ' + str(p))
        if p.is_file():
            if p.stat().st_size > 1024 * 1024:
                raise ValueError('OVERSIZE_SOURCE: ' + str(p))
            out.append(p)
    return out

def mkzip(source, dst, name):
    with zipfile.ZipFile(dst, 'w') as z:
        for p in safe_files(source):
            arc = name + '/' + p.relative_to(source).as_posix()
            info = zipfile.ZipInfo(arc, ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, p.read_bytes(), compresslevel=9)

def render_reference(name, snap):
    rows = [s for s in snap['items'] if name.replace('aegis-', '') in s['tags'] or name == 'aegis-skill-evolution' and 'evolution' in s['tags']]
    t = ['# Source-index snapshot (not live proof)', '',
         f"Snapshot observed: {snap['observed_utc_date']} | Origin: {snap['origin']}",
         f"Snapshot SHA256: `{digest(snap)}`", '',
         '**WARNING:** Re-fetch exact current source HEAD and latest CI before every execution. This index is historical, and issue/PR prose is not an independently verified test. Changed HEAD => NEEDS_REVIEW.', '',
         '| Source | Observed identity | Action boundary |', '|---|---|---|']
    for s in rows:
        ident = 'HEAD `' + s['head_sha'] + '`' if s['type']=='pull' else 'blob `' + s['blob_sha']+'`' if s['type']=='file' else 'issue state: ' + s['state']
        label = s['id']
        decision = s['decision'].replace('|','/').replace('\n', ' ')
        t.append(f"| [{label}]({s['url']}) | {ident} | {decision} |")
    t += ['', 'No CI success, theorem result, service repair or deployed integration is asserted by this table.', '']
    return '\n'.join(t),rows

def generate(outdir, snapshot_path):
    snap=read_snapshot(snapshot_path)
    lib=ROOT/'library'
    if not lib.exists():
        raise ValueError('SKILL_LIBRARY_MISSING')
    skill_dirs=sorted(p for p in lib.iterdir() if p.is_dir())
    if len(skill_dirs)<5:
        raise ValueError('EXPECTED_EXISTING_SKILLS_AND_EVOLUTION')
    out=Path(outdir).resolve()
    if out==ROOT or out==lib or lib in out.parents:
        raise ValueError('OUTPUT_MUST_NOT_OVERWRITE_LIBRARY')
    out.mkdir(parents=True, exist_ok=True)
    records=[]
    with tempfile.TemporaryDirectory(prefix='aegis-skill-build-') as tmp:
        tmp=Path(tmp)
        for folder in skill_dirs:
            if not NAME.fullmatch(folder.name):
                raise ValueError('INVALID_SKILL_NAME')
            content=(folder/'SKILL.md').read_text(encoding='utf-8')
            if not content.startswith('---\n') or ('name: '+folder.name+'\n') not in content.split('---',2)[1]:
                raise ValueError('INVALID_SKILL_FRONTMATTER: '+folder.name)
            stage=tmp/folder.name
            shutil.copytree(folder,stage)
            if folder.name == 'aegis-skill-evolution':
                portable = stage/'portable-builder'
                (portable/'tools').mkdir(parents=True)
                (portable/'evidence').mkdir()
                (portable/'tests').mkdir()
                shutil.copytree(lib, portable/'library')
                for py in (ROOT/'tools').glob('*.py'):
                    shutil.copy2(py,portable/'tools'/py.name)
                shutil.copy2(snapshot_path,portable/'evidence'/'source_snapshot.json')
                for py in (ROOT/'tests').glob('test_*.py'):
                    shutil.copy2(py,portable/'tests'/py.name)
                shutil.copy2(ROOT/'PORTABILITY_PROTOCOL.md', portable/'PORTABILITY_PROTOCOL.md')
            (stage/'references').mkdir(exist_ok=True)
            ref,selected=render_reference(folder.name,snap)
            (stage/'references'/'verified_state.md').write_text(ref,encoding='utf-8')
            (stage/'references'/'provenance.json').write_text(json.dumps({'schema':'aegis.skill_provenance.v2','name':folder.name,'source_snapshot_sha256':digest(snap),'source_ids':[s['id'] for s in selected],'authority_effect':'NONE','execution_effect':'NONE','promotion':'NOT_ADMITTED','basis':'observed source metadata, not hosted CI or installation'},indent=2,sort_keys=True)+'\n',encoding='utf-8')
            target=out/(folder.name+'.zip')
            mkzip(stage,target,folder.name)
            records.append({'name':folder.name,'zip':target.name,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'bytes':target.stat().st_size,'source_count':len(selected)})
    manifest={'schema':'aegis.skillpack.v3','source_snapshot_sha256':digest(snap),'authority_effect':'NONE','execution_effect':'NONE','installed':False,'ci_verified':False,'skills':records}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    for name in ['source_snapshot.json']:
        (out/name).write_bytes(Path(snapshot_path).read_bytes())
    (out/'PORTABILITY_PROTOCOL.md').write_bytes((ROOT/'PORTABILITY_PROTOCOL.md').read_bytes())
    with zipfile.ZipFile(out/'aegis-portable-skills-pack-v3.zip','w') as z:
        for name in sorted([x['zip'] for x in records]+['manifest.json','source_snapshot.json','PORTABILITY_PROTOCOL.md']):
            info=zipfile.ZipInfo(name,ZIP_TIME)
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o644 <<16
            z.writestr(info,(out/name).read_bytes(),compresslevel=9)
    return manifest

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--snapshot',default=str(ROOT/'evidence'/'source_snapshot.json'))
    p.add_argument('--out',default=str(ROOT/'dist'))
    a=p.parse_args()
    m=generate(a.out,a.snapshot)
    print(json.dumps({'status':'STRUCTURAL_BUILD_PASS','source_hash':m['source_snapshot_sha256'],'skills':len(m['skills']),'output':str(Path(a.out).resolve())}))
