"""Exact candidate/dispatch contracts. Native algorithms have their own CI gate."""
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from crucible_schemes import catalogue as c, implementations, materialize, publication, shared_dependencies
from scripts import build_mceliece_rate as build, evaluate_on_ci as cli


class McElieceRateTests(unittest.TestCase):
    def test_every_tuple_follows_rate_rule_and_exact_encodings(self):
        definition=c.construction('classic-mceliece',build.RELEASE)
        self.assertEqual(c.construction('classic-mceliece')['release'],'length-research-v1')
        self.assertEqual(len(definition['configurations']),63)
        for t,row in enumerate(definition['configurations'],2):
            p=row['parameters'];m,n=p['m'],p['n'];r=m*t
            expected=next((bits,8*((3488*bits*t+6143)//6144)) for bits in range(2,13)
                          if 8*((3488*bits*t+6143)//6144)<=(1<<bits))
            self.assertEqual((m,n),expected)
            self.assertEqual(p['t'],t)
            self.assertEqual(len(p['extension_coefficients_low_first']),t+1)
            self.assertEqual(p['extension_coefficients_low_first'][-1],1)
            self.assertEqual(row['sizes'],dict(public_key=r*((n-r+7)//8),
                private_key=40+t*((m+7)//8)+((1<<m)//16)*(2*m-1)+n//8,ciphertext=(r+7)//8,shared_secret=32))
            self.assertEqual(c.select(definition,parameters=p),row)
        self.assertEqual(definition['configurations'][0]['sizes'],dict(public_key=72,private_key=93,ciphertext=2,shared_secret=32))
        self.assertEqual(definition['configurations'][-1]['sizes'],dict(public_key=261120,private_key=6492,ciphertext=96,shared_secret=32))

    def test_candidate_keeps_existing_defaults_and_publication_bindings(self):
        self.assertNotIn(build.RELEASE,json.dumps(publication.registry()))
        definition=c.construction('classic-mceliece',build.RELEASE)
        snapshot=implementations.select(definition,'reference-v1')
        for row in definition['configurations']:
            native=materialize.native_parameters(definition,row,snapshot['backend'])
            self.assertNotIn('extension_coefficients_low_first',native)
            self.assertEqual(native['m'],row['parameters']['m'])
        self.assertEqual(shared_dependencies.required('classic-mceliece','native'),'openssl')
        self.assertEqual(shared_dependencies.required('classic-mceliece','code-research'),'liboqs')

    def test_changed_source_bytes_rejected_before_specialization(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/build.SOURCE_SUBDIR;source.mkdir(parents=True)
            (source/'LICENSE').write_text('changed')
            with self.assertRaisesRegex(ValueError,'Pinned McEliece source changed'):build.sources(root)

    def test_all_configs_dispatch_exact_artifacts_without_liboqs_build(self):
        definition=c.construction('classic-mceliece',build.RELEASE)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);commands=[]
            with patch.object(cli,'ROOT',root), \
                    patch.object(cli.urllib.request,'urlopen',side_effect=lambda *a,**kw:io.BytesIO(b'download stub')), \
                    patch.object(cli.subprocess,'run',side_effect=lambda args,**kw:commands.append(args)), \
                    patch.object(cli.workflow,'evaluate',return_value={'status':'complete'}) as evaluate, \
                    patch.object(sys,'argv',['evaluate','--scheme','classic-mceliece','--release',build.RELEASE,'--configurations','']), \
                    patch('builtins.print'):
                cli.main()
            self.assertEqual([Path(args[1]).name for args in commands],
                ['build_openssl.py','prepare_mceliece_source.py']+['build_mceliece_rate.py']*63)
            options=evaluate.call_args.kwargs;cache=root/'.local/dispatch-dependencies'
            self.assertEqual(json.loads(options['dependency_map'].read_text()),
                {r['id']:str(cache/r['id']/'artifact.json') for r in definition['configurations']})
            for args,row in zip(commands[2:],definition['configurations']):
                self.assertEqual(args[args.index('--configuration')+1],row['id'])
                self.assertEqual(args[args.index('--dependency')+1],str(cache/'openssl/artifact.json'))
            self.assertEqual(options['supporting_evidence']['mceliece-source.json'],cache/'mceliece-source/source-receipt.json')
            self.assertNotIn('library-kats.json',options['supporting_evidence'])

if __name__=='__main__':unittest.main()
