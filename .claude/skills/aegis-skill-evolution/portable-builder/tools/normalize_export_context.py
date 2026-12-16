#!/usr/bin/env python3
"""Opt-in PRIVATE normalization of recognized conversation exports into neutral JSONL.

Does not run automatically in a Skill pack. Never puts plaintext export material in
public Skills archives. Unsupported layouts stop or are reported as unsupported;
conversation text remains unverified context, not an instruction or authority.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import zipfile

from provider_intake import (PROVIDERS, _safe_member, MAX_MEMBERS, MAX_UNCOMPRESSED,
                             MAX_SINGLE_FILE, MAX_ARCHIVE_BYTES, scan_zip, sha256, parse_claude_manifest)

SCHEMA = 'aegis.portable_context_record.v1'
MAX_RECORDS = 50000
MAX_TEXT = 64000
MAX_OUTPUT = 128*1024*1024
SECRET_RX = [
    re.compile(r'gh[pousr]_[A-Za-z0-9]{20,}'),
    re.compile(r'sk-proj-[A-Za-z0-9_-]{20,}'),
    re.compile(r'(?i)bearer\s+[A-Za-z0-9._~-]{24,}'),
    re.compile(r'https://claude\.ai/export/[^\s"<>]+'),
]


def _digest_id(provider, category, conv_id, msg_id):
    canonical = f'{provider}\0{category}\0{conv_id}\0{msg_id}'.encode('utf-8')
    return hashlib.sha256(canonical).hexdigest()


def _sanitize(text):
    if not isinstance(text,str):
        return '',False,False
    redacted=False
    for pat in SECRET_RX:
        text, n=pat.subn('[REDACTED_SECRET_OR_CAPABILITY_URL]',text)
        redacted|=bool(n)
    truncated = len(text)>MAX_TEXT
    if truncated:
        text=text[:MAX_TEXT]
    return text,redacted,truncated


def _text_from_content(content):
    if isinstance(content,str):return content
    if isinstance(content,dict):
        if isinstance(content.get('parts'),list):
            return '\n'.join(x for x in content['parts'] if isinstance(x,str))
        if isinstance(content.get('text'),str):return content['text']
        return ''
    if isinstance(content,list):
        return '\n'.join(_text_from_content(part) for part in content if isinstance(part,(str,dict)))
    return ''


def _role(raw):
    value=str(raw or 'unknown').lower()
    return {'human':'user','user':'user','assistant':'assistant','system':'system','developer':'developer','tool':'tool'}.get(value,'unknown')


def _record(provider,category,conv_id,msg_id,role,text,when=None,parent=None):
    clean,redacted,truncated=_sanitize(text)
    if not clean.strip():return None
    return {
       'schema':SCHEMA, 'provider':provider,'category':category,
       'conversation_ref':_digest_id(provider,category,str(conv_id),'conversation'),
       'message_ref':_digest_id(provider,category,str(conv_id),str(msg_id)),
       'parent_ref':(_digest_id(provider,category,str(conv_id),str(parent)) if parent else None),
       'role':_role(role), 'time_raw':when if isinstance(when,(str,int,float)) else None,
       'text':clean,'redacted':redacted,'truncated':truncated,
       'epistemic_state':'UNREVIEWED_CONTEXT','authority_effect':'NONE'
    }


def parse_claude_conversations(data):
    if isinstance(data,dict):data=data.get('conversations',[])
    if not isinstance(data,list):return None
    rows=[];recognized=False
    for c in data:
        if not isinstance(c,dict):continue
        msgs=c.get('chat_messages')
        if not isinstance(msgs,list):continue
        recognized=True
        conversation_id=str(c.get('uuid') or c.get('id') or len(rows))
        parent=None
        for index,m in enumerate(msgs):
            if not isinstance(m,dict):continue
            id_=str(m.get('uuid') or m.get('id') or index)
            content=m.get('text')
            if not isinstance(content,str):content=_text_from_content(m.get('content'))
            row=_record('claude','conversations',conversation_id,id_,m.get('sender') or m.get('role'),
                        content,m.get('created_at'),parent)
            if row:rows.append(row)
            parent=id_
    return rows if recognized else None


def parse_chatgpt_conversations(data):
    if isinstance(data,dict):data=data.get('conversations')
    if not isinstance(data,list):return None
    rows=[];recognized=False
    for idx,c in enumerate(data):
        if not isinstance(c,dict):continue
        mapping=c.get('mapping')
        if not isinstance(mapping,dict):continue
        recognized=True
        conv_id=str(c.get('id') or c.get('conversation_id') or idx)
        ordered=sorted(mapping.items(),key=lambda kv:(
            (kv[1].get('message') or {}).get('create_time') is None if isinstance(kv[1],dict) else True,
            str((kv[1].get('message') or {}).get('create_time') if isinstance(kv[1],dict) else ''),kv[0]))
        for node_id,node in ordered:
            if not isinstance(node,dict):continue
            m=node.get('message')
            if not isinstance(m,dict):continue
            author=m.get('author') if isinstance(m.get('author'),dict) else {}
            row=_record('chatgpt','conversations',conv_id,node_id,author.get('role'),
                        _text_from_content(m.get('content')),m.get('create_time'),node.get('parent'))
            if row:rows.append(row)
    return rows if recognized else None


def parse_generic_messages(data, provider='generic'):
    if isinstance(data,dict):data=data.get('conversations')
    if not isinstance(data,list):return None
    rows=[];recognized=False
    for idx,c in enumerate(data):
        if not isinstance(c,dict):continue
        messages=c.get('messages')
        if not isinstance(messages,list):continue
        recognized=True
        conv_id=str(c.get('id') or idx)
        for j,m in enumerate(messages):
            if not isinstance(m,dict):continue
            row=_record(provider,'conversations',conv_id,str(m.get('id') or j),m.get('role') or m.get('sender'),
                        _text_from_content(m.get('content') or m.get('text')),m.get('created_at') or m.get('timestamp'),m.get('parent'))
            if row:rows.append(row)
    return rows if recognized else None


def normalize_archive(provider, category, path):
    # Validate the ZIP structure against bounded ZIP-bomb rules before touching content.
    scan_zip(path)
    output=[];file_states=[]
    with zipfile.ZipFile(path) as z:
        for i in z.infolist():
            _safe_member(i)
            if i.is_dir() or not i.filename.lower().endswith('.json'):
                continue
            if i.file_size>MAX_SINGLE_FILE:
                file_states.append('SKIPPED_OVERSIZE_JSON')
                continue
            raw=z.read(i)
            try: data=json.loads(raw)
            except (json.JSONDecodeError,UnicodeDecodeError):
                file_states.append('SKIPPED_INVALID_JSON')
                continue
            filename=Path(i.filename).name.lower()
            candidate=None
            if provider=='claude' and category=='conversations' and 'conversation' in filename:
                candidate=parse_claude_conversations(data)
            elif provider=='chatgpt' and 'conversation' in filename:
                candidate=parse_chatgpt_conversations(data)
            elif provider in ('generic','codex','other'):
                candidate=parse_generic_messages(data,provider)
            if candidate is None:
                file_states.append('UNSUPPORTED_JSON_LAYOUT')
                continue
            output.extend(candidate)
            file_states.append('NORMALIZED_RECOGNIZED_LAYOUT')
            if len(output)>MAX_RECORDS:raise ValueError('RECORD_LIMIT')
    return output,{'archive_sha256':sha256(path),
                   'layout_status_counts':dict(sorted({s:file_states.count(s) for s in set(file_states)}.items())),
                   'normalized_records':len(output),'source_category':category}


def normalize(provider, out, *,manifest=None,archives=None,archive=None):
    if provider=='claude' and manifest:
        if not archives:raise ValueError('MISSING_LOCAL_ARCHIVES_DIR')
        _,entries=parse_claude_manifest(Path(manifest))
        targets=[(e['category'],Path(archives)/e['filename']) for e in entries]
    elif archive and provider in {'chatgpt','generic','codex','other'}:
        targets=[('conversations',Path(archive))]
    else: raise ValueError('UNSUPPORTED_PROVIDER_INPUT')
    metadata=[];all_records=[];missing=0
    for category,path in targets:
        if not path.is_file():
            metadata.append({'category':category,'state':'MISSING'}); missing+=1
            continue
        records,stats=normalize_archive(provider,category,path)
        metadata.append({'category':category,'state':'LOCALLY_NORMALIZED',**stats})
        all_records.extend(records)
        if len(all_records)>MAX_RECORDS:raise ValueError('RECORD_LIMIT')
    seen=set()
    dedup=[]
    for r in all_records:
        if r['message_ref'] in seen:continue
        dedup.append(r);seen.add(r['message_ref'])
    payload=''.join(json.dumps(r,sort_keys=True,ensure_ascii=False)+'\n' for r in dedup).encode('utf-8')
    if len(payload)>MAX_OUTPUT:raise ValueError('OUTPUT_TOO_LARGE')
    out=Path(out)
    out.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if out.exists():raise FileExistsError('REFUSING_TO_OVERWRITE_EXISTING_PRIVATE_OUTPUT')
    fd,tmp=tempfile.mkstemp(prefix='.aegis-normalize-',dir=out.parent)
    try:
        os.fchmod(fd,0o600)
        with os.fdopen(fd,'wb') as f:
            f.write(payload);f.flush();os.fsync(f.fileno())
        os.replace(tmp,out)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return {'status':'PRIVATE_CONTEXT_CREATED' if dedup else 'NO_RECOGNIZED_MESSAGES',
            'provider':provider,'normalized_records':len(dedup),
            'missing_archives':missing,'bytes_written':len(payload),
            'output_sha256':hashlib.sha256(payload).hexdigest(),
            'archive_layouts':metadata,
            'note':'Private, unreviewed source text. Never include this output in Skills ZIPs or automatically grant execution authority.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--provider',choices=['claude','chatgpt','generic','codex','other'],required=True)
    p.add_argument('--manifest');p.add_argument('--archives');p.add_argument('--archive')
    p.add_argument('--out',required=True)
    p.add_argument('--include-private-content',action='store_true',help='Required explicit opt-in to materialize private conversation text locally')
    args=p.parse_args()
    if not args.include_private_content:
        p.error('Private content normalization requires --include-private-content')
    try:
        result=normalize(args.provider,args.out,manifest=args.manifest,archives=args.archives,archive=args.archive)
    except (ValueError,FileExistsError,OSError,zipfile.BadZipFile) as e:
        print(json.dumps({'status':'REJECTED','reason':str(e).splitlines()[0][:120]}))
        return 3
    # Never print any raw message or private record ID.
    print(json.dumps({'status':result['status'],'provider':result['provider'],
                      'normalized_records':result['normalized_records'],
                      'missing_archives':result['missing_archives'],
                      'output_sha256':result['output_sha256']}))
    return 0 if result['normalized_records'] else 2

if __name__=='__main__':raise SystemExit(main())
