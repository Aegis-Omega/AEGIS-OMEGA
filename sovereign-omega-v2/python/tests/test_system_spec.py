"""SystemSpec validator: a generated system is data, and anything unlisted is refused."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from system_spec import spec_hash, validate_spec  # noqa: E402

INVOICES = {
    'spec_version': '1',
    'name': 'invoice_tracker',
    'entities': [
        {'name': 'client', 'fields': [{'name': 'title', 'type': 'text', 'required': True}]},
        {'name': 'invoice', 'fields': [
            {'name': 'client', 'type': 'ref', 'ref': 'client', 'required': True},
            {'name': 'amount_cents', 'type': 'integer', 'required': True},
            {'name': 'due_on', 'type': 'date', 'required': True},
            {'name': 'paid', 'type': 'boolean', 'required': True},
        ]},
    ],
    'rules': [{'name': 'late', 'kind': 'overdue', 'entity': 'invoice',
               'date_field': 'due_on', 'done_field': 'paid'}],
    'screens': [{'name': 'invoices', 'entity': 'invoice'}],
    'permissions': ['data.read', 'data.write', 'notify.in_app'],
}


def changed(edit):
    spec = copy.deepcopy(INVOICES)
    edit(spec)
    return spec


class SystemSpecTest(unittest.TestCase):
    def assertRefused(self, spec, fragment):
        errors = validate_spec(spec)
        self.assertTrue(any(fragment in e for e in errors), f'{fragment!r} not in {errors}')

    def test_invoice_spec_is_valid(self):
        self.assertEqual(validate_spec(INVOICES), [])

    def test_hash_ignores_key_order_and_sees_changes(self):
        reordered = dict(reversed(list(INVOICES.items())))
        self.assertEqual(spec_hash(INVOICES), spec_hash(reordered))
        self.assertNotEqual(spec_hash(INVOICES), spec_hash(changed(lambda s: s.update(name='other'))))

    def test_hash_of_invalid_spec_raises(self):
        with self.assertRaises(ValueError):
            spec_hash({})

    def test_permissions_outside_the_allowlist(self):
        for extra in ('network', 'email.send', 'gates.write', 'audit.write', 'permissions.write'):
            self.assertRefused(changed(lambda s: s['permissions'].append(extra)), 'permission')

    def test_unknown_keys_are_refused_at_every_level(self):
        for edit in (
            lambda s: s.update(code='import os'),
            lambda s: s['entities'][0].update(hook='x'),
            lambda s: s['entities'][0]['fields'][0].update(default_sql='x'),
            lambda s: s['rules'][0].update(webhook='https://example.com'),
            lambda s: s['screens'][0].update(script='x'),
        ):
            self.assertRefused(changed(edit), 'unknown key')

    def test_broken_references_and_types(self):
        field = lambda s, i: s['entities'][1]['fields'][i]
        self.assertRefused(changed(lambda s: field(s, 0).update(ref='ghost')), 'ref')
        self.assertRefused(changed(lambda s: field(s, 1).update(type='money')), 'type')
        self.assertRefused(changed(lambda s: s['rules'][0].update(date_field='paid')), 'date_field')
        self.assertRefused(changed(lambda s: s['rules'][0].update(done_field='due_on')), 'done_field')
        self.assertRefused(changed(lambda s: s['screens'][0].update(entity='ghost')), 'entity')

    def test_rules_are_optional(self):
        self.assertEqual(validate_spec(changed(lambda s: s.update(rules=[]))), [])

    def test_names(self):
        self.assertRefused(changed(lambda s: s.update(name='Robert"; DROP')), 'name')
        self.assertRefused(changed(lambda s: s['entities'][0]['fields'][0].update(name='id')), 'reserved')
        self.assertRefused(changed(lambda s: s['entities'].append(s['entities'][0])), 'duplicate')

    def test_junk_is_refused_without_crashing(self):
        junk = (None, [], 'x', 1, 1.5, {}, [{}], [[]], [None], {'a': []}, True)
        for value in junk:
            self.assertTrue(validate_spec(value))
            for key in INVOICES:
                legal = (value == [] and key in ('rules', 'permissions')) or (value == 'x' and key == 'name')
                self.assertEqual(validate_spec({**INVOICES, key: value}) == [], legal, (key, value))
            for key in ('name', 'kind', 'entity', 'date_field', 'done_field'):
                if not (key == 'name' and value == 'x'):
                    self.assertTrue(validate_spec(changed(lambda s: s['rules'][0].update({key: value}))))
            for key in ('name', 'type', 'ref', 'required'):
                if not (key == 'required' and value is True) and not (key == 'name' and value == 'x'):
                    self.assertTrue(validate_spec(
                        changed(lambda s: s['entities'][1]['fields'][0].update({key: value}))))


if __name__ == '__main__':
    unittest.main()
