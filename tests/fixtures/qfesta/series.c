/* Reproducible test-only tapes. No production inputs or secret output. */
#include <assert.h>
#include <stdio.h>
#define QFESTA_INSTRUMENT
#include "../../../implementations/qfesta_adapter.c"

int main(void) {
    unsigned graph=0, separate=0, glue=0, interior=0, count=0;
    for (size_t i=0; i<sizeof(qprofiles)/sizeof(qprofiles[0]); ++i) {
        for (int j=0; j<12; ++j) {
            Job current;
            if (!begin_job(&current,qprofiles+i)) return 1;
            uint8_t seed[64]={0x31},m[Q_MAX_S]={0};
            putwbe(seed+56,8,smallw(j));
            for (size_t k=0; k<msglen(); ++k) m[k]=(uint8_t)(13*i+3*k+j+1);
            putwbe(m,(int)msglen(),low(getwbe(m,(int)msglen()),QD->e-2));
            uint8_t pk[MAX_PK],sk[MAX_SK],ct[MAX_CT],key[KEY_BYTES],out[KEY_BYTES];
            if (!key_body(seed,pk,sk) || !seal(pk,m,ct,key) ||
                !unseal(sk,part(ct,ctlen()),out) || memcmp(key,out,KEY_BYTES) ||
                job->invalid || job->error) return 2;
            graph+=job->graph;
            separate+=job->separate;
            glue+=job->glue;
            interior+=job->interior;
            if (end_job(CE_OK)!=CE_OK) return 3;
            ++count;
        }
    }
    printf("{\"exchanges\":%u,\"graph\":%u,\"separate\":%u,\"glue\":%u,\"interior\":%u}\n",
           count,graph,separate,glue,interior);
    return count==384 && graph && separate && glue ? 0 : 4;
}
