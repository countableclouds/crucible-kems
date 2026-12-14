#!/usr/bin/env python3
"""Compare complete endpoint bytes with an independently compiled upstream KEM.

Only deterministic test entropy and the SHAKE/provider/platform shims differ
from the pinned liboqs component. No intermediate research parameters are used
in the original-source executable. Never run this as a benchmark.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.build_mceliece_rate import sources,sha


def check(source,artifact,output):
    a=json.loads(artifact.read_text())
    if (a['parameters']['m'],a['parameters']['n'],a['parameters']['t'])!=(12,3488,64):raise ValueError('Published endpoint required')
    if sha(a['library'])!=a['library_sha256'] or sha(a['libraries'][1])!=a['base_library_sha256']:raise ValueError('Library identity changed')
    output.mkdir(parents=True,exist_ok=False);src=output/'original-source';src.mkdir()
    originals=sources(source)
    for name,data in originals.items():(src/name).write_text(data)
    # Build the original component without a whole liboqs dispatch layer. These
    # are interface/cleansing shims; no algorithm file is edited.
    (src/'compat.h').write_text('#define PQCLEAN_VLA(type,name,count) type name[count]\n')
    (src/'crypto_declassify.h').write_text('#include <stddef.h>\nstatic inline void crypto_declassify(void*p,size_t n){(void)p;(void)n;}\n')
    (src/'randombytes.h').write_text('#include <stddef.h>\nint randombytes(unsigned char*,size_t);\n')
    (src/'fips202.h').write_text('#include <stddef.h>\nvoid shake256(unsigned char*,size_t,const unsigned char*,size_t);\n')
    (src/'oqs').mkdir();(src/'oqs/common.h').write_text('#include <openssl/crypto.h>\n#define OQS_MEM_cleanse OPENSSL_cleanse\n')
    checker=ROOT/'tests/native/mceliece_rate_endpoint_check.c'
    results={}
    for kind in ('original','generalized'):
        binary=output/kind
        command=[a['compiler_path'],*a['flags']]
        if kind=='original':
            command+=['-DMC_ORIGINAL_ENDPOINT','-I',str(src),
                      *[v for inc in a['includes'][1:] for v in ('-I',inc)],str(checker),
                      *[str(src/name) for name in sorted(originals) if name.endswith('.c') and name!='aes256ctr.c'],a['libraries'][1]]
        else:command += [*[v for inc in a['includes'] for v in ('-I',inc)],str(checker),*a['libraries']]
        command+=['-o',str(binary)]
        built=subprocess.run(command,capture_output=True,timeout=180)
        (output/(kind+'-compile.log')).write_bytes(built.stdout+built.stderr)
        if built.returncode:raise RuntimeError('Endpoint compile failed: '+str(output))
        ran=subprocess.run([str(binary)],capture_output=True,timeout=300)
        (output/(kind+'.bin')).write_bytes(ran.stdout);(output/(kind+'-run.log')).write_bytes(ran.stderr)
        if ran.returncode or ran.stderr:raise RuntimeError('Endpoint execution failed: '+str(output))
        results[kind]={'bytes':len(ran.stdout),'transcript_sha256':sha(output/(kind+'.bin')),
                       'binary_sha256':sha(binary),'command':command}
    if results['original']['bytes']!=3*(261120+6492+96+32) or results['original']['transcript_sha256']!=results['generalized']['transcript_sha256']:
        raise ValueError('Full endpoint public/private/ciphertext/shared-secret bytes differ')
    record={'format':'crucible-mceliece-published-endpoint-equivalence-v1','results':results,'exchanges':3,
            'artifact_sha256':sha(artifact),'checker_sha256':sha(checker),'driver_sha256':sha(__file__),
            'scope':'Exact complete bytes for three synthetic inputs against the pinned unmodified algorithm sources, not official NIST KATs or exhaustive equivalence. Provider/cleansing shims identified separately.',
            'shims':{str(p.relative_to(src)):sha(p) for p in src.rglob('*.h') if str(p.relative_to(src)) not in originals}}
    (output/'record.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
    return record

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--artifact',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();r=check(args.source.resolve(),args.artifact.resolve(),args.output.resolve())
    print(json.dumps({'exact_endpoint_exchanges':r['exchanges'],'record':str(args.output/'record.json')}))
