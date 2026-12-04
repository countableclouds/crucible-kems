"""Do not retry disagreement, leak private keys, or emit a success on RNG failure."""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from crucible_schemes import catalogue as c

class NativeInstanceTests(unittest.TestCase):
    def test_one_draw_packet_and_failure_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)
            (p/'native_instance_config.h').write_text('#define INSTANCE_CONFIGURATION "fixture"\n#define INSTANCE_PK_BYTES 2\n#define INSTANCE_SK_BYTES 3\n#define INSTANCE_CT_BYTES 4\n')
            (p/'adapter.c').write_text('''#include "ce_kem.h"
#include <stdlib.h>
static unsigned calls;
int ce_open(const ce_config*c,void**s){(void)c;*s=0;return 0;}
void ce_close(void*s){(void)s;}
int ce_keygen(void*s,ce_buffer*p,ce_buffer*k){(void)s;++calls;if(getenv("FAIL_KEY"))return 4;memset(p->data,17,2);memset(k->data,99,3);p->length=2;k->length=3;return 0;}
int ce_encapsulate(void*s,ce_input p,ce_buffer*c,ce_buffer*k){(void)s;(void)p;++calls;memset(c->data,34,4);memset(k->data,51,32);c->length=4;k->length=32;return 0;}
int ce_decapsulate(void*s,ce_input k,ce_input c,ce_buffer*out){(void)s;(void)k;(void)c;++calls;if(calls!=3)return 4;memset(out->data,getenv("DISAGREE")?52:51,32);out->length=32;return 0;}
int ce_self_test(const ce_config*c){(void)c;return 3;}
''')
            binary=p/'worker'
            subprocess.run([shutil.which('cc'),'-std=c11','-O2','-Wall','-Wextra','-Werror','-I',str(p),'-I',str(c.ROOT/'evaluation/kemkit'),str(c.ROOT/'implementations/native_instance.c'),str(p/'adapter.c'),'-o',str(binary)],check=True,capture_output=True,timeout=30)
            for disagree in (False,True):
                env={k:v for k,v in os.environ.items() if k not in ('DISAGREE','FAIL_KEY')}
                if disagree:env['DISAGREE']='1'
                r=subprocess.run([str(binary),'generate'],env=env,capture_output=True,timeout=25)
                self.assertEqual((r.returncode,r.stderr),(0,b''))
                self.assertEqual(r.stdout,b'CPQ1'+struct.pack('>III',2,4,32)+bytes([not disagree])+b'\x11'*2+b'\x22'*4+b'\x33'*32)
            r=subprocess.run([str(binary),'generate'],env={**os.environ,'FAIL_KEY':'1'},capture_output=True,timeout=25)
            self.assertEqual((r.returncode,r.stdout),(70,b''))
            r=subprocess.run([str(binary),'unexpected'],capture_output=True,timeout=25)
            self.assertEqual((r.returncode,r.stdout),(64,b''))

if __name__=='__main__':unittest.main()
