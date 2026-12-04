#!/usr/bin/env python3
"""Build a bounded CPQ1 generator from the exact measured operation adapter.

No default/registry mutation, installation, performance collection or publication.
This internal transport contains the shared key and must never be exposed as a
public endpoint. The website adapter is responsible for withholding that key.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from crucible_schemes import catalogue as c,implementations,materialize,benchmark

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(scheme,release,configuration,implementation,dependency,output):
    definition=c.construction(scheme,release);config=c.select(definition,configuration=configuration)
    snapshot=implementations.select(definition,implementation,configuration=config['id'])
    if snapshot['backend']['kind']!='native':raise ValueError('This generator requires a reviewed native operation adapter')
    dep=c.read(dependency)
    if dep.get('sanitizers')!='none':raise ValueError('Deployable generator requires an explicitly uninstrumented dependency')
    if (dep.get('format')!='crucible-parameterized-native-build-v1' or dep.get('scheme')!=scheme
            or dep.get('release')!=release or dep.get('specification_sha256')!=definition['specification_sha256']
            or dep.get('configuration')!=config['id']):
        raise ValueError('Generator dependency must match exact construction and configuration')
    sizes=config['sizes']
    if sizes['shared_secret']!=32 or any(type(sizes[k]) is not int or not 0<sizes[k]<1000000 for k in ('public_key','private_key','ciphertext')):
        raise ValueError('Unsupported bounded generator encodings')
    includes,libraries,evidence=benchmark.dependency_inputs(dependency,config,snapshot['backend'])
    if (len(libraries)!=2 or str(libraries[0])!=dep['library']
            or sha(libraries[1])!=dep.get('base_library_sha256')):
        raise ValueError('Generator requires the exact core and cryptographic dependency libraries')
    output.mkdir(parents=True,exist_ok=False)
    package=output/'package';prepared=materialize.prepare(definition,config,package,implementation)
    header=output/'native_instance_config.h'
    header.write_text('#define INSTANCE_CONFIGURATION "'+config['id']+'"\n'+''.join(
        f'#define INSTANCE_{name}_BYTES {sizes[field]}\n' for name,field in [('PK','public_key'),('SK','private_key'),('CT','ciphertext')]))
    compiler=shutil.which('cc')
    if not compiler:raise ValueError('C compiler required')
    compiler=str(Path(compiler).resolve());binary=output/'worker'
    helper_sources=[package/Path(name).name for name in snapshot['backend'].get('sources',[]) if name.endswith('.c')]
    source=ROOT/'implementations/native_instance.c';interface=ROOT/'evaluation/kemkit/ce_kem.h'
    command=[compiler,'-std=c11','-O3','-Wall','-Wextra','-Werror','-pthread','-I',str(output),'-I',str(interface.parent),
             *[v for inc in includes for v in ('-I',str(inc))],str(source),str(package/'adapter.c'),
             *map(str,helper_sources),*map(str,libraries),'-o',str(binary)]
    result=subprocess.run(command,capture_output=True,timeout=180)
    (output/'compile.log').write_bytes(result.stdout+result.stderr)
    if result.returncode:raise RuntimeError('Generator compile failed: '+str(output))
    record={'format':'crucible-native-instance-build-v1','scheme':scheme,'release':release,'configuration':config['id'],
            'specification_sha256':definition['specification_sha256'],'implementation_sha256':c.digest(snapshot),
            'package_id':prepared['package_id'],'dependency_sha256':sha(dependency),
            'sources':{str(path.relative_to(ROOT)):sha(path) for path in (source,interface,Path(__file__))},
            'header_sha256':sha(header),'binary':str(binary),'binary_sha256':sha(binary),
            'libraries':[{'path':str(path),'sha256':sha(path)} for path in libraries],
            'command':command,'compiler':subprocess.check_output([compiler,'--version'],text=True),
            'sizes':sizes,'transport':'CPQ1 internal one-draw public-key/ciphertext/shared-key/agreement packet',
            'activation':False,'functional_check':'pending'}
    record_path=output/'build.json';record_path.write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
    result=subprocess.run([str(binary),'generate'],capture_output=True,timeout=25)
    (output/'check-error.log').write_bytes(result.stderr)
    if result.returncode or result.stderr:raise RuntimeError('One-draw generator check failed: '+str(output))
    raw=result.stdout;expected=17+sizes['public_key']+sizes['ciphertext']+32
    if len(raw)!=expected or raw[:4]!=b'CPQ1' or struct.unpack('>III',raw[4:16])!=(sizes['public_key'],sizes['ciphertext'],32) or raw[16] not in (0,1):
        raise ValueError('Invalid bounded generator packet')
    record['functional_check']={'honest_draws':1,'reported_agreement':bool(raw[16]),'packet_bytes':len(raw)}
    record_path.write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
    if not raw[16]:raise ValueError('Honest disagreement retained; do not resample')
    if sha(binary)!=record['binary_sha256']:raise ValueError('Generator changed during check')
    return record

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('scheme','release','configuration'):parser.add_argument('--'+name,required=True)
    parser.add_argument('--implementation',default='reference-v1')
    parser.add_argument('--dependency',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();r=build(args.scheme,args.release,args.configuration,args.implementation,args.dependency.resolve(),args.output.resolve())
    print(json.dumps({'configuration':r['configuration'],'worker':r['binary'],'functional_check':r['functional_check']}))
