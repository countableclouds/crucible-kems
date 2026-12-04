#!/usr/bin/env python3
"""Qualify the selected HQC candidate tuples without collecting resources.

Two separate executables exercise the common boundary with deterministic test
entropy, and the actual materialized implementation with its OpenSSL provider.
Neither executable is a measurement driver.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from crucible_schemes import catalogue as c, implementations, materialize
from crucible_schemes.hqc_staged import RELEASE
from scripts.build_hqc_staged import build, sha

INTERFACE_SHA256 = '7dcf514c1aefdbdc20cba8eddf203c8ba7e757e0a408af0fa05f301d7009c6ac'


def qualify(source, openssl, output, configurations=None, sanitizers='undefined'):
    definition = c.construction('hqc', RELEASE)
    rows = definition['configurations'] if configurations is None else [
        c.select(definition, configuration=name) for name in configurations]
    if not rows or len({row['id'] for row in rows}) != len(rows):
        raise ValueError('Select a nonempty set of distinct configurations')
    interface = ROOT / 'evaluation/kemkit/ce_kem.h'
    if sha(interface) != INTERFACE_SHA256:
        raise ValueError('Changed common native interface requires qualification review')
    snapshot = implementations.select(definition, 'reference-v1')
    output.mkdir(parents=True, exist_ok=False)
    receipts = []
    for config in rows:
        folder = output / config['alias']
        dep = build(source, folder / 'dependency', config['id'], openssl, sanitizers)
        dependency_path = folder / 'dependency/artifact.json'
        package_path = folder / 'package'
        package = materialize.prepare(definition, config, package_path, 'reference-v1')
        commands, results = [], {}
        for kind in ('api', 'entropy'):
            checker = ROOT / f'tests/native/hqc_staged_{kind}_check.c'
            binary = folder / (kind + '-check')
            command = [dep['compiler_path'], '-std=c11', '-O3', '-Wall', '-Wextra', '-Werror',
                       '-I', str(interface.parent),
                       *[arg for include in dep['includes'] for arg in ('-I', include)],
                       str(checker), str(package_path / 'adapter.c')]
            if kind == 'entropy':
                command.append(str(package_path / 'hqc_openssl_randombytes.c'))
            command += [*dep['libraries'], '-o', str(binary)]
            if sanitizers != 'none':
                command += ['-fsanitize=' + sanitizers, '-fno-sanitize-recover=all', '-fno-omit-frame-pointer']
            compiled = subprocess.run(command, capture_output=True, timeout=180)
            (folder / (kind + '-compile.log')).write_bytes(compiled.stdout + compiled.stderr)
            if compiled.returncode:
                raise RuntimeError('Functional checker failed to compile; retained log: ' + str(folder))
            executed = subprocess.run([str(binary)], capture_output=True, timeout=180)
            (folder / (kind + '-output.log')).write_bytes(executed.stdout + executed.stderr)
            if executed.returncode or executed.stderr:
                raise RuntimeError('Functional checker failed; retained log: ' + str(folder))
            actual = json.loads(executed.stdout)
            expected = ({'keys': 4, 'exchanges': 4, 'exact_fallbacks': 8, 'malformed_ciphertexts': 32,
                         'length_checks': 6, 'capacity_checks': 10, 'entropy_failures': 3,
                         'canonical_public_key_checks': 8 - config['parameters']['n'] % 8, 'status': 'passed'}
                        if kind == 'api' else {'fresh_keys': 3, 'honest_exchanges': 3, 'status': 'passed'})
            if actual != expected:
                raise ValueError('Functional checks did not report complete coverage')
            commands.append(command)
            results[kind] = {'checks': actual, 'checker_sha256': sha(checker),
                             'binary_sha256': sha(binary)}
        if sha(dep['library']) != dep['library_sha256'] or sha(dep['libraries'][1]) != dep['base_library_sha256']:
            raise ValueError('Dependency changed during qualification')
        for row in dep['source_files']:
            if sha(folder / 'dependency/source' / row['path']) != row['sha256']:
                raise ValueError('Generated source changed during qualification')
        receipts.append({'configuration': config['id'], 'parameters': config['parameters'],
                         'package_id': package['package_id'], 'dependency_sha256': sha(dependency_path),
                         'library_sha256': dep['library_sha256'], 'compiler': dep['compiler'],
                         'commands': commands, 'results': results})
        print('Qualified ' + config['alias'], file=sys.stderr, flush=True)
    receipt = {'format': 'crucible-hqc-staged-producer-conformance-v1',
               'scheme': 'hqc', 'release': RELEASE, 'specification_sha256': definition['specification_sha256'],
               'implementation_sha256': c.digest(snapshot), 'interface_sha256': INTERFACE_SHA256,
               'platform': platform.system(), 'architecture': platform.machine(), 'sanitizers': sanitizers,
               'checker_sha256': sha(__file__), 'builder_sha256': sha(ROOT / 'scripts/build_hqc_staged.py'),
               'openssl_dependency_sha256': sha(openssl), 'results': receipts,
               'measurements': None, 'admission': False,
               'scope': 'Finite API/upstream byte-equivalence and real-entropy linkage checks. '
                        'Independent mathematical-oracle and official endpoint KAT evidence are separate. '
                        'No DFR certification, constant-time claim, exhaustive memory safety or measurement qualification.'}
    (output / 'record.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--dependency', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--configurations', help='Comma-separated IDs or aliases; omitted means all 67')
    parser.add_argument('--sanitizers', choices=['none', 'undefined', 'address,undefined'], default='undefined')
    args = parser.parse_args()
    configurations = args.configurations.split(',') if args.configurations else None
    result = qualify(args.source.resolve(), args.dependency.resolve(), args.output.resolve(), configurations, args.sanitizers)
    print(json.dumps({'passed_configurations': len(result['results']), 'record': str(args.output / 'record.json')}))
