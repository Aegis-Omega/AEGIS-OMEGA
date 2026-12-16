#!/usr/bin/env python3
"""Structural and provenance acceptance for portable Skills ZIPs."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile
from build_skillpack import read_snapshot

KEY_PATTERNS=[re.compile(rb'gh[pousr]_[A-Za-z0-9]{20,}'), re.compile(rb'sk-proj-[A-Za-z0-9_-]{20,}'),re.compile(rb'-----BEGIN (?:RSA|OPENSSH|EC|PRIVATE) PRIVATE KEY-----')]

def validate(packdir):
    d=Path(packdir)
    manifest=json.loads((d/'manifest.json').read_text())
    read_snapshot(d/'source_snapshot.json')
    if manifest['schema']!='aegis.skillpack.v3' or manifest['authority_effect']!='NONE' or manifest['execution_effect']!='NONE':
        raise ValueError('BAD_MANIFEST')
    if manifest['installed'] or manifest['ci_verified']:
        raise ValueError('UNJUSTIFIED_CLAIM')
    names=set()
    for s in manifest['skills']:
        name=s['name']; names.add(name)
        data=(d/s['zip']).read_bytes()
        if hashlib.sha256(data).hexdigest()!=s['sha256']:
            raise ValueError('ZIP_HASH_MISMATCH')
        if len(data)!=s['bytes']:
            raise ValueError('ZIP_SIZE_MISMATCH')
        with zipfile.ZipFile(d/s['zip']) as z:
            if z.testzip() is not None: raise ValueError('ZIP_CRC')
            paths=set(z.namelist())
            for item in (name+'/SKILL.md',name+'/references/verified_state.md',name+'/references/provenance.json'):
                if item not in paths:raise ValueError('MISSING_FILE:'+item)
            if any(x.startswith('/') or '..' in Path(x).parts or not x.startswith(name+'/') for x in paths):
                raise ValueError('UNSAFE_PATH')
            for info in z.infolist():
                if (info.external_attr>>16)&0o170000 == 0o120000:
                    raise ValueError('ZIP_SYMLINK')
                if info.file_size > 1024*1024: raise ValueError('OVERSIZE')
                for rule in KEY_PATTERNS:
                    if rule.search(z.read(info.filename)):
                        raise ValueError('SECRET_EXPOSURE')
            front=z.read(name+'/SKILL.md').decode().split('---',2)[1]
            if 'name: '+name+'\n' not in front: raise ValueError('BAD_FRONTMATTER')
            prov=json.loads(z.read(name+'/references/provenance.json'))
            if prov['authority_effect']!='NONE' or prov['promotion']!='NOT_ADMITTED': raise ValueError('BAD_PROVENANCE')
            if prov['source_snapshot_sha256']!=manifest['source_snapshot_sha256']:raise ValueError('SOURCE_HASH_MISMATCH')
    if len(names)<5 or 'aegis-skill-evolution' not in names:raise ValueError('SKILLS_MISSING')
    with zipfile.ZipFile(d/'aegis-portable-skills-pack-v3.zip') as z:
        if z.testzip() is not None:raise ValueError('BUNDLE_CRC')
        if set(z.namelist())!={v['zip'] for v in manifest['skills']}|{'manifest.json','source_snapshot.json','PORTABILITY_PROTOCOL.md'}:
            raise ValueError('BUNDLE_FILES_MISMATCH')
        for s in manifest['skills']:
            if z.read(s['zip'])!=(d/s['zip']).read_bytes():raise ValueError('BUNDLE_CONTENT_MISMATCH')
    return {'status':'STRUCTURAL_PASS','skills':sorted(names),'source_count':len(read_snapshot(d/'source_snapshot.json')['items'])}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--dir',default=str(Path(__file__).resolve().parents[1]/'dist'))
    print(json.dumps(validate(ap.parse_args().dir),indent=2))
