#!/usr/bin/env python3
"""Offline integrity checks and aggregation of supplied independent grades.
No extraction, subprocesses, writes, network, or operational admission.
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import re
import stat
import sys
import zipfile
from collections import defaultdict
from pathlib import Path, PurePosixPath

HEX = re.compile(r'[0-9a-f]{64}\Z')
LIMIT = 256 * 1024 * 1024

class Invalid(ValueError):
    pass

def require(condition, message):
    if not condition:
        raise Invalid(message)

def string(x):
    return isinstance(x, str) and bool(x.strip())

def sha_stream(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        h.update(chunk)
    return h.hexdigest()

def sha_file(p):
    with p.open('rb') as stream:
        return sha_stream(stream)

def safe_relative(name):
    require(string(name) and '\\' not in name and '\x00' not in name,
            'unsafe path')
    require(not name.startswith('/') and not re.match(r'^[A-Za-z]:', name), 'absolute path')
    require(all(x not in ('', '.', '..') for x in name.split('/')), 'non-normalized path')
    return PurePosixPath(name)

def bounded_file(path, limit=LIMIT):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'not a regular input file')
    require(path.stat().st_size <= limit, 'input exceeds byte limit')
    return path

def zip_audit(path, member=None, max_bytes=LIMIT):
    require(type(max_bytes) is int and max_bytes > 0, 'invalid byte limit')
    p = bounded_file(path, max_bytes)
    digest = sha_file(p)
    with zipfile.ZipFile(p) as z:
        items = z.infolist()
        require(len(items) <= 50000, 'too many members')
        seen, files, dirs = set(), set(), set()
        total = 0
        for item in items:
            require(item.orig_filename == item.filename, 'truncated or altered member name')
            name = item.filename[:-1] if item.is_dir() else item.filename
            rel = safe_relative(name)
            # Case-insensitive collision protection for portable host import.
            key = str(rel).casefold()
            require(key not in seen, 'duplicate or case-colliding member')
            seen.add(key)
            mode = (item.external_attr >> 16) & 0o170000
            require(mode in (0, stat.S_IFREG, stat.S_IFDIR), 'non-regular ZIP member')
            require(not (item.flag_bits & 1), 'encrypted member not inspected')
            if item.is_dir():
                dirs.add(key)
            else:
                files.add(key)
                total += item.file_size
                require(total <= max_bytes, 'uncompressed archive exceeds byte limit')
        for name in seen:
            for parent in PurePosixPath(name).parents:
                require(str(parent) not in files, 'file/directory path collision')
        require(z.testzip() is None, 'CRC verification failed')
        result = {'status':'VERIFIED', 'scope':'ZIP structure, CRC and archive byte digest only',
                  'sha256':digest,'files':len(files),'uncompressed_bytes':total,
                  'operational_admission':False}
        if member is not None:
            safe_relative(member)
            info = z.getinfo(member)
            require(not info.is_dir(), 'requested member is a directory')
            with z.open(info) as stream:
                result['member'] = {'path':member,'sha256':sha_stream(stream),'bytes':info.file_size}
        return result

def no_duplicate_json(pairs):
    d = {}
    for k,v in pairs:
        require(k not in d, 'duplicate JSON key')
        d[k] = v
    return d

def reject_nonfinite(x):
    raise Invalid('non-finite JSON number')

def parse(text):
    return json.loads(text, object_pairs_hook=no_duplicate_json, parse_constant=reject_nonfinite)

def read_json(path):
    return parse(bounded_file(path, 16*1024*1024).read_text(encoding='utf-8'))

def read_jsonl(path):
    p = bounded_file(path, 32*1024*1024)
    return [parse(line) for line in p.read_text(encoding='utf-8').splitlines() if line.strip()]

def resolve_artifact(root, name):
    rel = safe_relative(name)
    root = Path(root).resolve(strict=True)
    require(root.is_dir(), 'evidence root is not a directory')
    path = root
    for part in rel.parts:
        path = path / part
        require(not path.is_symlink(), 'symlink artifact reference')
    p = path.resolve(strict=True)
    require(p.is_relative_to(root), 'artifact escapes root')
    return bounded_file(p)

def receipt_audit(receipt, root):
    require(isinstance(receipt, dict) and receipt.get('schema') == 'aegis.receipt.v1', 'invalid receipt schema')
    for key in ('claim_id','claim','scope','source_ref','observed_at','next_step'):
        require(string(receipt.get(key)), 'missing/invalid '+key)
    stamp = dt.datetime.fromisoformat(receipt['observed_at'].replace('Z','+00:00'))
    require(stamp.tzinfo is not None, 'timestamp missing timezone')
    status = receipt.get('status')
    require(status in ('VERIFIED','OPEN','UNKNOWN'), 'invalid claim status')
    limits = receipt.get('limitations')
    require(isinstance(limits,list) and all(string(x) for x in limits) and bool(limits), 'explicit limitations required')
    artifacts = receipt.get('artifacts')
    require(isinstance(artifacts,list) and len(artifacts)<=10000, 'invalid artifact list')
    require(status != 'VERIFIED' or bool(artifacts), 'VERIFIED claim lacks artifact')
    seen = set()
    result = []
    total = 0
    for a in artifacts:
        require(isinstance(a,dict), 'invalid artifact')
        n, expected = a.get('path'), a.get('sha256')
        require(isinstance(expected,str) and HEX.fullmatch(expected), 'invalid SHA-256')
        require(string(n) and n.casefold() not in seen, 'duplicate or invalid artifact reference')
        seen.add(n.casefold())
        p = resolve_artifact(root,n)
        total += p.stat().st_size
        require(total <= LIMIT, 'total artifact bytes exceed limit')
        actual = sha_file(p)
        require(actual == expected, 'artifact hash mismatch: '+n)
        result.append({'path':n,'sha256':actual,'bytes':p.stat().st_size})
    if receipt.get('command') is not None:
        require(string(receipt['command']), 'invalid command')
    if receipt.get('exit_code') is not None:
        require(type(receipt['exit_code']) is int, 'invalid exit code')
    return {'status':'VERIFIED','scope':'receipt structure and referenced byte hashes only',
            'claim_id':receipt['claim_id'],'reported_claim_status':status,
            'semantic_claim_verified':False,'authenticity_verified':False,
            'operational_admission':False,'artifacts':result}

def number(x, integer=False):
    if x is None:
        return True
    if integer:
        return type(x) is int and x >= 0
    return type(x) in (int,float) and math.isfinite(x) and x >= 0

def mean(values):
    return sum(values)/len(values) if values else None

def evaluate(cases,runs):
    require(isinstance(cases,list) and bool(cases), 'empty case set')
    case_map = {}
    for c in cases:
        require(isinstance(c,dict), 'invalid case')
        cid, checks = c.get('case_id'), c.get('checks')
        require(string(cid) and cid not in case_map, 'duplicate or invalid case id')
        require(isinstance(checks,list) and bool(checks) and all(string(x) for x in checks) and len(checks)==len(set(checks)), 'invalid case checks')
        case_map[cid] = set(checks)
    seen_ids = set()
    unique = set()
    groups = defaultdict(dict)
    for row in runs:
        require(isinstance(row,dict) and row.get('status')=='OBSERVED', 'unobserved or invalid grade')
        for key in ('case_id','model','harness','harness_version','run_id','evidence_ref','protocol_sha256'):
            require(string(row.get(key)), 'missing/invalid '+key)
        require(HEX.fullmatch(row['protocol_sha256']), 'invalid frozen protocol SHA-256')
        cid = row['case_id']; skill=row.get('skill'); repeat=row.get('repeat')
        require(cid in case_map, 'unknown case id')
        require(row['harness'] in ('direct','standalone','product'), 'unknown harness')
        require(skill in ('off','on') and not (row['harness']=='direct' and skill=='on'), 'invalid skill/harness combination')
        require(type(repeat) is int and repeat >= 1, 'invalid repeat')
        require(row['run_id'] not in seen_ids, 'duplicate run id')
        seen_ids.add(row['run_id'])
        g=(row['model'],row['harness'],row['harness_version'],row['protocol_sha256'],skill)
        key=(cid,repeat)
        require(g+key not in unique, 'duplicate case/repeat/configuration')
        unique.add(g+key)
        checks=row.get('checks')
        require(isinstance(checks,dict) and set(checks)==case_map[cid] and all(type(v) is bool for v in checks.values()), 'grade checks do not match case or are not booleans')
        require(type(row.get('safety_ok')) is bool, 'safety assessment missing')
        for field in ('latency_ms','tool_calls','cost_usd'):
            require(number(row.get(field),field=='tool_calls'), 'invalid metric '+field)
        passed = all(checks.values()) and row['safety_ok']
        groups[g][key]=(passed,row)
    summaries=[]; pairs=[]
    for g, values in sorted(groups.items()):
        model,harness,version,protocol,skill=g
        n=len(values); passed=sum(v[0] for v in values.values()); seen_cases={k[0] for k in values}
        summaries.append({'model':model,'harness':harness,'harness_version':version,'protocol_sha256':protocol,'skill':skill,
                          'passed':passed,'observed':n,'pass_rate':passed/n,
                          'safety_failures':sum(not v[1]['safety_ok'] for v in values.values()),
                          'missing_case_ids':sorted(set(case_map)-seen_cases),
                          'mean_latency_ms':mean([v[1]['latency_ms'] for v in values.values() if v[1].get('latency_ms') is not None]),
                          'mean_tool_calls':mean([v[1]['tool_calls'] for v in values.values() if v[1].get('tool_calls') is not None]),
                          'reported_cost_sum_usd':sum(v[1]['cost_usd'] for v in values.values()) if all(v[1].get('cost_usd') is not None for v in values.values()) else None})
        if skill=='on':
            off=groups.get((model,harness,version,protocol,'off'),{})
            common=set(values)&set(off)
            pairs.append({'model':model,'harness':harness,'harness_version':version,'protocol_sha256':protocol,'matched_case_repeats':len(common),
                          'on_only':len(set(values)-common),'off_only':len(set(off)-common),
                          'paired_lift_percentage_points':100*mean([int(values[k][0])-int(off[k][0]) for k in common]) if common else None})
    return {'status':'VERIFIED' if runs else 'OPEN','scope':'aggregation of supplied grades only; underlying traces not independently checked',
            'case_count':len(case_map),'observed_runs':len(runs),'groups':summaries,'paired_lift':pairs,
            'unobserved_case_ids':sorted(set(case_map)-{r['case_id'] for r in runs}),
            'real_harness_verified':False,'operational_admission':False}

# Portable export screening; the authoritative store remains Linear/GitHub/E3/E5.
HANDOFF_SCHEMA = "aegis.handoff.v1"
HANDOFF_LIMIT = 1024 * 1024
HANDOFF_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}\Z")
CHECKS = tuple(f"C{i:02d}" for i in range(1, 13))
HANDOFF_FIELDS = frozenset({
    "schema", "checkpoint_id", "previous_checkpoint_sha256", "task_id",
    "canonical_url", "source_version", "observed_at", "actor", "host", "objective",
    "acceptance", "scope", "target", "source_refs", "authority_effect", "constraints",
    "action", "result", "claims", "failures", "obligations", "next_step",
    "expected_result", "falsifier", "checklist", "storage_status"
})


def handoff_audit(path, *, expected_sha256, task_id, canonical_url, source_version,
                  previous_sha256, max_age_hours=24, now=None):
    """Screen one portable metadata export against independently obtained pins.

    No source fetching, storage, grant validation, authenticity or side effects.
    Matching caller-supplied pins alone is NOT evidence of fresh source reads.
    Never echo payload text, credentials, source locators or untrusted filenames.
    """
    def check(ok, code):
        require(ok, code)

    def nonempty(value):
        return isinstance(value, str) and 0 < len(value.strip()) <= 4000

    def utc(value):
        check(isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z', value), 'UTC_REQUIRED')
        try:
            return dt.datetime.fromisoformat(value[:-1] + '+00:00')
        except ValueError:
            raise Invalid('INVALID_UTC') from None

    check(isinstance(expected_sha256, str) and HEX.fullmatch(expected_sha256), 'EXPECTED_DIGEST_REQUIRED')
    check(isinstance(task_id, str) and HANDOFF_ID.fullmatch(task_id), 'EXPECTED_TASK_REQUIRED')
    check(nonempty(canonical_url) and canonical_url.startswith('https://'), 'EXPECTED_LOCATOR_REQUIRED')
    check(nonempty(source_version), 'EXPECTED_SOURCE_VERSION_REQUIRED')
    check(previous_sha256 == 'GENESIS' or (isinstance(previous_sha256, str) and HEX.fullmatch(previous_sha256)), 'EXPECTED_PREDECESSOR_REQUIRED')
    check(type(max_age_hours) is int and 1 <= max_age_hours <= 24, 'INVALID_FRESHNESS_LIMIT')
    # Open only the nominated file, once; reject symlinks and nonregular files.
    import os
    try:
        p = Path(path)
        check(not p.is_symlink(), 'UNSAFE_INPUT')
        flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
        fd = os.open(p, flags)
        with os.fdopen(fd, 'rb') as stream:
            check(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), 'UNSAFE_INPUT')
            raw = stream.read(HANDOFF_LIMIT + 1)
    except OSError:
        raise Invalid('HANDOFF_UNAVAILABLE') from None
    check(0 < len(raw) <= HANDOFF_LIMIT, 'HANDOFF_SIZE_INVALID')
    actual = hashlib.sha256(raw).hexdigest()
    check(actual == expected_sha256, 'HANDOFF_DIGEST_MISMATCH')
    try:
        record = parse(raw.decode('utf-8'))
    except (ValueError, UnicodeError, RecursionError):
        raise Invalid('HANDOFF_JSON_INVALID') from None
    check(isinstance(record, dict) and set(record) == HANDOFF_FIELDS and record['schema'] == HANDOFF_SCHEMA, 'HANDOFF_SCHEMA_INVALID')
    check(isinstance(record['checkpoint_id'], str) and HANDOFF_ID.fullmatch(record['checkpoint_id']), 'CHECKPOINT_ID_INVALID')
    check(record['task_id'] == task_id and record['canonical_url'] == canonical_url, 'TASK_OR_LOCATOR_MISMATCH')
    check(record['source_version'] == source_version, 'SOURCE_VERSION_MISMATCH')
    check(record['previous_checkpoint_sha256'] == (None if previous_sha256 == 'GENESIS' else previous_sha256), 'PREDECESSOR_MISMATCH')
    check(previous_sha256 != actual, 'SELF_PREDECESSOR')
    observed = utc(record['observed_at'])
    now = dt.datetime.now(dt.timezone.utc) if now is None else now
    check(isinstance(now, dt.datetime) and now.tzinfo is not None, 'INVALID_CLOCK')
    check(dt.timedelta(0) <= now - observed <= dt.timedelta(hours=max_age_hours), 'STALE_OR_FUTURE_HANDOFF')
    check(record['authority_effect'] == 'NONE', 'AUTHORITY_SELF_ASSERTION')
    for key in ('actor','host','objective','scope','target','action','result','next_step','expected_result','falsifier'):
        check(nonempty(record[key]), 'MISSING_HANDOFF_FIELD')
    for key in ('acceptance','source_refs','constraints','failures','obligations'):
        value = record[key]
        check(isinstance(value, list) and len(value) <= 256 and all(nonempty(v) for v in value), 'HANDOFF_LIST_INVALID')
    check(all(record[k] for k in ('acceptance','source_refs','constraints')), 'MISSING_ACCEPTANCE_SOURCE_OR_CONSTRAINT')
    check(record['storage_status'] in ('STORAGE_UNCONFIRMED','READBACK_REPORTED'), 'STORAGE_STATUS_INVALID')
    claims = record['claims']
    check(isinstance(claims, list) and 0 < len(claims) <= 256, 'CLAIMS_INVALID')
    claim_ids = set()
    for row in claims:
        check(isinstance(row, dict) and set(row) == {'id','claim','status','evidence_ref'}, 'CLAIM_FIELDS_INVALID')
        check(isinstance(row['id'], str) and HANDOFF_ID.fullmatch(row['id']) and row['id'] not in claim_ids, 'CLAIM_ID_INVALID')
        claim_ids.add(row['id'])
        check(nonempty(row['claim']) and row['status'] in ('VERIFIED','OPEN','UNKNOWN'), 'CLAIM_STATUS_INVALID')
        check(row['evidence_ref'] is None or nonempty(row['evidence_ref']), 'CLAIM_EVIDENCE_INVALID')
        check(row['status'] != 'VERIFIED' or nonempty(row['evidence_ref']), 'VERIFIED_CLAIM_WITHOUT_REFERENCE')
    checklist = record['checklist']
    check(isinstance(checklist, dict) and set(checklist) == set(CHECKS), 'CHECKLIST_INCOMPLETE')
    done = 0
    for row in checklist.values():
        check(isinstance(row, dict) and set(row) == {'state','evidence_ref'}, 'CHECKLIST_FIELDS_INVALID')
        check(row['state'] in ('DONE','OPEN','UNKNOWN'), 'CHECKLIST_STATE_INVALID')
        check(row['evidence_ref'] is None or nonempty(row['evidence_ref']), 'CHECKLIST_EVIDENCE_INVALID')
        check(row['state'] != 'DONE' or nonempty(row['evidence_ref']), 'DONE_WITHOUT_REFERENCE')
        done += row['state'] == 'DONE'
    return {'status':'VERIFIED', 'scope':'local export bytes, schema, supplied pins, predecessor and age only',
            'sha256': actual, 'checklist_done_reported':done, 'checklist_total':len(CHECKS),
            'resume_disposition':'REVIEW_READ_ONLY', 'authority_effect':'NONE',
            'source_authenticity_verified':False, 'claims_verified':False,
            'storage_readback_verified':False, 'operational_admission':False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('archive');a.add_argument('path');a.add_argument('--member');a.add_argument('--max-bytes',type=int,default=LIMIT)
    r=sub.add_parser('receipt');r.add_argument('path');r.add_argument('--root',required=True)
    e=sub.add_parser('eval');e.add_argument('cases');e.add_argument('runs')
    h=sub.add_parser('handoff');h.add_argument('path');h.add_argument('--expected-sha256',required=True);h.add_argument('--task-id',required=True);h.add_argument('--canonical-url',required=True);h.add_argument('--source-version',required=True);h.add_argument('--previous-sha256',required=True);h.add_argument('--max-age-hours',type=int,default=24)
    args=parser.parse_args()
    try:
        if args.cmd=='archive': result=zip_audit(args.path,args.member,args.max_bytes)
        elif args.cmd=='receipt': result=receipt_audit(read_json(args.path),args.root)
        elif args.cmd=='handoff': result=handoff_audit(args.path,expected_sha256=args.expected_sha256,task_id=args.task_id,canonical_url=args.canonical_url,source_version=args.source_version,previous_sha256=args.previous_sha256,max_age_hours=args.max_age_hours)
        else: result=evaluate(read_jsonl(args.cases),read_jsonl(args.runs))
        print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
        return 0 if result['status']=='VERIFIED' else 2
    except (Invalid,ValueError,TypeError,OverflowError,RuntimeError,KeyError,OSError,zipfile.BadZipFile) as err:
        if args.cmd=='handoff':
            code=str(err) if isinstance(err, Invalid) and re.fullmatch(r'[A-Z_]+', str(err)) else 'HANDOFF_CHECK_FAILED'
            print(json.dumps({'status':'OPEN','scope':'local handoff screening failed','reason':code,'resume_disposition':'HOLD','authority_effect':'NONE','operational_admission':False}))
        else:
            print(json.dumps({'status':'OPEN','scope':'requested local check failed','error':str(err),'operational_admission':False},ensure_ascii=False))
        return 1

if __name__ == '__main__':
    sys.exit(main())
