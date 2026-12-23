"""Runs one SystemSpec: typed records, the overdue rule and a replayable history.

EPISTEMIC TIER: T2. State lives in memory and is changed only by create/update,
each appended to a hash chain that starts at the spec hash. The chain is not
signed: it detects edits against a head the caller kept, not a rewritten head.
No clock is read; the caller passes today's date.
"""
from __future__ import annotations

import copy
import re
from datetime import date

from canonical_envelope import payload_digest
from system_spec import spec_hash

MAX_TEXT = 2000
MAX_INTEGER = 2 ** 53 - 1  # exact in JavaScript too
_DATE = re.compile(r'\d{4}-\d{2}-\d{2}')
_ENVELOPE = ('seq', 'prev', 'op', 'entity', 'id', 'values', 'hash')


class SystemInstance:
    def __init__(self, spec) -> None:
        self.head = spec_hash(spec)  # raises ValueError for an invalid spec
        self._spec = copy.deepcopy(spec)
        self._fields = {e['name']: {f['name']: f for f in e['fields']} for e in self._spec['entities']}
        self._rows: dict[str, dict[int, dict]] = {name: {} for name in self._fields}
        self._history: list[dict] = []

    def create(self, entity: str, values: dict) -> int:
        self._allow('data.write')
        self._check(entity, values, partial=False)
        record_id = len(self._rows[entity]) + 1  # nothing is ever deleted
        self._commit('create', entity, record_id, values)
        return record_id

    def update(self, entity: str, record_id: int, changes: dict) -> None:
        self._allow('data.write')
        self._check(entity, changes, partial=True)
        if type(record_id) is not int or record_id not in self._rows[entity]:
            raise ValueError(f'{entity}: no record {record_id!r}')
        self._commit('update', entity, record_id, changes)

    def records(self, entity: str) -> list[dict]:
        self._allow('data.read')
        return [{'id': i, **row} for i, row in self._rows[entity].items()]

    def overdue(self, today: str) -> dict[str, list[dict]]:
        """Per rule, the records dated before today and not marked done."""
        _date(today, 'today')
        return {
            rule['name']: [r for r in self.records(rule['entity'])
                           if r.get(rule['date_field'], today) < today and r.get(rule['done_field']) is not True]
            for rule in self._spec['rules']
        }

    @property
    def history(self) -> list[dict]:
        return copy.deepcopy(self._history)

    @classmethod
    def replay(cls, spec, history: list, head: str) -> 'SystemInstance':
        """Rebuild from history, refusing anything that does not end exactly at head."""
        system = cls(spec)
        for event in history:
            if not isinstance(event, dict) or set(event) != set(_ENVELOPE):
                raise ValueError('history: malformed event')
            if event['op'] == 'create':
                system.create(event['entity'], event['values'])
            elif event['op'] == 'update':
                system.update(event['entity'], event['id'], event['values'])
            else:
                raise ValueError('history: unknown operation')
            if payload_digest(system._history[-1]) != payload_digest(event):
                raise ValueError(f'history: event {len(system._history)} does not replay')
        if system.head != head:
            raise ValueError('history: does not end at the expected head')
        return system

    def _commit(self, op: str, entity: str, record_id: int, values: dict) -> None:
        body = {'seq': len(self._history) + 1, 'prev': self.head, 'op': op,
                'entity': entity, 'id': record_id, 'values': dict(values)}
        digest = payload_digest(body)  # before any change, so a failure changes nothing
        self._history.append({**body, 'hash': digest})
        self._rows[entity].setdefault(record_id, {}).update(values)
        self.head = digest

    def _allow(self, permission: str) -> None:
        if permission not in self._spec['permissions']:
            raise PermissionError(f'spec does not grant {permission}')

    def _check(self, entity, values, partial: bool) -> None:
        if not isinstance(entity, str) or entity not in self._fields:
            raise ValueError(f'unknown entity {entity!r}')
        fields = self._fields[entity]
        if not isinstance(values, dict) or not values:
            raise ValueError(f'{entity}: values must be a non-empty object')
        unknown = [k for k in values if k not in fields]
        if unknown:
            raise ValueError(f'{entity}: unknown field {unknown[0]!r}')
        if not partial:
            missing = [n for n, f in fields.items() if f['required'] and n not in values]
            if missing:
                raise ValueError(f'{entity}: missing {missing[0]}')
        for name, value in values.items():
            self._check_value(f'{entity}.{name}', fields[name], value)

    def _check_value(self, where: str, field: dict, value) -> None:
        kind = field['type']
        if kind == 'text':
            ok = isinstance(value, str) and len(value) <= MAX_TEXT and _utf8(value)
        elif kind == 'boolean':
            ok = isinstance(value, bool)
        elif kind == 'integer':
            ok = type(value) is int and abs(value) <= MAX_INTEGER
        elif kind == 'ref':
            ok = type(value) is int and value in self._rows[field['ref']]
        else:
            _date(value, where)
            return
        if not ok:
            raise ValueError(f'{where}: not a valid {kind}')


def _utf8(text: str) -> bool:
    try:
        text.encode('utf-8')
    except UnicodeEncodeError:
        return False
    return True


def _date(value, where: str) -> None:
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        raise ValueError(f'{where}: date must be YYYY-MM-DD')
    try:
        date.fromisoformat(value)
    except ValueError:
        raise ValueError(f'{where}: no such date') from None
