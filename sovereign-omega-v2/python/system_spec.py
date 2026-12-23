"""SystemSpec v1: a generated system is data, never code.

EPISTEMIC TIER: T2 (schema). Deny by default: an unknown key, type, rule kind or
permission is an error, so a spec cannot ask for network access, e-mail, or
changes to gates, the audit log or its own permissions.
"""
from __future__ import annotations

import re

from canonical_envelope import payload_digest

SPEC_VERSION = '1'
PERMISSIONS = ('data.read', 'data.write', 'notify.in_app')
FIELD_TYPES = ('text', 'integer', 'date', 'boolean', 'ref')
MAX_ITEMS = 32
_NAME = re.compile(r'[a-z][a-z0-9_]{0,39}')


def validate_spec(spec) -> list[str]:
    """Return every reason to refuse the spec; an empty list means valid."""
    errors: list[str] = []
    if not _keys(spec, 'spec', ('spec_version', 'name', 'entities', 'rules',
                                'screens', 'permissions'), errors):
        return errors
    if spec.get('spec_version') != SPEC_VERSION:
        errors.append(f'spec: spec_version must be "{SPEC_VERSION}"')
    _name(spec.get('name'), 'spec', errors)

    entities = _named(spec.get('entities'), 'entities', errors)
    fields: dict[str, dict] = {}
    for entity_name, entity in entities.items():
        where = f'entity {entity_name}'
        _keys(entity, where, ('name', 'fields'), errors)
        fields[entity_name] = _named(entity.get('fields'), f'{where} fields', errors)

    for entity_name, entity_fields in fields.items():
        for field_name, field in entity_fields.items():
            where = f'field {entity_name}.{field_name}'
            kind = field.get('type')
            allowed = ('name', 'type', 'required') + (('ref',) if kind == 'ref' else ())
            _keys(field, where, allowed, errors)
            if field_name == 'id':
                errors.append(f'{where}: name "id" is reserved')
            if kind not in FIELD_TYPES:
                errors.append(f'{where}: unknown type')
            if not isinstance(field.get('required'), bool):
                errors.append(f'{where}: required must be true or false')
            if kind == 'ref' and not _known(field.get('ref'), entities):
                errors.append(f'{where}: ref names no entity')

    for rule_name, rule in _named(spec.get('rules'), 'rules', errors, minimum=0).items():
        where = f'rule {rule_name}'
        _keys(rule, where, ('name', 'kind', 'entity', 'date_field', 'done_field'), errors)
        if rule.get('kind') != 'overdue':
            errors.append(f'{where}: unknown kind')
        if not _known(rule.get('entity'), fields):
            errors.append(f'{where}: entity names no entity')
            continue
        for key, wanted in (('date_field', 'date'), ('done_field', 'boolean')):
            target = rule.get(key)
            entity_fields = fields[rule['entity']]
            if not _known(target, entity_fields) or entity_fields[target].get('type') != wanted:
                errors.append(f'{where}: {key} must name a {wanted} field')

    for screen_name, screen in _named(spec.get('screens'), 'screens', errors).items():
        _keys(screen, f'screen {screen_name}', ('name', 'entity'), errors)
        if not _known(screen.get('entity'), entities):
            errors.append(f'screen {screen_name}: entity names no entity')

    permissions = spec.get('permissions')
    if not isinstance(permissions, list) or len(permissions) > MAX_ITEMS:
        errors.append('spec: permissions must be a list')
    else:
        errors += [f'spec: permission not allowed: {p!r}'[:120]
                   for p in permissions if p not in PERMISSIONS]
    return errors


def spec_hash(spec) -> str:
    """Canonical SHA-256 of a valid spec; raises ValueError for an invalid one."""
    errors = validate_spec(spec)
    if errors:
        raise ValueError('; '.join(errors))
    return payload_digest(spec)


def _keys(value, where: str, allowed: tuple, errors: list[str]) -> bool:
    if not isinstance(value, dict):
        errors.append(f'{where}: must be an object')
        return False
    errors += [f'{where}: unknown key {k!r}'[:120] for k in value if k not in allowed]
    return True


def _name(value, where: str, errors: list[str]) -> bool:
    if isinstance(value, str) and _NAME.fullmatch(value):
        return True
    errors.append(f'{where}: name must match {_NAME.pattern}')
    return False


def _known(name, table: dict) -> bool:
    return isinstance(name, str) and name in table


def _named(items, where: str, errors: list[str], minimum: int = 1) -> dict[str, dict]:
    """A list of objects with unique valid names, keyed by name."""
    found: dict[str, dict] = {}
    if not isinstance(items, list) or not minimum <= len(items) <= MAX_ITEMS:
        errors.append(f'{where}: must be a list of {minimum} to {MAX_ITEMS} objects')
        return found
    for item in items:
        if not isinstance(item, dict):
            errors.append(f'{where}: every item must be an object')
        elif _name(item.get('name'), where, errors):
            if item['name'] in found:
                errors.append(f'{where}: duplicate name {item["name"]}')
            found[item['name']] = item
    return found
