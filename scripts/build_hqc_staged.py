#!/usr/bin/env python3
"""Build one exact candidate HQC tuple from pinned upstream Git objects.

No download, registration, collection or installation. The operator supplies the
source checkout and pinned OpenSSL dependency. Output must be a fresh directory.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from crucible_schemes import catalogue as c
from crucible_schemes.hqc_staged import RELEASE, UPSTREAM, alpha_power, rs_generator, sizes, validate
from scripts.build_openssl import ARCHIVE_SHA256 as OPENSSL_ARCHIVE


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_files(source):
    inventory = c.read(ROOT / 'upstream/hqc-v51/sources.json')
    if inventory['commit'] != UPSTREAM:
        raise ValueError('Unexpected HQC source inventory')
    env = {**os.environ, 'GIT_NO_LAZY_FETCH': '1', 'GIT_TERMINAL_PROMPT': '0',
           'GIT_NO_REPLACE_OBJECTS': '1'}
    def git(*args):
        return subprocess.check_output(['git', '-C', str(source), *args], env=env, timeout=30)
    if git('rev-parse', 'HEAD').decode().strip() != UPSTREAM:
        raise ValueError('Expected the exact HQC v5.1 source commit')
    result = {}
    for name, expected in inventory['files'].items():
        if not re.fullmatch(r'(?:src/(?:common|ref)/(?:hqc-1/)?|lib/fips202/)[\w.-]+\.[ch]|LICENSE', name):
            raise ValueError('Unexpected upstream source path')
        raw = git('show', UPSTREAM + ':' + name)
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError('Pinned HQC source changed')
        result[name] = raw
    return result


def define(text, name, value):
    pattern = rf'(?m)^(#define\s+{re.escape(name)}\s+)\S+'
    result, count = re.subn(pattern, lambda match: match[1] + str(value), text)
    if count != 1:
        raise ValueError('Expected one definition of ' + name)
    return result


def parameter_header(original, p):
    result = original.decode()
    values = {'PARAM_N': p['n'], 'PARAM_N1': p['rs_length'], 'PARAM_N2': p['rm_length'],
              'PARAM_N1N2': p['code_length'], 'PARAM_OMEGA': p['secret_weight'],
              'PARAM_OMEGA_E': p['error_weight'], 'PARAM_OMEGA_R': p['encryption_weight'],
              'PARAM_K': p['rs_dimension'], 'PARAM_T': p['rs_delta'],
              'PARAM_G': 2 * p['rs_delta'] + 1, 'PARAM_N_MU': str((1 << 32) // p['n']) + 'ULL',
              'UTILS_REJECTION_THRESHOLD': ((1 << 24) // p['n']) * p['n']}
    if p['secret_weight'] != 67:
        values.update(PARAM_SECURITY=0, PARAM_SECURITY_BYTES=0, PARAM_DFR_EXP=0)
    for name, value in values.items():
        result = define(result, name, value)
    result, count = re.subn(r'#define RS_POLY_COEFS [\s\S]*?(?=\n#define SEED_BYTES)',
                           '#define RS_POLY_COEFS ' + ', '.join(map(str, rs_generator(p['rs_delta']))) + '\n', result)
    if count != 1:
        raise ValueError('Unexpected RS generator layout')
    return result.encode()


def rs_header(original, p):
    result = original.decode()
    arrays = {
        'alpha_ij_pow': ('uint16_t', [[alpha_power((i + 1) * j) for j in range(1, p['rs_length'])]
                                    for i in range(2 * p['rs_delta'])]),
        'eval_alpha_pow': ('uint8_t', [[alpha_power(-(2 * p['rs_delta'] + i) * j)
                                      for j in range(1, p['rs_delta'] + 1)]
                                     for i in range(p['rs_dimension'])]),
    }
    for name, (kind, rows) in arrays.items():
        literal = f'static const {kind} {name}[{len(rows)}][{len(rows[0])}] = {{\n'
        literal += ''.join('    {' + ', '.join(map(str, row)) + '},\n' for row in rows) + '};'
        result, count = re.subn(rf'static const {kind} {name}\[[\s\S]*?\n?\}};', lambda _: literal, result, count=1)
        if count != 1:
            raise ValueError('Unexpected RS table layout for ' + name)
    return result.encode()


def specialize(original, config):
    p = validate(config['parameters'])
    if config['sizes'] != sizes(p):
        raise ValueError('Encoded sizes do not match the specified tuple')
    result = {}
    for name, data in original.items():
        basename = name.rsplit('/', 1)[-1]
        if basename in result:
            raise ValueError('Ambiguous upstream source basename')
        result[basename] = data
    for name in ('hqc.h', 'parsing.h', 'vector.h'):
        if result[name].count(b'#include <immintrin.h>\n') != 1:
            raise ValueError('Unexpected portable header layout')
        result[name] = result[name].replace(b'#include <immintrin.h>\n', b'')
    result['parameters.h'] = parameter_header(result['parameters.h'], p)
    result['reed_solomon.h'] = rs_header(result['reed_solomon.h'], p)
    api = define(result['hqc-kem.h'].decode(), 'CRYPTO_PUBLICKEYBYTES', str(config['sizes']['public_key']) + 'U')
    api = define(api, 'CRYPTO_CIPHERTEXTBYTES', str(config['sizes']['ciphertext']) + 'U')
    if p['secret_weight'] != 67:
        api = api.replace('"HQC-1"', f'"Crucible HQC research w{p["secret_weight"]} r{p["rm_repetitions"]}"')
    result['hqc-kem.h'] = api.encode()
    if not re.fullmatch('[0-9a-f]{64}', config['id']):
        raise ValueError('Invalid configuration ID')
    result['construction.h'] = ('#define EXPECTED_CONFIGURATION "' + config['id'] + '"\n').encode()
    return result


def dependency(path):
    record = c.read(path)
    if (record.get('format') != 'crucible-dependency-build-v1' or
            record.get('source_version') != '3.6.3' or
            record.get('source_archive_sha256') != OPENSSL_ARCHIVE or
            sha(record['library']) != record['library_sha256']):
        raise ValueError('Pinned OpenSSL dependency identity mismatch')
    return record


def build(source, output, configuration, openssl, sanitizers='none'):
    if sanitizers not in ('none', 'undefined', 'address,undefined'):
        raise ValueError('Unsupported sanitizer selection')
    definition = c.construction('hqc', RELEASE)
    specification = c.read(c.ROOT / 'schemes/hqc/constructions' / RELEASE / 'specification.json')
    if specification['source']['inventory_sha256'] != sha(ROOT / 'upstream/hqc-v51/sources.json'):
        raise ValueError('Upstream inventory differs from this construction specification')
    config = c.select(definition, configuration=configuration)
    dep = dependency(openssl)
    original = source_files(source)
    files = specialize(original, config)
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    src = output / 'source'
    src.mkdir()
    for name, data in files.items():
        (src / name).write_bytes(data)
    compiler = shutil.which('cc')
    if compiler is None:
        raise ValueError('A local C compiler is required')
    compiler = str(Path(compiler).resolve())
    commands, objects = [], []
    for name in sorted(files):
        if not name.endswith('.c'):
            continue
        obj = output / (Path(name).stem + '.o')
        command = [compiler, '-std=c11', '-O3', '-fPIC', '-Wall', '-Wextra', '-Werror',
                   '-I', str(src), '-c', str(src / name), '-o', str(obj)]
        if sanitizers != 'none':
            command += ['-fsanitize=' + sanitizers, '-fno-sanitize-recover=all', '-fno-omit-frame-pointer']
        completed = subprocess.run(command, capture_output=True, timeout=180)
        (output / (name + '.log')).write_bytes(completed.stdout + completed.stderr)
        if completed.returncode:
            raise RuntimeError('HQC compilation failed; see retained source log')
        commands.append(command)
        objects.append(str(obj))
    library = output / 'libconstruction.a'
    command = ['ar', 'rcs', str(library), *objects]
    subprocess.run(command, check=True, capture_output=True, timeout=60)
    commands.append(command)
    record = {'format': 'crucible-parameterized-native-build-v1', 'scheme': 'hqc', 'release': RELEASE,
              'configuration': config['id'], 'parameters': config['parameters'],
              'specification_sha256': definition['specification_sha256'], 'source_commit': UPSTREAM,
              'source_url': 'https://gitlab.com/pqc-hqc/hqc.git',
              'source_inventory_sha256': sha(ROOT / 'upstream/hqc-v51/sources.json'),
              'original_source_sha256': {name: hashlib.sha256(raw).hexdigest() for name, raw in original.items()},
              'builder_sha256': sha(__file__), 'parameter_builder_sha256': sha(ROOT / 'crucible_schemes/hqc_staged.py'),
              'library': str(library), 'library_sha256': sha(library),
              'libraries': [str(library), dep['library']], 'base_library_sha256': dep['library_sha256'],
              'include': str(src), 'includes': [str(src), *dep['includes']],
              'compiler_path': compiler, 'compiler': subprocess.check_output([compiler, '--version'], text=True),
              'sanitizers': sanitizers,
              'commands': commands,
              'source_files': [{'path': name, 'sha256': hashlib.sha256(raw).hexdigest()}
                               for name, raw in sorted(files.items())],
              'randomness': 'The selected implementation links the separately inventoried OpenSSL system-entropy provider.',
              'checks': 'Compilation is not conformance or admission. No resource collection is performed.'}
    (output / 'artifact.json').write_text(json.dumps(record, indent=2, sort_keys=True) + '\n')
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--configuration', required=True)
    parser.add_argument('--dependency', type=Path, required=True)
    parser.add_argument('--sanitizers', choices=['none', 'undefined', 'address,undefined'], default='none',
                        help='Instrumentation is for functional qualification, never performance reports')
    args = parser.parse_args()
    result = build(args.source.resolve(), args.output.resolve(), args.configuration, args.dependency.resolve(), args.sanitizers)
    print(json.dumps({'configuration': result['configuration'], 'dependency': str(args.output.resolve() / 'artifact.json')}))
