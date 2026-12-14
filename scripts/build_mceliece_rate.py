#!/usr/bin/env python3
"""Build the isolated rate-path native candidate from pinned source files.

No installation, admission, benchmark, website mutation or network activity.
The caller supplies the exact liboqs source checkout and an OpenSSL artifact.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from crucible_schemes import catalogue as c
from scripts.build_openssl import ARCHIVE_SHA256 as OPENSSL_ARCHIVE

RELEASE = 'rate-research-v2'

SOURCE_SUBDIR = 'src/kem/classic_mceliece/pqclean_mceliece348864_clean'
SOURCE_COMMIT = '5a1a854b0dc9f2141bdc771c555ee60c37950183'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def replace_once(data, old, new):
    if data.count(old) != 1:
        raise ValueError('Unexpected pinned source layout: ' + old[:70])
    return data.replace(old, new)


def sources(source):
    inventory = json.loads((ROOT / 'upstream/mceliece-rate/sources.json').read_text())
    if inventory['commit'] != SOURCE_COMMIT:
        raise ValueError('Unexpected source commit')
    result = {}
    for name, expected in inventory['files'].items():
        if not re.fullmatch(r'[a-zA-Z0-9_]+\.[ch]|LICENSE', name):
            raise ValueError('Unexpected source path')
        path = source / SOURCE_SUBDIR / name
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError('Pinned McEliece source changed: ' + name)
        result[name] = raw.decode('utf-8')
    return result


def specialize(original, row):
    result = dict(original)
    m, n, t = row['m'], row['n'], row['t']
    expected = next(((bits, 8*((3488*bits*t + 6143)//6144), t) for bits in range(2, 13)
                     if 8*((3488*bits*t + 6143)//6144) <= (1 << bits)), None)
    if type(t) is not int or not 2 <= t <= 64 or expected != (m, n, t):
        raise ValueError('Tuple differs from the exact rate rule')
    tau, threshold = t, 1 << m
    while n < threshold:
        tau *= 2
        threshold //= 2
    p = result['params.h']
    for name, old, new in [('GFBITS', 12, m), ('SYS_N', 3488, n), ('SYS_T', 64, t)]:
        p = replace_once(p, f'#define {name} {old}', f'#define {name} {new}')
    p = replace_once(p, '#define IRR_BYTES (SYS_T * 2)', '#define GF_BYTES ((GFBITS + 7) / 8)\n#define IRR_BYTES (SYS_T * GF_BYTES)')
    extra = (f'\n#define FIELD_MODULUS {row["field_modulus_bits"]}\n#define SAMPLE_TAU {tau}\n'
             '#define EXTENSION_COEFFICIENTS {' + ','.join(map(str, row['extension_coefficients_low_first'][:-1])) + '}\n')
    result['params.h'] = p + extra
    # The field element wire width is ceil(m/8), but the seed sampler always
    # consumes TWO bytes per extension coefficient, as specified.
    util = result['util.c']
    start, end = util.index('void store_gf'), util.index('uint32_t load4')
    util = util[:start] + '''void store_gf(unsigned char *dest, gf a) {
    for (int i = 0; i < GF_BYTES; ++i) dest[i] = (unsigned char)(a >> (8 * i));
}
uint16_t load_gf(const unsigned char *src) {
    unsigned a = 0;
    for (int i = 0; i < GF_BYTES; ++i) a |= (unsigned)src[i] << (8 * i);
    return (gf)(a & GFMASK);
}

''' + util[end:]
    result['util.c'] = replace_once(util, 'return a >> 4;', 'return a >> (16 - GFBITS);')
    result['decrypt.c'] = replace_once(result['decrypt.c'], 'sk += 2;', 'sk += GF_BYTES;')
    pk = replace_once(result['pk_gen.c'], 'sk += 2;', 'sk += GF_BYTES;')
    pk = replace_once(pk, 'memcpy(pk + i * PK_ROW_BYTES, mat[i] + PK_NROWS / 8, PK_ROW_BYTES);', '''for (j = 0; j < PK_ROW_BYTES; ++j) {
            unsigned index = PK_NROWS / 8 + j;
            unsigned value = mat[i][index] >> (PK_NROWS % 8);
            if (PK_NROWS % 8 && index + 1 < SYS_N / 8)
                value |= (unsigned)mat[i][index + 1] << (8 - PK_NROWS % 8);
            pk[i * PK_ROW_BYTES + j] = (unsigned char)value;
        }
        if (PK_NCOLS % 8) pk[(i + 1) * PK_ROW_BYTES - 1] &= (1U << (PK_NCOLS % 8)) - 1U;''')
    result['pk_gen.c'] = pk
    control = result['controlbits.c']
    control = replace_once(control, 'void controlbitsfrompermutation(', 'int controlbitsfrompermutation(')
    control = replace_once(control, 'while (1) {', '{')
    control = replace_once(control, 'if (diff == 0) {\n            break;\n        }', '''OPENSSL_cleanse(temp, sizeof temp);
        OPENSSL_cleanse(pi_test, sizeof pi_test);
        return diff == 0 ? 0 : -1;''')
    control = control.replace('OQS_MEM_cleanse', 'OPENSSL_cleanse')
    control = replace_once(control, 'OPENSSL_cleanse(temp, (size_t)n * 2);', 'OPENSSL_cleanse(temp, sizeof temp);')
    control = replace_once(control, 'OPENSSL_cleanse(pi_test, (size_t)n);', 'OPENSSL_cleanse(pi_test, sizeof pi_test);')
    result['controlbits.c'] = control
    result['controlbits.h'] = result['controlbits.h'].replace('#include <oqs/common.h>', '#include <openssl/crypto.h>').replace('extern void controlbitsfrompermutation(', 'extern int controlbitsfrompermutation(')
    result['compat.h'] = '#define PQCLEAN_VLA(type, name, count) type name[count]\n'
    result['crypto_declassify.h'] = '#include <stddef.h>\nstatic inline void crypto_declassify(void *p, size_t n) {(void)p; (void)n;}\n'
    result['randombytes.h'] = '#include <stddef.h>\n#include <stdint.h>\nint randombytes(uint8_t *, size_t);\n'
    for name in ('gf.c', 'benes.c', 'research_kem.h', 'research_kem.c'):
        result[name] = (ROOT / 'upstream/mceliece-rate' / name).read_text()
    # These replaced entry points are never linked in addition to the generic ones.
    for name in ('operations.c', 'encrypt.c', 'aes256ctr.c', 'transpose.c'):
        result.pop(name, None)
    return result


def build(source, openssl, output, configuration, sanitizer='none'):
    if sanitizer not in ('none', 'undefined', 'address,undefined'):
        raise ValueError('Unsupported instrumentation')
    definition = c.construction('classic-mceliece', RELEASE)
    config = c.select(definition, configuration=configuration)
    row = config['parameters']
    spec_path = ROOT / 'schemes/classic-mceliece/constructions' / RELEASE / 'specification.json'
    spec = c.read(spec_path)
    if spec['source']['inventory_sha256'] != sha(ROOT / 'upstream/mceliece-rate/sources.json'):
        raise ValueError('Source inventory differs from the exact specification')
    dep = json.loads(openssl.read_text())
    if (dep.get('format') != 'crucible-dependency-build-v1' or dep.get('source_version') != '3.6.3'
            or dep.get('source_archive_sha256') != OPENSSL_ARCHIVE
            or sha(dep['library']) != dep['library_sha256']):
        raise ValueError('OpenSSL dependency identity mismatch')
    originals = sources(source)
    files = specialize(originals, row)
    files['construction.h'] = '#define EXPECTED_CONFIGURATION "' + config['id'] + '"\n'
    output.mkdir(parents=True, exist_ok=False)
    src = output / 'source'; src.mkdir()
    for name, data in files.items(): (src / name).write_text(data)
    compiler = shutil.which('cc')
    if not compiler: raise ValueError('C compiler required')
    compiler = str(Path(compiler).resolve())
    flags = ['-std=c11', '-O3', '-fPIC', '-fno-strict-aliasing', '-Wall', '-Wextra', '-Werror']
    if sanitizer != 'none': flags += ['-fsanitize=' + sanitizer, '-fno-sanitize-recover=all', '-fno-omit-frame-pointer']
    includes = [str(src), *dep['includes']]
    commands, objects = [], []
    for name in sorted(files):
        if not name.endswith('.c'): continue
        obj = output / (Path(name).stem + '.o')
        command = [compiler, *flags, *[a for inc in includes for a in ('-I', inc)], '-c', str(src / name), '-o', str(obj)]
        result = subprocess.run(command, capture_output=True, timeout=180)
        (output / (name + '.log')).write_bytes(result.stdout + result.stderr)
        if result.returncode: raise RuntimeError('Native compile failed: ' + str(output / (name + '.log')))
        commands.append(command); objects.append(str(obj))
    library = output / 'libmceliece-rate.a'
    command = ['ar', 'rcs', str(library), *objects]
    subprocess.run(command, check=True, capture_output=True, timeout=60); commands.append(command)
    record = {'format':'crucible-parameterized-native-build-v1', 'source_commit':SOURCE_COMMIT,
              'scheme':'classic-mceliece', 'release':RELEASE, 'configuration':config['id'],
              'parameters':row, 'specification_sha256':definition['specification_sha256'],
              'source_inventory_sha256':sha(ROOT / 'upstream/mceliece-rate/sources.json'),
              'builder_sha256':sha(__file__), 'source_files':{name:sha(src / name) for name in sorted(files)},
              'library':str(library), 'library_sha256':sha(library), 'libraries':[str(library), dep['library']],
              'base_library_sha256':dep['library_sha256'], 'openssl_dependency_sha256':sha(openssl), 'includes':includes, 'compiler_path':compiler,
              'compiler':subprocess.check_output([compiler, '--version'], text=True), 'flags':flags,
              'sanitizers':sanitizer, 'commands':commands, 'admission':False, 'measurements':None}
    (output / 'artifact.json').write_text(json.dumps(record, indent=2, sort_keys=True) + '\n')
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--dependency', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--configuration', required=True)
    parser.add_argument('--sanitizers', choices=['none','undefined','address,undefined'], default='none')
    args = parser.parse_args()
    result = build(args.source.resolve(), args.dependency.resolve(), args.output.resolve(), args.configuration, args.sanitizers)
    print(json.dumps({'parameters':result['configuration'], 'artifact':str(args.output / 'artifact.json')}))
