#!/usr/bin/env python3
"""Safely inventory Claude export ZIPs without publishing their private contents.

Offline only. Never fetches manifest URLs, exports secrets, or elevates conversation
claims into verified evidence. Existing source snapshot and governance remain separate.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys
import zipfile

CATEGORIES = ('light_metadata','projects','memories','feedback','design_chats','frames','claude_code_cloud','conversations')
TOPICS = {
    'aegis': re.compile(rb'(?i)\baegis\b'),
    'formal_rh': re.compile(rb'(?i)\b(?:riemann|sorryAx|lean\s*4|feshbach|schur|krein|bigCheck)\b'),
    'skills': re.compile(rb'(?i)(?:SKILL\.md|agent[s]?\.md|skills?\s+(?:zip|upload|package))'),
    'cloud_recovery': re.compile(rb'(?i)\b(?:supabase|cloudflare|cloud\s*run|billing|restore|backup)\b'),
    'connector_identity': re.compile(rb'(?i)\b(?:connector|mcp|oauth|alias|tenant|auth)\b'),
}
MAX_SCAN_FILE = 24 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 100000
MAX_UNCOMPRESSED_BYTES = 20 * 1024 * 1024 * 1024
MAX_ZIP_RATIO = 500
SCAN_EXT = {'.json','.jsonl','.md','.txt','.csv','.yaml','.yml','.xml'}


def sha256_file(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def verify_manifest(m):
    if not isinstance(m,dict) or m.get('version')!='1.0':
        raise ValueError('UNSUPPORTED_MANIFEST')
    entries=m.get('data_files')
    if not isinstance(entries,list) or not entries:
        raise ValueError('EMPTY_MANIFEST')
    seen=set()
    for i,e in enumerate(entries):
        if not isinstance(e,dict):
            raise ValueError('BAD_ENTRY')
        filename=e.get('filename'); category=e.get('category')
        if category not in CATEGORIES or not isinstance(filename,str):
            raise ValueError('BAD_CATEGORY_OR_FILENAME')
        if not re.fullmatch(r'[a-z_]+-[0-9]{3}\.zip',filename) or filename!=f'{category}-{e.get("part",0):03d}.zip':
            raise ValueError('BAD_ARCHIVE_NAME')
        if filename in seen: raise ValueError('DUPLICATE_ARCHIVE')
        seen.add(filename)
        # Bearer export URLs may appear in the incoming manifest. Never forward them to output.
    return entries


def safe_entry(info):
    path=PurePosixPath(info.filename)
    if info.filename.startswith('/') or '\\' in info.filename or '..' in path.parts or not path.parts:
        raise ValueError('UNSAFE_ZIP_PATH')
    # Recognize special UNIX modes, reject symbolic links/devices, refuse encrypted.
    mode=(info.external_attr>>16) & 0o170000
    if mode not in (0,0o100000,0o040000): raise ValueError('NON_REGULAR_ZIP_ENTRY')
    if info.flag_bits&1: raise ValueError('ENCRYPTED_ZIP_ENTRY')
    if info.file_size and info.compress_size == 0: raise ValueError('INVALID_COMPRESSED_SIZE')
    if info.file_size > 100*1024*1024 and info.compress_size and info.file_size/info.compress_size>MAX_ZIP_RATIO:
        raise ValueError('EXCESSIVE_COMPRESSION_RATIO')


def scan_archive(path):
    archive_sha=sha256_file(path)
    try:
        z=zipfile.ZipFile(path)
    except (zipfile.BadZipFile,OSError) as e:
        raise ValueError('INVALID_ZIP') from e
    hits=Counter(); candidate_files=Counter(); status=Counter()
    with z:
        members=z.infolist()
        if len(members)>MAX_ARCHIVE_MEMBERS: raise ValueError('MEMBER_LIMIT')
        if sum(i.file_size for i in members)>MAX_UNCOMPRESSED_BYTES: raise ValueError('TOTAL_SIZE_LIMIT')
        paths=set()
        for info in members:
            safe_entry(info)
            if info.filename in paths: raise ValueError('DUPLICATE_ZIP_PATH')
            paths.add(info.filename)
            if info.is_dir():continue
            status['files']+=1
            suffix=PurePosixPath(info.filename).suffix.lower()
            if suffix not in SCAN_EXT:
                status['non_text_or_unsupported']+=1
                continue
            if info.file_size>MAX_SCAN_FILE:
                status['skipped_oversize_text']+=1
                continue
            # bounded binary read, CRC checked for every scanned member.
            with z.open(info,'r') as f:
                b=f.read(MAX_SCAN_FILE+1)
            if len(b)!=info.file_size: raise ValueError('ZIP_DATA_SIZE_MISMATCH')
            status['scanned_text_files']+=1
            for key,pattern in TOPICS.items():
                count=len(pattern.findall(b))
                if count:
                    hits[key]+=count
                    candidate_files[key]+=1
    return {'archive_sha256':archive_sha,'archive_bytes':path.stat().st_size,
            'files':status['files'],'scanned_text_files':status['scanned_text_files'],
            'unsupported_files':status['non_text_or_unsupported'],
            'skipped_oversize_text':status['skipped_oversize_text'],
            'topic_match_counts':dict(sorted(hits.items())),
            'files_with_topic':dict(sorted(candidate_files.items())),
            'knowledge_state':'UNREVIEWED_CONTEXT',
            'verification_scope':'ZIP structure, selected bounded text inventory only; not theorem, CI, system state or source-authenticity verification'}


def run(manifest_path,archives_dir,out_path,*,require_all=False):
    manifest_path=Path(manifest_path)
    archives_dir=Path(archives_dir)
    out_path=Path(out_path)
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    entries=verify_manifest(manifest)
    records=[]
    for e in entries:
        path=archives_dir/e['filename']
        if path.is_file():
            try:
                rec=scan_archive(path)
                rec['state']='INDEXED_METADATA_ONLY'
            except (ValueError,OSError,RuntimeError,zipfile.BadZipFile) as error:
                rec={'state':'REJECTED','reason':str(error).splitlines()[0][:130]}
        else:
            rec={'state':'MISSING','reason':'ZIP_NOT_UPLOADED'}
        records.append({'category':e['category'],'part':e.get('part',0),'filename':e['filename'],**rec})
    summary=Counter(r['state'] for r in records)
    output={
       'schema':'aegis.claude_export_private_intake.v1',
       'origin':'user_supplied_manifest; local ZIPs only',
       'source_manifest_sha256':sha256_file(manifest_path),
       'manifest_created_at':manifest.get('created_at'),
       'authority_effect':'NONE','execution_effect':'NONE',
       'contains_raw_conversation_data':False,'contains_export_urls':False,
       'knowledge_state':'UNREVIEWED_CONTEXT',
       'source_count':len(records),
       'counts':dict(sorted(summary.items())),
       'archives':records,
       'next_step':'Review candidate topics against immutable source evidence; never auto-promote export text into verified Skills.',
       'privacy':'Only ZIP hashes, counts and coarse topic frequencies. Raw messages, filenames inside archives, credential tokens and signed URLs are excluded.'
    }
    out_path.parent.mkdir(parents=True,exist_ok=True)
    out_path.write_text(json.dumps(output,sort_keys=True,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    if require_all and any(r['state']!='INDEXED_METADATA_ONLY' for r in records):
        return output,2
    return output,0


def cli():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',required=True,help='Claude export manifest JSON')
    p.add_argument('--archives',required=True,help='Directory containing category-NNN.zip')
    p.add_argument('--out',required=True,help='Path for PRIVATE inventory JSON (never URLs or raw messages)')
    p.add_argument('--require-all',action='store_true',help='Fail when any archive is missing/rejected')
    a=p.parse_args()
    try:
        output,code=run(a.manifest,a.archives,a.out,require_all=a.require_all)
    except (OSError,ValueError,KeyError,json.JSONDecodeError) as e:
        print(json.dumps({'status':'REJECTED','reason':str(e).splitlines()[0][:200]}),file=sys.stderr)
        return 3
    print(json.dumps({'status':'READY_FOR_REVIEW' if not code and output['counts'].get('INDEXED_METADATA_ONLY')==output['source_count'] else 'INCOMPLETE',
        'counts':output['counts'],'output':str(Path(a.out).resolve())}))
    return code

if __name__=='__main__': raise SystemExit(cli())
