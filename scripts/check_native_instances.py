#!/usr/bin/env python3
"""Check bounded website generation at each candidate's smallest and endpoint tuple.

Uses the same uninstrumented core and adapter as resource collection. It does
not collect performance data, install workers, admit schemes or publish keys.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from crucible_schemes import catalogue as c
from scripts import build_native_instance


def check(scheme, source, dependency, output):
    if scheme == 'hqc':
        from scripts.build_hqc_staged import build as build_core
        release = 'staged-v51-research-v4'
    elif scheme == 'classic-mceliece':
        from scripts.build_mceliece_rate import build as build_core
        release = 'rate-research-v2'
    else:
        raise ValueError('Unknown candidate')
    definition = c.construction(scheme, release)
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    record = {'format': 'crucible-native-instance-boundary-check-v1', 'scheme': scheme,
              'release': release, 'admission': False, 'measurements': None, 'checks': rows}
    for alias in ({'hqc': ['hqc-v4-configuration-1', 'hqc-v4-configuration-67'],
                   'classic-mceliece': ['mceliece-v2-configuration-1', 'mceliece-v2-configuration-63']}[scheme]):
        config = c.select(definition, configuration=alias)
        directory = output / alias
        directory.mkdir()
        build_core(source=source, openssl=dependency, output=directory / 'core', configuration=config['id'])
        result = build_native_instance.build(scheme, release, config['id'], 'reference-v1',
                                            directory / 'core/artifact.json', directory / 'instance')
        rows.append({'configuration': config['id'], 'alias': alias,
                     'build_receipt_sha256': build_native_instance.sha(directory / 'instance/build.json'),
                     'functional_check': result['functional_check']})
        (output / 'record.json').write_text(json.dumps(record, indent=2, sort_keys=True) + '\n')
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scheme', choices=['hqc', 'classic-mceliece'], required=True)
    for name in ('source', 'dependency', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    result = check(args.scheme, args.source.resolve(), args.dependency.resolve(), args.output.resolve())
    print(json.dumps({'scheme': args.scheme, 'configurations': len(result['checks'])}))
