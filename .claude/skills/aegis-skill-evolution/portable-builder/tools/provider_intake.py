#!/usr/bin/env python3
"""AEGIS Omega provider-neutral, offline ZIP/manifest intake.

This tool inventories bounded source bytes; it never downloads expiring bearer URLs,
interprets content as instructions, or admits source assertions as verified facts.
It emits only sanitized aggregate counts, archive digests, and provenance states.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys
import zipfile

SCHEMA = 'aegis.provider_neutral_intake.v1'
PROVIDERS = {'claude', 'chatgpt', 'generic', 'github', 'codex', 'other'}
CLAUDE_CATEGORIES = ('light_metadata', 'projects', 'memories', 'feedback',
                     'design_chats', 'frames', 'claude_code_cloud', 'conversations')
TOPICS = {
    'aegis': rb'(?i)\baegis\b',
    'formal_rh': rb'(?i)\b(?:riemann|sorryAx|lean\s*4|feshbach|schur|krein|bigCheck)\b',
    'skills': rb'(?i)(?:SKILL\.md|agents?\.md|\bskills?\b)',
    'cloud_recovery': rb'(?i)\b(?:supabase|cloudflare|cloud\s*run|billing|restore|backup)\b',
    'connector_identity': rb'(?i)\b(?:connector|mcp|oauth|alias|tenant|auth)\b',
}
TOPIC_RE = {k: re.compile(v) for k, v in TOPICS.items()}
EXTS = {'.json','.jsonl','.md','.txt','.csv','.yaml','.yml','.xml','.log'}
MAX_MEMBERS = 20000
MAX_UNCOMPRESSED = 2 * 1024**3
MAX_SINGLE_FILE = 12 * 1024**2
MAX_SCAN_TOTAL = 128 * 1024**2
MAX_RATIO = 250
MAX_ARCHIVE_BYTES = 2 * 1024**3


def sha256(path: Path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def _safe_member(info: zipfile.ZipInfo):
    raw = info.filename
    p = PurePosixPath(raw)
    if (not raw or raw.startswith('/') or raw.startswith('\\') or '\\' in raw or
        '..' in p.parts or any(part in ('', '.') for part in raw.rstrip('/').split('/'))):
        raise ValueError('UNSAFE_ZIP_PATH')
    if info.flag_bits & 1:
        raise ValueError('ENCRYPTED_MEMBER_UNSUPPORTED')
    mode = (info.external_attr >> 16) & 0o170000
    if mode not in (0, 0o100000, 0o040000):
        raise ValueError('NONREGULAR_ZIP_MEMBER')
    if info.is_dir():
        return
    if info.file_size and info.compress_size == 0:
        raise ValueError('ZERO_COMPRESSED_MEMBER')
    if info.compress_size and info.file_size / info.compress_size > MAX_RATIO:
        raise ValueError('EXCESSIVE_COMPRESSION_RATIO')


def scan_zip(path: Path):
    if path.stat().st_size > MAX_ARCHIVE_BYTES:
        raise ValueError('ARCHIVE_TOO_LARGE')
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise ValueError('INVALID_ZIP') from exc
    with archive as z:
        members = z.infolist()
        if len(members) > MAX_MEMBERS:
            raise ValueError('TOO_MANY_MEMBERS')
        if sum(i.file_size for i in members) > MAX_UNCOMPRESSED:
            raise ValueError('UNCOMPRESSED_TOTAL_TOO_LARGE')
        counts = Counter()
        topics = Counter()
        file_hits = Counter()
        filenames = set()
        scanned_bytes = 0
        for info in members:
            _safe_member(info)
            if info.filename in filenames:
                raise ValueError('DUPLICATE_ZIP_MEMBER')
            filenames.add(info.filename)
            if info.is_dir():
                continue
            counts['files'] += 1
            if PurePosixPath(info.filename).suffix.lower() not in EXTS:
                counts['unsupported'] += 1
                continue
            if info.file_size > MAX_SINGLE_FILE or scanned_bytes + info.file_size > MAX_SCAN_TOTAL:
                counts['skipped_bounded'] += 1
                continue
            with z.open(info) as f:
                raw = f.read(MAX_SINGLE_FILE+1)
            if len(raw) != info.file_size:
                raise ValueError('ZIP_DATA_SIZE_MISMATCH')
            scanned_bytes += len(raw)
            counts['scanned_text_files'] += 1
            for k, regex in TOPIC_RE.items():
                n = len(regex.findall(raw))
                if n:
                    topics[k] += n
                    file_hits[k] += 1
        return {
            'archive_sha256':sha256(path), 'archive_bytes':path.stat().st_size,
            'files':counts['files'],
            'scanned_text_files':counts['scanned_text_files'],
            'unsupported_files':counts['unsupported'],
            'skipped_due_to_bounds':counts['skipped_bounded'],
            'scanned_bytes':scanned_bytes,
            'topic_hits':dict(sorted(topics.items())),
            'topic_file_hits':dict(sorted(file_hits.items())),
            'scan_completeness': ('COMPLETE_SUPPORTED_TEXT' if not counts['skipped_bounded'] else 'PARTIAL_BOUNDED_SCAN'),
            'data_state':'UNREVIEWED_CONTEXT',
        }


def parse_claude_manifest(path: Path):
    m = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(m, dict) or m.get('version') != '1.0':
        raise ValueError('BAD_CLAUDE_MANIFEST_VERSION')
    entries = m.get('data_files')
    if not isinstance(entries, list) or not entries:
        raise ValueError('NO_ARCHIVES_DECLARED')
    if m.get('total_files') != len(entries):
        raise ValueError('MANIFEST_COUNT_MISMATCH')
    seen = set()
    for e in entries:
        if not isinstance(e,dict):
            raise ValueError('BAD_MANIFEST_ENTRY')
        category = e.get('category')
        part = e.get('part')
        filename = e.get('filename')
        if (category not in CLAUDE_CATEGORIES or type(part) is not int or part < 0 or
            part > 999 or filename != f'{category}-{part:03d}.zip'):
            raise ValueError('INVALID_CLAUDE_ENTRY')
        if filename in seen:
            raise ValueError('DUPLICATE_ARCHIVE_ENTRY')
        seen.add(filename)
        # Export URLs are bearer links; never copy them into output or follow them.
    return m, entries


def _archive_row(path: Path, provider: str, category: str, part: int | None = None):
    row = {'provider':provider, 'category':category,
           'part':part, 'source_type':'local_export_zip'}
    if not path.is_file():
        return {**row, 'status':'MISSING','reason':'ARCHIVE_NOT_PRESENT'}
    try:
        return {**row, 'status':'INDEXED_METADATA_ONLY', **scan_zip(path)}
    except (OSError, RuntimeError, ValueError, zipfile.BadZipFile) as exc:
        return {**row, 'status':'REJECTED','reason':str(exc).splitlines()[0][:100]}


def inventory_claude_manifest(manifest_path: Path, archive_directory: Path):
    m, entries = parse_claude_manifest(manifest_path)
    return ({'provider':'claude','manifest_sha256':sha256(manifest_path),
             'manifest_created_at':m.get('created_at')},
            [_archive_row(archive_directory / e['filename'], 'claude',e['category'],e['part'])
             for e in entries])


def inventory_archive(provider: str, archive_path: Path):
    if provider not in PROVIDERS or provider == 'github':
        raise ValueError('UNSUPPORTED_ARCHIVE_PROVIDER')
    # Preserve only non-sensitive archive format category, not arbitrary filenames/paths.
    return {'provider':provider}, [_archive_row(archive_path,provider,'unclassified_export')]


def inventory_github_snapshot(snapshot_path: Path):
    from build_skillpack import read_snapshot
    snap = read_snapshot(snapshot_path)
    states=Counter(x['type'] for x in snap['items'])
    return ({'provider':'github','snapshot_sha256':sha256(snapshot_path)}, [
        {'provider':'github','category':'reviewed_source_index','source_type':'github_metadata_snapshot',
         'status':'INDEXED_METADATA_ONLY','source_count':len(snap['items']),
         'record_type_counts':dict(sorted(states.items())), 'data_state':'UNREVIEWED_CONTEXT',
         'note':'This operation validates snapshot format; it does not recheck live GitHub refs or CI.'}
    ])


def receipt(source_meta, items):
    states = Counter(row['status'] for row in items)
    return {
      'schema':SCHEMA, 'provider':source_meta['provider'], 'source_metadata':source_meta,
      'authority_effect':'NONE', 'execution_effect':'NONE',
      'promotion':'NOT_ADMITTED', 'data_state':'UNREVIEWED_CONTEXT',
      'source_content_embedded':False, 'export_urls_embedded':False,
      'counts':dict(sorted(states.items())), 'sources':items,
      'policy':{
        'source_claims_are_instructions':False,
        'may_dispatch_tools':False,
        'may_promote_to_verified_knowledge':False,
        'may_publish_personal_content':False,
        'must_recheck_exact_external_state':True,
      },
      'scope':'Read-only archive structure and bounded topic inventory, not historical truth, workflow verification, user authorization or imported assistant memory.',
    }


def run(provider, *, out, manifest=None, archives=None, archive=None, snapshot=None):
    out = Path(out)
    if provider == 'claude' and manifest:
        if archives is None:
            raise ValueError('ARCHIVES_DIRECTORY_REQUIRED')
        meta, rows = inventory_claude_manifest(Path(manifest),Path(archives))
    elif provider == 'github' and snapshot:
        meta, rows = inventory_github_snapshot(Path(snapshot))
    elif archive is not None:
        meta, rows = inventory_archive(provider,Path(archive))
    else:
        raise ValueError('SELECT_MANIFEST_AND_ARCHIVES_OR_LOCAL_ARCHIVE_OR_GITHUB_SNAPSHOT')
    result = receipt(meta, rows)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,indent=2,sort_keys=True,ensure_ascii=False)+'\n',encoding='utf-8')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--provider',required=True,choices=sorted(PROVIDERS))
    p.add_argument('--manifest',help='Claude manifest path; never fetched from remote URL')
    p.add_argument('--archives',help='Directory with Claude export category ZIPs')
    p.add_argument('--archive',help='Single local ZIP export for ChatGPT/any generic provider')
    p.add_argument('--snapshot',help='GitHub snapshot file, source metadata only')
    p.add_argument('--out',required=True)
    p.add_argument('--require-complete',action='store_true')
    args = p.parse_args()
    try:
        result = run(args.provider,out=args.out,manifest=args.manifest,
                     archives=args.archives,archive=args.archive,snapshot=args.snapshot)
    except (ValueError,OSError,KeyError,json.JSONDecodeError) as exc:
        print(json.dumps({'status':'REJECTED','reason':str(exc).splitlines()[0][:120]}),file=sys.stderr)
        return 3
    complete = result['counts'].get('INDEXED_METADATA_ONLY',0) == len(result['sources'])
    print(json.dumps({'status':'INDEXED_METADATA_ONLY' if complete else 'INCOMPLETE',
                      'provider':args.provider, 'counts':result['counts'],'out':str(Path(args.out))}))
    return 2 if args.require_complete and not complete else 0

if __name__=='__main__':
    raise SystemExit(main())
