"""Explicit native-timing/RSS contract for an offline reference-batch candidate.

The old website full-memory publication contract is unchanged. This checker is
preparation for a separately versioned producer/receiver bridge; it neither
authorizes an epoch nor uploads evidence. A caller must obtain its contract from
reviewed configuration, never infer approval from an uploaded machine label.
"""
from pathlib import Path

from . import catalogue as c, implementations, qualification, reference_reports, workflow
from .evidence import json_from

FORMAT = 'crucible-reference-timing-rss-v1'
OPERATIONS = ('keygen', 'encapsulate', 'decapsulate')


def contract(profile_sha256, measurement_producer_sha256):
    for value in (profile_sha256, measurement_producer_sha256):
        if not isinstance(value, str) or not implementations.SHA.fullmatch(value):
            raise ValueError('Reference contract needs exact machine and measurement producer identities')
    return {'format': FORMAT, 'profile_sha256': profile_sha256,
            'measurement_producer_sha256': measurement_producer_sha256,
            'native_profile': 'serialized-native-honest-v3',
            'sampling': dict(workflow.SAMPLING), 'memory_mode': 'rss',
            'required': ['communication', 'native_timing', 'process_rss'],
            'not_requested': ['companion_stack', 'massif']}


def validate_contract(value):
    if (type(value) is not dict or c.canonical(value) != c.canonical(contract(value.get('profile_sha256'),
                                                   value.get('measurement_producer_sha256')))):
        raise ValueError('Unsupported reference measurement capability contract')
    return value


def fingerprint(binding, publication_producer_sha256, measurement):
    validate_contract(measurement)
    if not isinstance(publication_producer_sha256, str) or not implementations.SHA.fullmatch(publication_producer_sha256):
        raise ValueError('Invalid publication producer identity')
    # Keep this distinct from the existing v1/v2 activation fingerprint. The
    # reference epoch/mode must change desired work even if source is unchanged.
    return c.digest({'binding': bind(binding, measurement), 'producer': publication_producer_sha256})


def bind(binding, measurement):
    """The activation already commits to every binding field; add an exact mode."""
    validate_contract(measurement)
    if 'measurement' in binding and binding['measurement'] != measurement:
        raise ValueError('Binding already names a different reference measurement')
    return {**binding, 'measurement': measurement}


def check_self_test(native, binding, configuration):
    # Native diagnostics retain all outcomes. Only a successful worker with
    # CE_OK, or CE_UNSUPPORTED for an optional hook, can enter a comparison.
    checks = native.get('adapter_checks')
    if type(checks) is not list or len(checks) != 1 or type(checks[0]) is not dict:
        raise ValueError('Expected one adapter self-test per reference configuration')
    check = checks[0]
    result, outcome = check.get('result'), check.get('outcome')
    required = (binding['scheme'] == 'qfesta-kem' or
                (binding['scheme'], binding['release']) == ('dhkem-x25519', '1'))
    if (check.get('configuration') != configuration or check.get('trust') != 'adapter-reported'
            or type(outcome) is not dict or outcome.get('status') != 'complete'
            or type(outcome.get('exit_code')) is not int or outcome['exit_code'] != 0
            or type(result) is not dict or result.get('event') != 'adapter-check'
            or type(result.get('status')) is not int
            or result['status'] not in ((0,) if required else (0, 3))):
        raise ValueError('Failed, missing or mismatched adapter self-test')


def check_audited_batch(root, binding, measurement):
    """Check required coverage AFTER reference_reports.rebuild audited receipts.

    This lower-level helper is not a standalone receipt or integrity audit.
    It also retains original attempt dates instead of calling reuse a new run.
    """
    root = Path(root); validate_contract(measurement)
    batch, data = c.read(root / 'batch.json'), c.read(root / 'resources.json', limit=128_000_000)
    ids = [row['configuration'] for row in binding['profiles']]
    if (not ids or len(set(ids)) != len(ids) or batch['status'] != 'complete'
            or batch['profile']['sha256'] != measurement['profile_sha256']
            or c.digest(batch['producer_inputs']) != measurement['measurement_producer_sha256']
            or batch['definition']['scheme'] != binding['scheme']
            or batch['definition']['release'] != binding['release']
            or c.digest(batch['definition']) != binding['definition_sha256']
            or batch['definition']['specification_sha256'] != binding['specification_sha256']
            or {'id': batch['implementation']['id'], 'sha256': c.digest(batch['implementation'])} != binding['implementation']
            or [row['configuration']['id'] for row in batch['requests']] != ids
            or [row['configuration'] for row in batch['entries']] != ids
            or [row['configuration'] for row in data['configurations']] != ids):
        raise ValueError('Reference batch differs from the complete approved binding, profile or producer')
    collected = []
    for wanted, entry, row in zip(batch['requests'], batch['entries'], data['configurations']):
        if (wanted['memory_mode'] != 'rss' or wanted['sampling'] != measurement['sampling']
                or any(wanted['instruments'][key]['enabled'] is not False for key in ('stack', 'massif'))):
            raise ValueError('Reference request differs from declared instrument capabilities')
        outcomes = c.read(root / entry['bundle'] / 'workflow.json')
        if (outcomes['status'] != 'complete-with-unavailable' or len(outcomes['outcomes']) != 1
                or outcomes['outcomes'][0]['configuration'] != entry['configuration']):
            raise ValueError('Incomplete or mismatched native/RSS evaluation')
        outcome = outcomes['outcomes'][0]
        if (any(outcome[key]['status'] != 'measured' for key in ('native', 'rss'))
                or any(outcome[key] != {'status': 'unavailable', 'reason': 'Only process RSS requested'}
                       for key in ('stack', 'massif'))):
            raise ValueError('Failed or requested instruments cannot be relabeled as unrequested')
        if len(row['native_evidence']) != 1 or row['stack_evidence'] or row['memory_evidence']:
            raise ValueError('Unexpected reference instrument coverage')
        evidence = row['native_evidence'][0]
        if evidence['implementation'] != binding['implementation'] or evidence['platform_identified'] is not True:
            raise ValueError('Unidentified reference implementation or platform')
        profile = evidence['profile']
        if (profile['platform_context']['declaration']['reference_profile']['sha256'] != measurement['profile_sha256']
                or profile['method']['id'] != measurement['native_profile']
                or profile['sampling'] != measurement['sampling']):
            raise ValueError('Projected measurements differ from the declared reference contract')
        for operation in OPERATIONS:
            timing = evidence['computation'][operation]
            rss = evidence['memory_components'][operation + ':rss']
            if (timing['complete'] is not True
                    or timing['planned'] != timing['recorded'] or timing['recorded'] != 100
                    or timing['duration_ns']['n'] != 100
                    or rss['complete'] is not True or rss['values']['n'] != 5):
                raise ValueError('Required reference timing or process RSS is incomplete')
        attempt = entry['history'][-1]
        directory = root / entry['bundle'] / 'runs' / entry['configuration']
        path = directory / 'receipt.json'
        if not path.exists():
            path = directory / 'receipt.json.gz'
        native = json_from(path)
        check_self_test(native, binding, entry['configuration'])
        stamps = [qualification.timestamp(when) for when in (
            attempt['started_utc'], outcomes['started_utc'], native['started_at'],
            native['finished_at'], outcomes['finished_utc'], attempt['finished_utc'])]
        if stamps != sorted(stamps):
            raise ValueError('Native receipt is outside its original measurement interval')
        collected.append({'configuration': entry['configuration'], 'request_sha256': entry['request_sha256'],
                          'selected_attempt': entry['selected_attempt'], 'reused': entry['reused'],
                          'started_utc': attempt['started_utc'], 'finished_utc': attempt['finished_utc']})
    return {'format': 'crucible-reference-capability-audit-v1', 'status': 'complete',
            'measurement': measurement, 'configurations': len(ids), 'collection': collected,
            'measurements_executed': 0, 'publication_authorized': False}


def audit_candidate(source, output, *, binding, measurement):
    """Independent offline audit; executes no native code and performs no upload."""
    validate_contract(measurement)
    reference_reports.rebuild(source, output)
    return check_audited_batch(output, binding, measurement)
