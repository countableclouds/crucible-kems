"""Publication intent and terminal evidence do not manufacture measurements."""
from copy import deepcopy
from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch
import zipfile

from crucible_schemes import publication as p

spec = importlib.util.spec_from_file_location('resource_publisher_cli', p.c.ROOT / 'scripts/publish_resources.py')
cli = importlib.util.module_from_spec(spec); spec.loader.exec_module(cli)


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ, {'GITHUB_REPOSITORY': p.REPOSITORY,
                                             'GITHUB_REPOSITORY_ID': p.REPOSITORY_ID})
        environment.start(); self.addCleanup(environment.stop)

    @classmethod
    def setUpClass(cls):
        cls.source = p.source_identity('a' * 40, 123, 2)
        cls.snapshot = p.desired(cls.source)
        cls.binding = next(row for row in cls.snapshot['bindings'] if row['binding']['scheme_id']=='dhkem-x25519'
                           and row['binding']['version']=='1')
        cls.key = 'dhkem-x25519@1'
        cls.expected = {k:cls.binding[k] for k in ('fingerprint','producer_sha256')}
        cls.expected['activation_id'] = 'b' * 64
        cls.job = {'id':'99','name':'Measure '+cls.key,'run_id':'123','run_attempt':'2',
                   'status':'completed','conclusion':'timed_out'}

    def receipt(self):
        return {'snapshot_id':'c'*64,'current':True,'bindings':[
            {'scheme_id':row['binding']['scheme_id'],'version':row['binding']['version'],
             'activation_id':'b'*64,'fingerprint':row['fingerprint'],'producer_sha256':row['producer_sha256']}
            for row in self.snapshot['bindings']]}

    def test_measurement_profiles_are_semantic_inputs_and_schedule_changes(self):
        paths={row['path'] for row in p.inputs()}
        self.assertIn('profiles/native-stack-watermark-8m-v1.json',paths)
        self.assertIn('profiles/linux-massif-worker-v2.json',paths)
        old=json.dumps({'bindings':p.registry()}).encode()
        with patch.object(p.subprocess,'check_output',side_effect=['profiles/linux-massif-worker-v2.json\n',old]):
            self.assertEqual(len(p.changed_jobs('a'*40)),17)

    def test_docs_only_source_change_preserves_fingerprints(self):
        another=p.desired(p.source_identity('d'*40,124,1))
        self.assertEqual(another['bindings'],self.snapshot['bindings'])
        self.assertNotEqual(another['source'],self.snapshot['source'])

    def test_stale_missing_conflicting_or_removed_activation_cannot_queue(self):
        selected=[job for job in p.jobs() if job['key']==self.key]
        self.assertEqual(p.activated_jobs(selected,self.snapshot,self.receipt())[0]['expected'],self.expected)
        for change in ('stale','missing','conflict','duplicate','removed'):
            receipt=self.receipt()
            if change=='stale':receipt['current']=False
            elif change=='missing':receipt['bindings'].pop()
            elif change=='conflict':receipt['bindings'][0]['fingerprint']='d'*64
            elif change=='duplicate':receipt['bindings'].append(receipt['bindings'][0])
            else:receipt['bindings']=[row for row in receipt['bindings'] if row['scheme_id']!='dhkem-x25519']
            with self.subTest(change=change),self.assertRaises(ValueError):p.activated_jobs(selected,self.snapshot,receipt)

    def test_planner_checks_current_main_and_announces_full_snapshot_before_queue(self):
        env={'GITHUB_SHA':'a'*40,'GITHUB_RUN_ID':'123','GITHUB_RUN_ATTEMPT':'2'}
        with patch.dict(os.environ,env),patch.object(cli,'github_json',return_value={'object':{'sha':'a'*40}}),\
                patch.object(cli,'upload_json',side_effect=[self.receipt(),{'accepted':True}]) as send:
            result=cli.plan_jobs(None,self.key,'https://crucible.invalid')
            self.assertEqual(len(result),1)
            self.assertEqual(len(send.call_args_list[0].args[0]['bindings']),17)
            self.assertEqual(send.call_args_list[1].args[0]['phase'],'queued')
        with patch.dict(os.environ,env),patch.object(cli,'github_json',return_value={'object':{'sha':'d'*40}}),\
                patch.object(cli,'upload_json') as send,self.assertRaises(ValueError):
            cli.plan_jobs(None,self.key,'https://crucible.invalid')
        send.assert_not_called()

    def measured_receipt(self):
        receipt = self.receipt()
        receipt['measurements'] = [
            {**{field: row[field] for field in ('scheme_id', 'version', 'activation_id')},
             'publication_id': 'd'*64} for row in receipt['bindings']]
        return receipt

    def attempted_receipt(self):
        receipt = self.measured_receipt()
        receipt['terminal_attempts'] = [
            {**{field: row[field] for field in ('scheme_id', 'version', 'activation_id')},
             'evidence_id': row['publication_id'], 'outcome': 'complete'}
            for row in receipt['measurements']]
        return receipt

    def test_unchanged_failures_are_retained_without_retrying_until_success(self):
        selected = p.jobs()
        for outcome in ('incomplete', 'failed', 'cancelled', 'timed_out'):
            receipt = self.attempted_receipt()
            receipt['measurements'][0]['publication_id'] = None
            receipt['terminal_attempts'][0].update(evidence_id='e'*64, outcome=outcome)
            saved = deepcopy(receipt)
            with self.subTest(outcome=outcome):
                self.assertEqual(p.activated_jobs(selected, self.snapshot, receipt, skip_attempted=True), [])
                # The explicit force path does not pass either skip option.
                self.assertEqual(len(p.activated_jobs(selected, self.snapshot, receipt)), len(selected))
                self.assertEqual(receipt, saved)
        env = {'GITHUB_SHA':'a'*40, 'GITHUB_RUN_ID':'123', 'GITHUB_RUN_ATTEMPT':'2'}
        with patch.dict(os.environ, env), patch.object(cli,'github_json',return_value={'object':{'sha':'a'*40}}), \
                patch.object(cli,'upload_json',return_value=receipt) as send:
            self.assertEqual(cli.plan_jobs(None,'all','https://crucible.invalid',skip_attempted=True), [])
        send.assert_called_once_with(self.snapshot, 'https://crucible.invalid')

    def test_new_activation_without_terminal_evidence_is_measured_once(self):
        selected = p.jobs(); receipt = self.attempted_receipt()
        receipt['measurements'][0]['publication_id'] = None
        receipt['terminal_attempts'][0].update(evidence_id=None, outcome=None)
        result = p.activated_jobs(selected,self.snapshot,receipt,skip_attempted=True)
        self.assertEqual([job['key'] for job in result], [selected[0]['key']])
        # A later failed refresh leaves an earlier completed report eligible.
        receipt = self.attempted_receipt()
        receipt['terminal_attempts'][0].update(evidence_id='e'*64,outcome='failed')
        self.assertEqual(p.activated_jobs(selected,self.snapshot,receipt,skip_attempted=True), [])

    def test_terminal_inventory_is_complete_bound_and_consistent(self):
        for change in ('absent','missing','duplicate','unknown','activation','invalid_id',
                       'queued','no_outcome','unhashable_outcome','no_id','wrong_complete','contradicts_complete'):
            receipt = self.attempted_receipt()
            item = receipt['terminal_attempts'][0]
            if change=='absent': del receipt['terminal_attempts']
            elif change=='missing': receipt['terminal_attempts'].pop()
            elif change=='duplicate': receipt['terminal_attempts'].append(item)
            elif change=='unknown': item['scheme_id']='unknown'
            elif change=='activation': item['activation_id']='e'*64
            elif change=='invalid_id': item['evidence_id']=True
            elif change=='queued': item['outcome']='queued'
            elif change=='no_outcome': item['outcome']=None
            elif change=='unhashable_outcome': item['outcome']=[]
            elif change=='no_id': item['evidence_id']=None
            elif change=='wrong_complete': item['evidence_id']='e'*64
            else: item.update(evidence_id=None,outcome=None)
            with self.subTest(change=change), self.assertRaises(ValueError):
                p.activated_jobs(p.jobs(),self.snapshot,receipt,skip_attempted=True)
        with patch.object(cli,'upload_json') as send, self.assertRaisesRegex(ValueError,'authenticated'):
            cli.plan_jobs(None,'all',skip_attempted=True)
        send.assert_not_called()

    def test_empty_terminal_inventory_for_empty_catalogue_is_valid(self):
        snapshot = {**self.snapshot, 'bindings': []}
        receipt = {'snapshot_id':'c'*64, 'current':True, 'bindings':[],
                   'measurements':[], 'terminal_attempts':[]}
        self.assertEqual(p.activated_jobs([],snapshot,receipt,skip_attempted=True), [])

    def test_daily_check_skips_completed_work_without_queuing_or_relabelling(self):
        env={'GITHUB_SHA':'a'*40,'GITHUB_RUN_ID':'123','GITHUB_RUN_ATTEMPT':'2'}
        receipt = self.measured_receipt()
        saved = deepcopy(receipt)
        with patch.dict(os.environ,env),patch.object(cli,'github_json',return_value={'object':{'sha':'a'*40}}),\
                patch.object(cli,'upload_json',return_value=receipt) as send:
            result=cli.plan_jobs(None,'all','https://crucible.invalid',skip_complete=True)
        self.assertEqual(result,[])
        send.assert_called_once_with(self.snapshot,'https://crucible.invalid')
        self.assertEqual(receipt,saved)

    def test_daily_check_retries_missing_evidence_and_manual_can_force_refresh(self):
        selected=p.jobs(); receipt=self.measured_receipt()
        receipt['measurements'][0]['publication_id']=None
        result=p.activated_jobs(selected,self.snapshot,receipt,skip_complete=True)
        self.assertEqual([job['key'] for job in result],[selected[0]['key']])
        self.assertEqual(len(p.activated_jobs(selected,self.snapshot,receipt)),len(selected))
        env={'GITHUB_SHA':'a'*40,'GITHUB_RUN_ID':'123','GITHUB_RUN_ATTEMPT':'2'}
        with patch.dict(os.environ,env),patch.object(cli,'github_json',return_value={'object':{'sha':'a'*40}}),\
                patch.object(cli,'upload_json',side_effect=[receipt,{}]) as send:
            result=cli.plan_jobs(None,'all','https://crucible.invalid',skip_complete=True)
        self.assertEqual(len(result),1)
        self.assertEqual(len(send.call_args_list),2)
        self.assertEqual(send.call_args_list[1].args[0]['phase'],'queued')

    def test_incomplete_or_wrong_inventory_cannot_silently_skip_measurements(self):
        for change in ('absent','missing','duplicate','unknown','activation','invalid_id'):
            receipt=self.measured_receipt()
            if change=='absent':del receipt['measurements']
            elif change=='missing':receipt['measurements'].pop()
            elif change=='duplicate':receipt['measurements'].append(receipt['measurements'][0])
            elif change=='unknown':receipt['measurements'][0]['scheme_id']='unknown'
            elif change=='activation':receipt['measurements'][0]['activation_id']='e'*64
            else:receipt['measurements'][0]['publication_id']=True
            with self.subTest(change=change),self.assertRaises(ValueError):
                p.activated_jobs(p.jobs(),self.snapshot,receipt,skip_complete=True)
        with patch.object(cli,'upload_json') as send,self.assertRaisesRegex(ValueError,'authenticated'):
            cli.plan_jobs(None,'all',skip_complete=True)
        send.assert_not_called()

    def test_no_remaining_bindings_still_publishes_removal_snapshot(self):
        empty={'format':'crucible-resource-desired-v1','source':self.source,'bindings':[]}
        env={'GITHUB_SHA':'a'*40,'GITHUB_RUN_ID':'123','GITHUB_RUN_ATTEMPT':'2'}
        with patch.dict(os.environ,env),patch.object(p,'changed_jobs',return_value=[]),\
                patch.object(p,'desired',return_value=empty),\
                patch.object(cli,'github_json',return_value={'object':{'sha':'a'*40}}),\
                patch.object(cli,'upload_json',return_value={'snapshot_id':'c'*64,'current':True,'bindings':[]}) as send:
            self.assertEqual(cli.plan_jobs(None,None,'https://crucible.invalid'),[])
        send.assert_called_once_with(empty,'https://crucible.invalid')

    def test_explicit_all_planner_queues_each_binding_once_after_full_snapshot(self):
        env={'GITHUB_SHA':'a'*40,'GITHUB_RUN_ID':'123','GITHUB_RUN_ATTEMPT':'2'}
        with patch.dict(os.environ,env),patch.object(cli,'github_json',return_value={'object':{'sha':'a'*40}}),\
                patch.object(cli,'upload_json',side_effect=[self.receipt()]+[{'accepted':True}]*17) as send:
            result=cli.plan_jobs(None,'all','https://crucible.invalid')
        self.assertEqual(len(result),17)
        self.assertEqual(len(send.call_args_list),18)
        self.assertEqual(send.call_args_list[0].args[0]['format'],'crucible-resource-desired-v1')
        queued=[call.args[0] for call in send.call_args_list[1:]]
        self.assertEqual({row['scheme_id']+'@'+row['version'] for row in queued},{job['key'] for job in result})
        self.assertTrue(all(row['phase']=='queued' for row in queued))
        with patch.object(cli,'upload_json') as send,self.assertRaisesRegex(ValueError,'No approved'):
            cli.plan_jobs(None,'ALL','https://crucible.invalid')
        send.assert_not_called()

    def test_explicit_all_cli_emits_complete_github_matrix_without_network(self):
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)/'github-output'
            with patch.dict(os.environ,{'GITHUB_OUTPUT':str(output)}),\
                    patch.object(sys,'argv',['publish_resources.py','plan','--only','all']),\
                    patch.object(cli,'upload_json',side_effect=AssertionError('collection-only plan must not publish')),\
                    redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(),0)
            values=dict(line.split('=',1) for line in output.read_text().splitlines())
        jobs=json.loads(values['matrix'])['include']
        self.assertEqual(values['count'],'17')
        self.assertEqual(len(jobs),17)
        self.assertEqual({job['key'] for job in jobs},{row['website_scheme']+'@'+row['website_version'] for row in p.registry()})

    def test_job_evidence_is_exact_attempt_binding_and_source_not_matrix_aggregate(self):
        observed={**self.job,'id':99,'run_id':123,'head_sha':'a'*40}
        with patch.object(cli,'github_json',return_value={'jobs':[observed]}) as get:
            self.assertEqual(cli.measurement_job(self.key,self.source),self.job)
            self.assertIn('/attempts/2/jobs?',get.call_args.args[0])
        for altered in ({**observed,'head_sha':'d'*40},{**observed,'name':'Measure another@1'},
                        {**observed,'status':'in_progress'}, {**observed,'run_id':122}):
            with patch.object(cli,'github_json',return_value={'jobs':[altered]}),self.assertRaises(ValueError):
                cli.measurement_job(self.key,self.source)

    def test_timeout_partial_evidence_retained_without_values_or_binaries(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);bundle=root/'partial';bundle.mkdir()
            (bundle/'workflow.json').write_text('{"status":"running","outcomes":[]}')
            (bundle/'build').mkdir();(bundle/'build/worker').write_bytes(b'compiled')
            out=root/'failure.zip'
            result=p.package_failure(bundle,out,key=self.key,source=self.source,expected=self.expected,
                job=self.job,outcome='timed_out',reason='measurement_timeout')
            self.assertEqual(result['partial_status'],'retained')
            with zipfile.ZipFile(out) as archive:
                self.assertEqual(set(archive.namelist()),{'publication.json','failure.json','partial/workflow.json'})
                publication=json.loads(archive.read('publication.json'));failure=json.loads(archive.read('failure.json'))
                self.assertEqual(publication['outcome'],'timed_out')
                self.assertNotIn('resources_sha256',publication)
                self.assertEqual(failure['files'][0]['sha256'],p.workflow.sha(bundle/'workflow.json'))
            with self.assertRaises(ValueError):
                p.package_failure(bundle,out,key=self.key,source=self.source,expected=self.expected,
                    job=self.job,outcome='timed_out',reason='measurement_timeout')

    def test_missing_capacity_and_escaping_partial_are_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);missing=root/'missing'
            args=dict(key=self.key,source=self.source,expected=self.expected,job=self.job,
                      outcome='timed_out',reason='measurement_timeout')
            result=p.package_failure(missing,root/'empty.zip',**args)
            self.assertEqual(result['partial_status'],'unavailable')
            bundle=root/'partial';bundle.mkdir();(bundle/'record.json').write_text('x'*10000)
            with patch.object(p,'MAX_EXPANDED',4096):
                result=p.package_failure(bundle,root/'bounded.zip',**args)
            self.assertEqual(result['partial_status'],'omitted_capacity')
            (bundle/'escape.json').symlink_to(root/'empty.zip')
            with self.assertRaises(ValueError):p.package_failure(bundle,root/'escape.zip',**args)

    def test_changed_inputs_or_wrong_execution_fail_before_packaging(self):
        for field in ('fingerprint','producer_sha256'):
            expected={**self.expected,field:'e'*64}
            with self.assertRaises(ValueError):p.checked_expected(self.binding['binding'],expected)
        with self.assertRaises(ValueError):p.checked_job({**self.job,'run_attempt':'1'},self.key,self.source)
        # A deliberate rollback has identical semantic inputs but a NEW
        # server activation; the producer passes the new identity unchanged.
        rollback={**self.expected,'activation_id':'f'*64}
        self.assertEqual(p.checked_expected(self.binding['binding'],rollback),rollback)

    def test_complete_envelope_pins_activation_and_projection_identity(self):
        # Synthetic structural packaging fixture; audit=False is explicit. The
        # separate workflow tests exercise real collectors and clean auditing.
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);bundle=root/'bundle';bundle.mkdir()
            binding=self.binding['binding']
            definition=p.c.construction(binding['scheme'],binding['release'])
            implementation=p.implementations.select(definition,binding['implementation']['id'])
            plan={'scheme':binding['scheme'],'release':binding['release'],
                'definition_sha256':binding['definition_sha256'],'implementation':implementation,
                'configurations':[{'id':row['configuration']} for row in binding['profiles']]}
            outcomes={'status':'complete','outcomes':[{field:{'status':'measured'}
                for field in ('native','rss','stack','massif')} for _ in binding['profiles']]}
            record={'status':'measured','profile':{'sampling':{'workers':5,'trials':20}},
                'computation':{op:{'complete':True,'recorded':100,'planned':100,
                                    'duration_ns':{'n':100,'median':1000},'worker_medians_ns':[1000]*5}
                               for op in ('keygen','encapsulate','decapsulate')}}
            docs={'plan.json':plan,'workflow.json':outcomes,'resources.json':{
                'configurations':[{'scheme':binding['scheme'], 'release':binding['release'],
                                    'configuration':row['id'],'native_evidence':[record]}
                                  for row in plan['configurations']]}}
            for name,value in docs.items():(bundle/name).write_bytes(p.c.canonical(value))
            # Preserve explicit synthetic support bytes as a packaging fixture;
            # this bundle makes no KAT execution claim.
            support='support/library-kats.json'
            raw=(p.c.ROOT/'tests/fixtures/support-receipt.json').read_bytes()
            (bundle/'support').mkdir();(bundle/support).write_bytes(raw)
            (bundle/'manifest.json').write_bytes(p.c.canonical({'files':[
                {'path':name,'sha256':p.workflow.sha(bundle/name),'bytes':(bundle/name).stat().st_size} for name in [*docs,support]]}))
            output=root/'complete.zip'
            p.package(bundle,output,key=self.key,commit=self.source['commit'],run_id='123',run_attempt='2',
                      audit=False,expected=self.expected)
            with zipfile.ZipFile(output) as archive:
                value=json.loads(archive.read('publication.json'))
                self.assertEqual(value['expected'],self.expected);self.assertEqual(value['outcome'],'complete')
                self.assertEqual(value['source'],self.source)
                self.assertEqual(value['resources_sha256'],p.workflow.sha(bundle/'resources.json'))
                self.assertEqual(archive.read('bundle/'+support),raw)
                retained=json.loads(archive.read('bundle/manifest.json'))
                self.assertIn({'path':support,'sha256':p.workflow.sha(bundle/support),'bytes':len(raw)},retained['files'])

    def test_failure_cannot_relabel_a_successful_job_as_timeout(self):
        with tempfile.TemporaryDirectory() as directory,self.assertRaises(ValueError):
            p.package_failure(Path(directory)/'none',Path(directory)/'out.zip',key=self.key,source=self.source,
                expected=self.expected,job={**self.job,'conclusion':'success'},outcome='timed_out',reason='measurement_timeout')

    def test_timing_hold_retains_evidence_and_never_publishes_a_graph(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            bundle=root/'measurements'
            bundle.mkdir()
            (bundle/'resources.json').write_text('{"timing_review":{"flagged":[{"position":43}]}}')
            job={**self.job,'conclusion':'success'}
            with (patch.object(cli,'workflow_source',return_value=self.source),
                  patch.object(cli,'measurement_job',return_value=job),
                  patch.object(p,'package',side_effect=p.TimingReviewRequired('Timing review required')),
                  patch.object(cli,'upload_json') as event,
                  patch.object(cli,'upload',return_value={}) as upload):
                result=cli.finalize(bundle,root/'report.zip',self.key,self.expected,origin='https://crucible.invalid')
                self.assertEqual(result['outcome'],'failed')
                self.assertEqual(event.call_args.args[0]['reason'],'timing_unstable')
                upload.assert_called_once()
                with zipfile.ZipFile(root/'report.zip') as archive:
                    self.assertNotIn('bundle/resources.json',archive.namelist())
                    self.assertEqual(archive.read('partial/resources.json'),(bundle/'resources.json').read_bytes())
                    self.assertEqual(json.loads(archive.read('failure.json'))['reason'],'timing_unstable')
                with self.assertRaises(p.TimingReviewRequired):
                    cli.finalize(bundle,root/'collect.zip',self.key,None)
                self.assertFalse((root/'collect.zip').exists())
                upload.assert_called_once()

    def test_archiving_and_status_delivery_are_independent(self):
        for broken in ('archive','event','both'):
            with self.subTest(broken=broken),tempfile.TemporaryDirectory() as folder:
                target=Path(folder)/'report.zip'
                calls=[]
                def deliver(channel):
                    def send(*args):
                        calls.append(channel)
                        if broken in (channel, 'both'):
                            raise RuntimeError(channel+' failed')
                        return {}
                    return send
                with (patch.object(cli,'workflow_source',return_value=self.source),
                      patch.object(cli,'measurement_job',return_value=self.job),
                      patch.object(cli,'upload',side_effect=deliver('archive')),
                      patch.object(cli,'upload_json',side_effect=deliver('event')),
                      self.assertRaises(RuntimeError)):
                    cli.finalize(Path(folder)/'missing',target,self.key,self.expected,origin='https://crucible.invalid')
                self.assertEqual(calls,['archive','event'])
                self.assertTrue(zipfile.is_zipfile(target))

    def test_failure_finalizer_uses_observed_timeout_and_retains_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)/'timeout.zip'
            with patch.object(cli,'workflow_source',return_value=self.source),\
                    patch.object(cli,'measurement_job',return_value=self.job),\
                    patch.object(cli,'upload_json',return_value={'accepted':True}) as event,\
                    patch.object(cli,'upload',return_value={'current':False}) as upload:
                result=cli.finalize(Path(directory)/'missing',output,self.key,self.expected,origin='https://crucible.invalid')
            self.assertEqual(result['outcome'],'timed_out')
            self.assertEqual(event.call_args.args[0]['phase'],'timed_out')
            self.assertTrue(output.is_file());upload.assert_called_once_with(output,'https://crucible.invalid')

    def test_incomplete_and_audit_failure_are_distinct_durable_reports(self):
        for conclusion,outcome,reason in [('failure','incomplete','measurement_incomplete'),
                                          ('success','failed','archive_audit_failed')]:
            with self.subTest(conclusion=conclusion),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);bundle=root/'bundle';bundle.mkdir()
                (bundle/'workflow.json').write_text('{"status":"incomplete","outcomes":[]}')
                job={**self.job,'conclusion':conclusion}
                with patch.object(cli,'workflow_source',return_value=self.source),\
                        patch.object(cli,'measurement_job',return_value=job):
                    result=cli.finalize(bundle,root/'report.zip',self.key,self.expected)
                self.assertEqual(result['outcome'],outcome)
                with zipfile.ZipFile(root/'report.zip') as archive:
                    failure=json.loads(archive.read('failure.json'))
                    self.assertEqual(failure['reason'],reason)
                    self.assertEqual(failure['measurement_job']['conclusion'],conclusion)
                    self.assertIn('partial/workflow.json',archive.namelist())

    def test_collection_only_archive_cannot_be_uploaded(self):
        with tempfile.TemporaryDirectory() as directory:
            archive=Path(directory)/'v1.zip'
            with zipfile.ZipFile(archive,'w') as out:out.writestr('publication.json',json.dumps({'format':p.FORMAT}))
            with patch.object(cli,'transfer') as send,self.assertRaises(ValueError):cli.upload(archive,'https://crucible.invalid')
            send.assert_not_called()

    def test_retaining_failure_evidence_does_not_mark_the_publisher_job_successful(self):
        with patch.object(sys,'argv',['publish_resources.py','finalize','missing','--key',self.key,'--output','unused']),\
                patch.object(cli,'finalize',return_value={'outcome':'failed','artifact':'retained.zip'}),\
                patch('builtins.print'):
            self.assertEqual(cli.main(),2)

    def test_workflow_keeps_measurement_without_oidc_and_fixed_sampling(self):
        text=(p.c.ROOT/'.github/workflows/publish-resources.yml').read_text()
        measure=text.split('  measure:',1)[1].split('  audit:',1)[0]
        self.assertNotIn('id-token:',measure)
        self.assertIn('name: Measure ${{ matrix.key }}',measure)
        self.assertIn('timeout-minutes: 120',measure)
        self.assertIn('resource-${{ matrix.scheme }}-${{ matrix.release }}-${{ github.run_attempt }}',measure)
        self.assertEqual(p.workflow.SAMPLING,{'workers':5,'warmups':3,'trials':20,'memory_trials':5})

    def test_failed_shared_preparation_becomes_failure_not_a_completed_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);job={**self.job,'conclusion':'failure'}
            with patch.object(cli,'workflow_source',return_value=self.source),\
                    patch.object(cli,'measurement_job',return_value=job),\
                    patch.object(cli,'upload_json',return_value={'accepted':True}) as event,\
                    patch.object(cli,'upload',return_value={'current':False}):
                result=cli.finalize(root/'no-measurement',root/'report.zip',self.key,self.expected,origin='https://crucible.invalid')
            self.assertEqual(result['outcome'],'failed')
            self.assertEqual(event.call_args.args[0]['phase'],'failed')
            with zipfile.ZipFile(root/'report.zip') as archive:
                self.assertNotIn('bundle/resources.json',archive.namelist())
                failure=json.loads(archive.read('failure.json'))
                self.assertEqual(failure['reason'],'measurement_failed')
        text=(p.c.ROOT/'.github/workflows/publish-resources.yml').read_text()
        preparation=text.split('  dependencies:',1)[1].split('  measure:',1)[0]
        self.assertNotIn('id-token:',preparation)
        measure=text.split('  measure:',1)[1].split('  audit:',1)[0]
        self.assertIn("if: always() && needs.plan.result == 'success'",measure)
        self.assertIn("'measurements_started': False",measure)

    def test_single_binding_skips_shared_preparation_but_keeps_measurement(self):
        rows=cli.plan_jobs(None,self.key)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['shared_dependency'],'')
        rows=cli.plan_jobs(None,'all')
        self.assertEqual(sum(row['shared_dependency']=='openssl' for row in rows),9)
        self.assertEqual(sum(row['shared_dependency']=='liboqs' for row in rows),8)
        for filename,jobname in [('publish-resources.yml','measure'),('evaluate.yml','evaluate')]:
            text=(p.c.ROOT/'.github/workflows'/filename).read_text()
            preparation=text.split('  dependencies:',1)[1].split('  '+jobname+':',1)[0]
            self.assertIn("if: needs.plan.outputs.shared_count != '0'",preparation)
            consumer=text.split('  '+jobname+':',1)[1]
            self.assertIn("if: always() && needs.plan.result == 'success'",consumer)
            self.assertIn("if: matrix.shared_dependency != ''",consumer)
            self.assertIn("matrix.shared_dependency && '.local/shared-dependency-download' || ''",consumer)

    def test_hosted_diagnostics_cannot_publish_or_supersede_reference_work(self):
        text = (p.c.ROOT / '.github/workflows/publish-resources.yml').read_text()
        triggers = text.split('on:', 1)[1].split('\npermissions:', 1)[0]
        self.assertIn('\n  workflow_dispatch:', triggers)
        for name in ('schedule:', 'push:', 'pull_request:', 'pull_request_target:', 'workflow_run:'):
            self.assertNotIn('\n  ' + name, triggers)
        guard = text.split('  plan:', 1)[1].split('\n    runs-on:', 1)[0]
        for clause in ("github.ref == 'refs/heads/main'", "github.event_name == 'workflow_dispatch'",
                       "github.repository == '" + p.REPOSITORY + "'", "github.repository_id == '" + p.REPOSITORY_ID + "'"):
            self.assertIn(clause, guard)
        for flag in ('id-token:', '--origin', 'CRUCIBLE_RESOURCE_ORIGIN', 'inputs.publish', 'inputs.force', 'secrets.'):
            self.assertNotIn(flag, text)
        for flag in ('cancel-in-progress: false', 'default: dhkem-x25519@1', 'timeout-minutes: 10', 'diagnostic.zip'):
            self.assertIn(flag, text)

    def test_origin_rejected_before_network_or_measurement(self):
        from contextlib import redirect_stderr
        for command in (['plan', '--only', 'all'], ['upload', 'old.zip'],
                        ['finalize', 'bundle', '--output', 'result.zip', '--key', self.key]):
            with self.subTest(command=command), patch.object(sys, 'argv', [
                    'publish_resources.py', *command, '--origin', 'https://crucible.invalid'
            ]), patch.object(cli, 'github_json') as github, patch.object(cli, 'transfer') as transfer, \
                    redirect_stderr(io.StringIO()) as errors, self.assertRaises(SystemExit):
                cli.main()
            self.assertIn('diagnostic only', errors.getvalue())
            github.assert_not_called()
            transfer.assert_not_called()


if __name__=='__main__':unittest.main()
