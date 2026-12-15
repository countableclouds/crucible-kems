from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from crucible_schemes import catalogue as c, publication, reference_capabilities as caps, workflow
from crucible_schemes.native_v3 import native
import test_reference as fixtures


class ReferenceCapabilityTests(unittest.TestCase):
    tearDown = fixtures.ReferenceTests.tearDown
    evaluate = fixtures.ReferenceTests.evaluate

    def setUp(self):
        # The sandbox may hide the reader Mac's CPU label. This is explicitly a
        # synthetic plumbing environment around the INSECURE byte-copy fixture,
        # never a claim that this host is an identified production reference.
        host = native.host(); host.update(cpu='TEST-ONLY synthetic CPU', identified=True)
        override = patch.object(native, 'host', side_effect=lambda: deepcopy(host))
        override.start(); self.addCleanup(override.stop)
        fixtures.ReferenceTests.setUp(self)

    def prepare(self):
        self.evaluate('candidate')
        self.batch = c.read(self.root / 'candidate/batch.json')
        definition = self.batch['definition']; implementation = self.batch['implementation']
        self.binding = {'scheme_id': definition['scheme'], 'version': definition['release'],
            'scheme': definition['scheme'], 'release': definition['release'],
            'definition_sha256': c.digest(definition), 'specification_sha256': definition['specification_sha256'],
            'implementation': {'id': implementation['id'], 'sha256': c.digest(implementation)},
            'profiles': [{'profile_id': 'test-only', 'configuration': self.batch['entries'][0]['configuration'],
                          'protocol_sha256': 'a' * 64}]}
        self.contract = caps.contract(self.batch['profile']['sha256'], c.digest(self.batch['producer_inputs']))

    def test_native_rss_candidate_audits_without_executing_and_preserves_dates(self):
        self.prepare()
        with patch.object(workflow.benchmark, 'run', side_effect=AssertionError('Offline audit executed code')):
            result = caps.audit_candidate(self.root / 'candidate', self.root / 'audited',
                                          binding=self.binding, measurement=self.contract)
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(result['measurements_executed'], 0)
        self.assertFalse(result['publication_authorized'])
        self.assertEqual(result['collection'][0]['started_utc'], self.batch['entries'][0]['history'][0]['started_utc'])
        data = c.read(self.root / 'audited/resources.json')
        self.assertEqual(data['configurations'][0]['memory_evidence'], [])
        self.assertEqual(data['configurations'][0]['stack_evidence'], [])

    def test_self_test_eligibility_is_separate_from_diagnostic_retention(self):
        binding = {'scheme': 'mr39', 'release': 'mr39-ladder-v1'}
        check = {'configuration': 'a', 'trust': 'adapter-reported',
                 'result': {'event': 'adapter-check', 'status': 3},
                 'outcome': {'status': 'complete', 'exit_code': 0}}
        native = {'adapter_checks': [check]}
        caps.check_self_test(native, binding, 'a')
        for requirement in ({'scheme': 'qfesta-kem', 'release': 'qfesta-split-v1'},
                            {'scheme': 'dhkem-x25519', 'release': '1'}):
            with self.assertRaisesRegex(ValueError, 'self-test'):
                caps.check_self_test(native, requirement, 'a')
            success = deepcopy(native)
            success['adapter_checks'][0]['result']['status'] = 0
            caps.check_self_test(success, requirement, 'a')
        for change in ({'configuration': 'b'}, {'outcome': {'status': 'error', 'exit_code': 0}},
                       {'outcome': {'status': 'complete', 'exit_code': 1}},
                       {'result': {'event': 'unknown', 'status': 0}},
                       *({'result': {'event': 'adapter-check', 'status': code}} for code in (1, 2, 4, False))):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'self-test'):
                caps.check_self_test({'adapter_checks': [{**check, **change}]}, binding, 'a')
        for checks in ([], [check, check], None):
            with self.subTest(checks=checks), self.assertRaisesRegex(ValueError, 'self-test'):
                caps.check_self_test({'adapter_checks': checks}, binding, 'a')

    def test_changed_machine_producer_or_route_cannot_inherit_evidence(self):
        self.prepare()
        for field in ('profile_sha256', 'measurement_producer_sha256'):
            changed = {**self.contract, field: 'b' * 64}
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'approved binding, profile or producer'):
                caps.check_audited_batch(self.root / 'candidate', self.binding, changed)
        changed = deepcopy(self.binding); changed['profiles'][0]['configuration'] = 'f' * 64
        with self.assertRaisesRegex(ValueError, 'complete approved binding'):
            caps.check_audited_batch(self.root / 'candidate', changed, self.contract)

    def test_capability_contract_is_explicit_and_not_arbitrarily_weakened(self):
        original = caps.contract('a' * 64, 'b' * 64)
        for change in ({'not_requested': ['process_rss', 'companion_stack', 'massif']},
                       {'required': ['native_timing']}, {'memory_mode': 'auto'},
                       {'sampling': {**workflow.SAMPLING, 'workers': 1}},
                       {'format': 'crucible-reference-timing-rss-v2'}, {'extra': True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                caps.validate_contract({**original, **change})

    def test_reference_epoch_and_mode_have_a_distinct_activation_identity(self):
        first = caps.contract('a' * 64, 'b' * 64)
        second = caps.contract('c' * 64, 'b' * 64)
        binding = {'test': 'binding'}; producer = 'd' * 64
        self.assertNotEqual(caps.fingerprint(binding, producer, first), caps.fingerprint(binding, producer, second))
        self.assertNotEqual(caps.fingerprint(binding, producer, first), c.digest({'binding': binding, 'producer': producer}))

    def test_failed_diagnostics_cannot_be_reclassified_as_not_requested(self):
        self.prepare()
        folder = self.root / 'candidate' / self.batch['entries'][0]['bundle']
        value = c.read(folder / 'workflow.json'); value['outcomes'][0]['massif'] = {'status': 'failed', 'detail': 'saved failure'}
        (folder / 'workflow.json').write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, 'relabeled as unrequested'):
            caps.check_audited_batch(self.root / 'candidate', self.binding, self.contract)

    def test_incomplete_required_measurements_are_rejected(self):
        self.prepare()
        original = c.read(self.root / 'candidate/resources.json')
        for metric in ('computation', 'memory_components'):
            changed = deepcopy(original); evidence = changed['configurations'][0]['native_evidence'][0]
            evidence[metric]['keygen' if metric == 'computation' else 'keygen:rss']['complete'] = False
            (self.root / 'candidate/resources.json').write_text(json.dumps(changed))
            with self.subTest(metric=metric), self.assertRaisesRegex(ValueError, 'timing or process RSS is incomplete'):
                caps.check_audited_batch(self.root / 'candidate', self.binding, self.contract)

    def test_inventory_corruption_fails_the_independent_audit(self):
        self.prepare()
        path = self.root / 'candidate/resources.json'
        path.write_text(path.read_text() + ' ')
        with patch.object(workflow.benchmark, 'run', side_effect=AssertionError('Executed code')):
            with self.assertRaisesRegex(ValueError, 'inventory mismatch'):
                caps.audit_candidate(self.root / 'candidate', self.root / 'corrupt-audit',
                                     binding=self.binding, measurement=self.contract)

    def test_unidentified_platform_is_not_accepted(self):
        self.prepare()
        path = self.root / 'candidate/resources.json'; value = c.read(path)
        value['configurations'][0]['native_evidence'][0]['platform_identified'] = False
        path.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, 'Unidentified'):
            caps.check_audited_batch(self.root / 'candidate', self.binding, self.contract)

    def test_old_publication_contract_still_rejects_rss_only_evidence(self):
        self.prepare()
        entry = {'website_scheme': self.binding['scheme'], 'website_version': self.binding['release']}
        key = entry['website_scheme'] + '@' + entry['website_version']
        folder = self.root / 'candidate' / self.batch['entries'][0]['bundle']
        with patch.object(publication, 'registry', return_value=[entry]), \
             patch.object(publication, 'resolve', return_value=self.binding), \
             patch.object(workflow.benchmark, 'run', side_effect=AssertionError('Publication executed code')):
            with self.assertRaisesRegex(ValueError, 'Only complete full-memory'):
                publication.package(folder, self.root / 'old-contract.zip', key=key,
                                    commit='a' * 40, run_id='123', run_attempt='1')
        self.assertFalse((self.root / 'old-contract.zip').exists())


if __name__ == '__main__':
    unittest.main()
