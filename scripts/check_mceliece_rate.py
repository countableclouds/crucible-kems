#!/usr/bin/env python3
"""Check the native candidate against retained independent Python transcripts.

Synthetic test keys only. No benchmark, installation, activation or collection.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_mceliece_rate import build, sha, RELEASE
from crucible_schemes import catalogue as c, implementations, materialize


def qualify(source, openssl, output, weights, sanitizers='undefined'):
    definition = c.construction('classic-mceliece', RELEASE)
    snapshot = implementations.select(definition, 'reference-v1')
    reference = c.read(ROOT / 'tests/fixtures/mceliece-rate/reference.json')
    interface = ROOT / 'evaluation/kemkit/ce_kem.h'
    if sha(interface) != '7dcf514c1aefdbdc20cba8eddf203c8ba7e757e0a408af0fa05f301d7009c6ac':
        raise ValueError('Common ABI changed')
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    for weight in weights:
        folder = output / f't{weight}'
        config = c.select(definition, configuration=f'mceliece-v2-configuration-{weight-1}')
        artifact = build(source, openssl, folder, config['id'], sanitizers)
        p = next(r for r in reference['rows'] if r['t'] == weight)
        if config['parameters'] != {k:p[k] for k in config['parameters']}:
            raise ValueError('Reference tuple differs from construction')
        m, n, t = p['m'], p['n'], p['t']
        r = m * t; pk_size = r * ((n - r + 7) // 8)
        sk_size = 40 + t * ((m + 7) // 8) + ((1 << m) // 16) * (2 * m - 1) + n // 8
        ct_size = (r + 7) // 8
        checker = ROOT / 'tests/native/mceliece_rate_fixture_check.c'
        binary = folder / 'fixture-check'
        command = [artifact['compiler_path'], *artifact['flags'],
                   *[a for inc in artifact['includes'] for a in ('-I', inc)],
                   str(checker), *artifact['libraries'], '-o', str(binary)]
        compiled = subprocess.run(command, capture_output=True, timeout=180)
        (folder / 'fixture-compile.log').write_bytes(compiled.stdout + compiled.stderr)
        if compiled.returncode: raise RuntimeError('Fixture compilation failed: ' + str(folder))
        result = subprocess.run([str(binary)], capture_output=True, timeout=300)
        (folder / 'fixture-output.bin').write_bytes(result.stdout)
        (folder / 'fixture-error.log').write_bytes(result.stderr)
        if result.returncode or result.stderr:
            raise RuntimeError(f'Native fixture failed ({result.returncode}): {folder}')
        raw = result.stdout
        if len(raw) != 8 + pk_size + sk_size + 3 * (ct_size + 32) + 32 + 2 * n or raw[:4] != b'MCR1':
            raise ValueError('Incomplete native fixture encoding')
        attempts = int.from_bytes(raw[4:8], 'little')
        public = raw[8:8+pk_size]; private = raw[8+pk_size:8+pk_size+sk_size]
        if attempts != p['fixture_keygen_attempts'] or hashlib.sha256(public).hexdigest() != p['fixture_public_sha256']:
            raise ValueError('Native seeded key generation differs from independent Python reference: ' + p['candidate_id'])
        offset = 8 + pk_size + sk_size
        for expected in p['fixture_transcript_sha256']:
            transcript = raw[offset:offset+ct_size+32]; offset += ct_size + 32
            if hashlib.sha256(public + transcript).hexdigest() != expected:
                raise ValueError('Native encapsulation differs from independent Python reference: ' + p['candidate_id'])
        fallback = hashlib.shake_256(b'\0' + private[-n//8:] + bytes(ct_size)).digest(32)
        if raw[offset:offset+32] != fallback:
            raise ValueError('Native implicit rejection differs from specified hash')
        offset += 32
        support = struct.unpack('<' + 'H' * n, raw[offset:])
        expanded = hashlib.shake_256(b'\x40' + private[:32]).digest(n//8 + 4*(1<<m) + 2*t + 32)
        ticket_data = expanded[n//8:n//8 + 4*(1<<m)]
        tickets = [int.from_bytes(ticket_data[4*i:4*i+4], 'little') for i in range(1<<m)]
        permutation = sorted(range(1<<m), key=tickets.__getitem__)
        expected_support = tuple(int(f'{i:0{m}b}'[::-1], 2) for i in permutation[:n])
        if support != expected_support or private[-n//8:] != expanded[:n//8]:
            raise ValueError('Canonical control bits or fallback differ from successful seed')
        if private[32:40] != b'\xff'*4 + bytes(4):
            raise ValueError('Wrong non-f pivot marker')
        if sha(artifact['library']) != artifact['library_sha256']:
            raise ValueError('Native library changed during qualification')
        package = folder / 'package'
        materialized = materialize.prepare(definition, config, package, 'reference-v1')
        api_checks = {}
        for kind in ('api', 'entropy'):
            api_checker = ROOT / f'tests/native/mceliece_rate_{kind}_check.c'
            executable = folder / (kind + '-check')
            api_command = [artifact['compiler_path'], *artifact['flags'], '-I', str(interface.parent),
                           *[a for inc in artifact['includes'] for a in ('-I', inc)],
                           str(api_checker), str(package / 'adapter.c')]
            if kind == 'entropy': api_command.append(str(package / 'mceliece_openssl_randombytes.c'))
            api_command += [*artifact['libraries'], '-o', str(executable)]
            compiled = subprocess.run(api_command, capture_output=True, timeout=180)
            (folder / (kind + '-compile.log')).write_bytes(compiled.stdout + compiled.stderr)
            if compiled.returncode: raise RuntimeError('API compile failed: ' + str(folder))
            executed = subprocess.run([str(executable)], capture_output=True, timeout=300)
            (folder / (kind + '-output.log')).write_bytes(executed.stdout + executed.stderr)
            if executed.returncode or executed.stderr: raise RuntimeError('API check failed: ' + str(folder))
            actual = json.loads(executed.stdout)
            padding = (8-r%8 if r%8 else 0) + (8-(n-r)%8 if (n-r)%8 else 0)
            expected = ({'keys':3, 'exchanges':3, 'fallbacks':3, 'lengths':6, 'capacities':10,
                         'entropy_failures':2, 'sampler_exhaustion':1, 'malformed_pairs':16,
                         'padding_checks':padding, 'status':'passed'} if kind == 'api' else
                        {'fresh_keys':3, 'exchanges':3, 'status':'passed'})
            if actual != expected: raise ValueError('Incomplete API check coverage')
            api_checks[kind] = {'checks':actual, 'checker_sha256':sha(api_checker), 'binary_sha256':sha(executable), 'command':api_command}
        for name, digest in artifact['source_files'].items():
            if sha(folder / 'source' / name) != digest: raise ValueError('Generated source changed')
        rows.append({'configuration':config['id'], 'package_id':materialized['package_id'], 'api_checks':api_checks, 'parameters':p['candidate_id'], 'artifact_sha256':sha(folder / 'artifact.json'),
                     'native_fixture_sha256':hashlib.sha256(raw).hexdigest(),
                     'public_sha256':p['fixture_public_sha256'], 'keygen_attempts':attempts,
                     'exact_reference_transcripts':3, 'canonical_support':True,
                     'canonical_zero_syndrome_fallback':True, 'malformed_padding_and_entropy':True,
                     'private_key_bytes':sk_size, 'binary_sha256':sha(binary), 'command':command})
        print('Qualified ' + p['candidate_id'], file=sys.stderr, flush=True)
    report = {'format':'crucible-mceliece-rate-producer-conformance-v1',
              'scheme':'classic-mceliece', 'release':RELEASE, 'specification_sha256':definition['specification_sha256'],
              'implementation_sha256':c.digest(snapshot), 'interface_sha256':sha(interface),
              'reference_sha256':sha(ROOT / 'tests/fixtures/mceliece-rate/reference.json'), 'platform':platform.system(),
              'architecture':platform.machine(), 'sanitizers':sanitizers, 'rows':rows,
              'checker_sha256':sha(ROOT / 'tests/native/mceliece_rate_fixture_check.c'),
              'qualifier_sha256':sha(__file__), 'source_builder_sha256':sha(ROOT / 'scripts/build_mceliece_rate.py'),
              'scope':'One seeded key and three exact independent-reference transcripts per tuple, support serialization, padding and implicit rejection. Materialized common ABI, malformed/capacity/entropy failures and real-entropy linkage also checked. Not a program proof, exhaustive fuzz audit or constant-time certification.',
              'measurements':None, 'admission':False}
    (output / 'record.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--openssl', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--weights', default='all')
    parser.add_argument('--sanitizers', choices=['none','undefined','address,undefined'], default='undefined')
    args = parser.parse_args()
    weights = list(range(2,65)) if args.weights == 'all' else [int(t) for t in args.weights.split(',')]
    if not weights or len(weights) != len(set(weights)) or any(not 2 <= t <= 64 for t in weights):
        parser.error('Select distinct weights from 2 through 64')
    result = qualify(args.source.resolve(), args.openssl.resolve(), args.output.resolve(), weights, args.sanitizers)
    print(json.dumps({'passed':len(result['rows']), 'record':str(args.output / 'record.json')}))
