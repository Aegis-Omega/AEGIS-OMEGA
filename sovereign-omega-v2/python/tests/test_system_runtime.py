"""SystemSpec runtime: the invoice tracker runs, and its history replays exactly."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.dirname(__file__))

from system_runtime import SystemInstance  # noqa: E402
from test_system_spec import INVOICES  # noqa: E402


def tracker():
    system = SystemInstance(INVOICES)
    acme = system.create('client', {'title': 'Acme'})
    for due, paid in (('2027-01-10', False), ('2027-01-10', True), ('2027-02-01', False)):
        system.create('invoice', {'client': acme, 'amount_cents': 12500, 'due_on': due, 'paid': paid})
    return system


def late_ids(system, today):
    return [record['id'] for record in system.overdue(today)['late']]


class SystemRuntimeTest(unittest.TestCase):
    def test_only_unpaid_past_due_is_late(self):
        system = tracker()
        self.assertEqual(late_ids(system, '2027-01-10'), [])  # due today is not late
        self.assertEqual(late_ids(system, '2027-01-11'), [1])
        self.assertEqual(late_ids(system, '2027-03-01'), [1, 3])
        system.update('invoice', 1, {'paid': True})
        self.assertEqual(late_ids(system, '2027-03-01'), [3])

    def test_replay_gives_the_same_state(self):
        system = tracker()
        system.update('invoice', 3, {'paid': True})
        again = SystemInstance.replay(INVOICES, system.history, system.head)
        self.assertEqual(again.records('invoice'), system.records('invoice'))
        self.assertEqual(again.head, system.head)
        self.assertEqual(tracker().head, tracker().head)

    def test_tampered_history_is_refused(self):
        system = tracker()
        edited = system.history
        edited[1]['values']['amount_cents'] = 1
        reordered = system.history
        reordered[1], reordered[2] = reordered[2], reordered[1]
        junk = system.history
        junk[0] = 'x'
        for history in (edited, reordered, junk, system.history[:-1], system.history[1:]):
            with self.assertRaises(ValueError):
                SystemInstance.replay(INVOICES, history, system.head)

    def test_history_is_bound_to_its_spec(self):
        system = tracker()
        other = copy.deepcopy(INVOICES)
        other['name'] = 'other'
        with self.assertRaises(ValueError):
            SystemInstance.replay(other, system.history, system.head)

    def test_bad_writes_change_nothing(self):
        system = tracker()
        head, rows = system.head, system.records('invoice')
        good = {'client': 1, 'amount_cents': 1, 'due_on': '2027-01-01', 'paid': False}
        bad = [{**good, key: value} for key, value in (
            ('client', 99), ('client', True), ('amount_cents', 1.5), ('amount_cents', '1'),
            ('amount_cents', 2 ** 60), ('due_on', '2027-13-01'), ('due_on', '20270101'),
            ('paid', 0), ('paid', None), ('note', 'x'))]
        bad.append({k: v for k, v in good.items() if k != 'paid'})
        for values in bad:
            with self.assertRaises(ValueError, msg=values):
                system.create('invoice', values)
        for args in (('invoice', 99, {'paid': True}), ('invoice', 1, {}), ('ghost', 1, {'paid': True}),
                     ('client', 1, {'title': '\ud800'}), ('client', 1, {'title': 'x' * 2001})):
            with self.assertRaises(ValueError, msg=args):
                system.update(*args)
        self.assertEqual((system.head, system.records('invoice')), (head, rows))

    def test_returned_data_is_a_copy(self):
        system = tracker()
        system.records('client')[0]['title'] = 'changed'
        system.history[0]['values']['title'] = 'changed'
        self.assertEqual(system.records('client')[0]['title'], 'Acme')
        SystemInstance.replay(INVOICES, system.history, system.head)

    def test_missing_permission_blocks_the_operation(self):
        spec = copy.deepcopy(INVOICES)
        spec['permissions'] = ['data.read']
        with self.assertRaises(PermissionError):
            SystemInstance(spec).create('client', {'title': 'Acme'})
        spec['permissions'] = ['data.write']
        with self.assertRaises(PermissionError):
            SystemInstance(spec).records('client')
        with self.assertRaises(PermissionError):
            SystemInstance(spec).overdue('2027-01-01')

    def test_invalid_spec_never_runs(self):
        with self.assertRaises(ValueError):
            SystemInstance({**INVOICES, 'permissions': ['network']})


if __name__ == '__main__':
    unittest.main()
