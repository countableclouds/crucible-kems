/* Functional use of the separately linked production entropy provider. */
#include "ce_kem.h"
#include "construction.h"
#include "research_kem.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(void) {
    unsigned char *p=malloc(MC_PK_BYTES),*s=malloc(MC_SK_BYTES),c[MC_CT_BYTES],k[32],recovered[32];
    if (!p || !s) return 70;
    ce_buffer pk={p,MC_PK_BYTES,0},sk={s,MC_SK_BYTES,0},ct={c,MC_CT_BYTES,0},ss={k,32,0};
    ce_config config={EXPECTED_CONFIGURATION,NULL,0,{MC_PK_BYTES,MC_SK_BYTES,MC_CT_BYTES,32}};
    void *state=NULL;
    if (ce_open(&config,&state)!=CE_OK) return 71;
    for(int i=0;i<3;++i) {
        if(ce_keygen(state,&pk,&sk)!=CE_OK || ce_encapsulate(state,(ce_input){p,pk.length},&ct,&ss)!=CE_OK) return 72;
        memcpy(recovered,k,32);
        if(ce_decapsulate(state,(ce_input){s,sk.length},(ce_input){c,ct.length},&ss)!=CE_OK ||
            ss.length!=32 || memcmp(recovered,k,32)) return 73;
    }
    ce_close(state);free(p);free(s);
    puts("{\"fresh_keys\":3,\"exchanges\":3,\"status\":\"passed\"}");
    return 0;
}
