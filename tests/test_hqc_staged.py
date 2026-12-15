"""Candidate parameters and dispatch; native conformance is a separate gate."""
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from crucible_schemes import catalogue as c, implementations, publication
from crucible_schemes import hqc_staged as h
from scripts import build_hqc_staged as build, evaluate_on_ci as dispatch


class HQCStagedTests(unittest.TestCase):
    def test_exact_domain_and_published_endpoint(self):
        definition = c.construction('hqc', h.RELEASE)
        self.assertEqual(len(definition['configurations']), 67)
        self.assertEqual(c.construction('hqc')['release'], 'modeled-research-v3')
        for weight, row in enumerate(definition['configurations'], 1):
            p = h.tuple_for(weight)
            self.assertEqual(row['parameters'], p)
            self.assertEqual(row['sizes'], h.sizes(p))
            self.assertEqual(c.select(definition, parameters=p), row)
            self.assertTrue(h.primitive_prime(p['n']))
            self.assertFalse(any(h.primitive_prime(n) for n in range(p['code_length'] + 1, p['n'])))
        self.assertEqual(h.tuple_for(67), dict(zip(h.FIELDS, (17669, 67, 76, 76, 16, 15, 46, 3, 384, 17664))))
        self.assertEqual(h.sizes(h.tuple_for(67)), dict(public_key=2241, private_key=32, ciphertext=4433, shared_secret=32))
        for bad in (True, 0, 68, 1.0, '1'):
            with self.subTest(bad=bad), self.assertRaises(ValueError): h.tuple_for(bad)
        p = h.tuple_for(1); p['n'] += 1
        with self.assertRaises(ValueError): h.validate(p)
        self.assertEqual(h.tuple_for(1)['n'], 389)

    def test_candidate_is_not_automatically_published(self):
        registry = publication.registry()
        self.assertNotIn(h.RELEASE, json.dumps(registry))
        snapshot = implementations.select(c.construction('hqc', h.RELEASE), 'reference-v1')
        self.assertEqual(snapshot['backend']['kind'], 'native')
        self.assertIn('hqc_openssl_randombytes.c', json.dumps(snapshot))

    def test_rs_generator_has_exact_roots_and_degree(self):
        for delta in range(1, 16):
            polynomial = h.rs_generator(delta)
            self.assertEqual((len(polynomial), polynomial[-1]), (2 * delta + 1, 1))
            for exponent in range(1, 2 * delta + 1):
                value = 0
                for coefficient in reversed(polynomial):
                    value = h.gf_multiply(value, h.alpha_power(exponent)) ^ coefficient
                self.assertEqual(value, 0)

    def test_pinned_objects_reject_wrong_revision_or_changed_bytes(self):
        inventory = c.read(c.ROOT / 'upstream/hqc-v51/sources.json')
        with patch.object(build.subprocess, 'check_output', return_value=b'0' * 40 + b'\n'):
            with self.assertRaisesRegex(ValueError, 'exact HQC'): build.source_files(Path('fixture'))
        with patch.object(build.subprocess, 'check_output', side_effect=[(h.UPSTREAM + '\n').encode(), b'changed']):
            with self.assertRaisesRegex(ValueError, 'Pinned HQC source changed'): build.source_files(Path('fixture'))
        self.assertEqual(len(inventory['files']), 28)

    def test_all_67_dispatch_to_their_own_native_artifact(self):
        definition = c.construction('hqc', h.RELEASE)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); commands = []
            with patch.object(dispatch, 'ROOT', root), \
                    patch.object(dispatch.urllib.request, 'urlopen', side_effect=lambda *a, **kw: io.BytesIO(b'download stub')), \
                    patch.object(dispatch.subprocess, 'run', side_effect=lambda args, **kw: commands.append(args)), \
                    patch.object(dispatch.workflow, 'evaluate', return_value={'status': 'complete'}) as evaluate, \
                    patch.object(sys, 'argv', ['evaluate', '--scheme', 'hqc', '--release', h.RELEASE, '--configurations', '']), \
                    patch('builtins.print'):
                dispatch.main()
            cache = root / '.local/dispatch-dependencies'
            self.assertEqual([Path(args[1]).name for args in commands],
                             ['build_openssl.py', 'prepare_hqc_source.py'] + ['build_hqc_staged.py'] * 67)
            for args, row in zip(commands[2:], definition['configurations']):
                self.assertEqual(args[args.index('--configuration') + 1], row['id'])
                self.assertEqual(args[args.index('--dependency') + 1], str(cache / 'openssl/artifact.json'))
            options = evaluate.call_args.kwargs
            self.assertEqual(json.loads(options['dependency_map'].read_text()),
                             {row['id']: str(cache / row['id'] / 'artifact.json') for row in definition['configurations']})
            self.assertEqual(options['supporting_evidence']['hqc-source.json'], cache / 'hqc-source/source-receipt.json')
            self.assertNotIn('library-kats.json', options['supporting_evidence'])
            self.assertFalse((cache / 'liboqs.tar.gz').exists())


if __name__ == '__main__': unittest.main()
