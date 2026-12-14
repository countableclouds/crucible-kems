"""The main website binding must be complete, explicit and reproducible."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from crucible_schemes import publication as p


class PublicationTests(unittest.TestCase):
    def test_all_approved_bindings_resolve_to_complete_routes(self):
        entries = p.registry()
        self.assertEqual(len(entries), 17)
        self.assertEqual(sum(len(x['profiles']) for x in entries), 501)
        for entry in entries:
            bound = p.resolve(entry)
            self.assertEqual(bound['scheme_id'], entry['website_scheme'])
            self.assertEqual(len(bound['implementation']['sha256']), 64)

    def test_mr39_keeps_the_same_profile_mapping_as_more_bindings_join(self):
        entry = next(x for x in p.registry() if x['scheme'] == 'mr39')
        bound = p.resolve(entry)
        self.assertEqual([x['profile_id'] for x in bound['profiles']],
                         [f'mr39-m{m}' for m in (9, 11, 14, 18, 23, 30, 39, 50, 64, 81)])
        self.assertEqual(p.c.digest(bound),
                         '2126f1e4009d2bdedd48300167a6aacb0137bf65c0246a964d83d5e195f20d6f')

    def test_csidh_binds_the_complete_ordered_website_profile_list(self):
        entry = next(x for x in p.registry() if x['scheme'] == 'csidh-kem')
        bound = p.resolve(entry)
        self.assertEqual((bound['version'], bound['implementation']['id']),
                         ('csidh-action-v1', 'native-v1'))
        self.assertEqual([x['profile_id'] for x in bound['profiles']],
                         [f'csidh-n{n}' for n in range(11, 75)])
        # Digest of the entire order, implementation and receiver protocol pins.
        self.assertEqual(p.c.digest(bound),
                         '4d0ef331798e901bbf6740eebe0c914d749bc55231cadf40005f3ef524f973c9')
        changed = deepcopy(entry)
        changed['profiles'][0], changed['profiles'][1] = changed['profiles'][1], changed['profiles'][0]
        with self.assertRaisesRegex(ValueError, 'complete declared stage route'):
            p.resolve(changed)

    def test_missing_stage_or_unregistered_main_implementation_rejected(self):
        entry = deepcopy(p.registry()[0])
        entry['profiles'] = entry['profiles'][:-1]
        with self.assertRaisesRegex(ValueError, 'complete declared stage route'): p.resolve(entry)
        entry = deepcopy(p.registry()[0]); entry['implementation'] = 'unregistered'
        with self.assertRaisesRegex(ValueError, 'Unknown implementation'): p.resolve(entry)

    def test_selection_and_changes_do_not_execute_old_code(self):
        selected = p.changed_jobs(only='dhkem-x25519@1')
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]['release'], '1')
        with self.assertRaisesRegex(ValueError, 'No approved'): p.changed_jobs(only='missing')
        with patch.object(p.subprocess, 'check_output', return_value='docs/WORKFLOW.md\n'):
            self.assertEqual(p.changed_jobs('a' * 40), [])
        with self.assertRaisesRegex(ValueError, 'Invalid comparison commit'): p.changed_jobs('--bad-ref')

    def test_explicit_all_selects_every_approved_route_without_a_diff_filter(self):
        expected = {x['website_scheme'] + '@' + x['website_version'] for x in p.registry()}
        with patch.object(p.subprocess, 'check_output', side_effect=AssertionError('all must not inspect a changed-only subset')):
            selected = p.changed_jobs('a' * 40, only='all')
        self.assertEqual(len(selected), 17)
        self.assertEqual({x['key'] for x in selected}, expected)
        self.assertEqual(sum(len(x['profiles']) for x in p.registry()), 501)
        self.assertEqual([x['key'] for x in p.changed_jobs(only='dhkem-x25519@1')], ['dhkem-x25519@1'])
        for selector in ('ALL', ' all ', 'all@1', 'unknown-scheme'):
            with self.subTest(selector=selector), self.assertRaisesRegex(ValueError, 'No approved'):
                p.changed_jobs(only=selector)

    def test_direct_adapter_and_instrument_changes_trigger_the_right_bindings(self):
        old = json.dumps({'bindings': p.registry()}).encode()
        with patch.object(p.subprocess, 'check_output', side_effect=['implementations/dh_research_adapter.c\n', old]):
            self.assertEqual([x['key'] for x in p.changed_jobs('a' * 40)], ['teaching-dh-kem@7'])
        with patch.object(p.subprocess, 'check_output', side_effect=['instruments/stack8m/runner.c\n', old]):
            self.assertEqual(len(p.changed_jobs('a' * 40)), 17)
        for name in ('schemes/teaching-dh-kem/constructions/7/README.md', 'scripts/reproduce_hqc_attack.py'):
            with patch.object(p.subprocess, 'check_output', return_value=name + '\n'):
                self.assertEqual(p.changed_jobs('a' * 40), [])

    def test_archive_capacity_is_checked_without_expanding_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'report.zip'
            with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr('large.json', b'x' * 10000)
            p.check_archive_limits(path)
            with patch.object(p, 'MAX_UPLOAD', 1):
                with self.assertRaisesRegex(ValueError, 'compressed limit'):
                    p.check_archive_limits(path)
            with patch.object(p, 'MAX_EXPANDED', 100):
                with self.assertRaisesRegex(ValueError, 'expanded'):
                    p.check_archive_limits(path)


if __name__ == '__main__': unittest.main()
