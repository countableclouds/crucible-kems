/* One unconditioned honest draw from an exact materialized construction.
 * Internal CPQ1 transport: public key, ciphertext, shared key, agreement flag.
 * Never export a private key or retry because decapsulation disagreed. */
#include "ce_kem.h"
#include "native_instance_config.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <unistd.h>

static void clear(void *p,size_t n) {volatile unsigned char *q=p;while(n--)*q++=0;}
static int limit(int kind,rlim_t value) {
    struct rlimit r;
    if(getrlimit(kind,&r))return -1;
    if(r.rlim_max!=RLIM_INFINITY && value>r.rlim_max)value=r.rlim_max;
    r.rlim_cur=value;return setrlimit(kind,&r);
}
static int u32(uint32_t x) {
    unsigned char b[4]={(unsigned char)(x>>24),(unsigned char)(x>>16),(unsigned char)(x>>8),(unsigned char)x};
    return fwrite(b,1,4,stdout)==4;
}
int main(int argc,char **argv) {
    if(argc!=2 || strcmp(argv[1],"generate"))return 64;
    if(limit(RLIMIT_CORE,0)||limit(RLIMIT_CPU,18)||limit(RLIMIT_FSIZE,2000000)||limit(RLIMIT_STACK,64UL*1024*1024))return 70;
#ifndef __APPLE__
    if(limit(RLIMIT_AS,1024UL*1024*1024))return 70;
#endif
    alarm(20);
    unsigned char *p=calloc(INSTANCE_PK_BYTES,1),*s=calloc(INSTANCE_SK_BYTES,1),*c=calloc(INSTANCE_CT_BYTES,1);
    unsigned char key[32]={0},recovered[32]={0};
    if(!p||!s||!c){free(p);free(s);free(c);return 70;}
    ce_buffer pk={p,INSTANCE_PK_BYTES,0},sk={s,INSTANCE_SK_BYTES,0},ct={c,INSTANCE_CT_BYTES,0},ss={key,32,0},check={recovered,32,0};
    ce_config config={INSTANCE_CONFIGURATION,NULL,0,{INSTANCE_PK_BYTES,INSTANCE_SK_BYTES,INSTANCE_CT_BYTES,32}};
    void *state=NULL;int status=70;
    if(ce_open(&config,&state)!=CE_OK)goto done;
    if(ce_keygen(state,&pk,&sk)!=CE_OK || pk.length!=INSTANCE_PK_BYTES || sk.length!=INSTANCE_SK_BYTES)goto closed;
    if(ce_encapsulate(state,(ce_input){p,pk.length},&ct,&ss)!=CE_OK || ct.length!=INSTANCE_CT_BYTES || ss.length!=32)goto closed;
    int decoded=ce_decapsulate(state,(ce_input){s,sk.length},(ce_input){c,ct.length},&check);
    unsigned difference=0;for(unsigned i=0;i<32;++i)difference|=key[i]^recovered[i];
    unsigned char agreement=(unsigned char)(decoded==CE_OK && check.length==32 && difference==0);
    int written=fwrite("CPQ1",1,4,stdout)==4 && u32(INSTANCE_PK_BYTES) && u32(INSTANCE_CT_BYTES) && u32(32) &&
        fwrite(&agreement,1,1,stdout)==1 && fwrite(p,1,pk.length,stdout)==pk.length &&
        fwrite(c,1,ct.length,stdout)==ct.length && fwrite(key,1,32,stdout)==32 && fflush(stdout)==0;
    status=written?0:74;
closed:
    ce_close(state);
done:
    clear(s,INSTANCE_SK_BYTES);clear(key,32);clear(recovered,32);free(p);free(s);free(c);
    return status;
}
