#!/usr/bin/env python3
"""Fetch only the reviewed McEliece source revision into a fresh local checkout.

The compiler verifies every selected source file against the pinned inventory
before specializing it. This script does not build, measure, publish or change
any existing tree.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_mceliece_rate import SOURCE_COMMIT as UPSTREAM, sources as source_files, sha

REPOSITORY = 'https://github.com/open-quantum-safe/liboqs.git'


def prepare(output):
    output.mkdir(parents=True, exist_ok=False)
    env = {k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_TERMINAL_PROMPT='0', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
               GIT_NO_REPLACE_OBJECTS='1')
    commands = [
        ['git', 'init', '--quiet', str(output)],
        ['git', '-C', str(output), '-c', 'protocol.file.allow=never',
         'fetch', '--depth=1', '--no-tags', REPOSITORY, UPSTREAM],
        ['git', '-C', str(output), '-c', 'core.hooksPath=' + os.devnull,
         'checkout', '--detach', UPSTREAM],
    ]
    for i, command in enumerate(commands):
        result = subprocess.run(command, env=env, capture_output=True, timeout=180)
        (output / f'prepare-{i}.log').write_bytes(result.stdout + result.stderr)
        if result.returncode:
            raise RuntimeError('McEliece source preparation failed; retained checkout logs: ' + str(output))
    files = source_files(output)
    receipt = {'format':'crucible-mceliece-pinned-checkout-v1', 'repository':REPOSITORY, 'commit':UPSTREAM,
               'inventory_sha256':sha(ROOT / 'upstream/mceliece-rate/sources.json'),
               'files':{name:hashlib.sha256(data.encode()).hexdigest() for name,data in files.items()},
               'commands':commands}
    (output / 'source-receipt.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = prepare(args.output.resolve())
    print(json.dumps({'source_commit':result['commit'], 'verified_files':len(result['files'])}))
