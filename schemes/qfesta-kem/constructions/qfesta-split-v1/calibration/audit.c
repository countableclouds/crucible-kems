/* Fixed-count synthetic census under the audit domains 128 and 129.
 * The public experiment seed is supplied as 64 raw bytes on stdin.
 */
#include <stdio.h>
#include "qfesta_norm.h"
int main(void) {
    uint8_t seed[64];
    if (fread(seed,1,sizeof(seed),stdin)!=sizeof(seed)) return 1;
    puts("scale,degree,trials,accepted,shake_blocks");
    for (size_t i=0; i<sizeof(qprofiles)/sizeof(qprofiles[0]); ++i) {
        Job state={.profile=&qprofiles[i],.bn=BN_CTX_new()};
        if (!state.bn) return 2;
        job=&state;
        for (int j=0; j<2; ++j) {
            Coins stream=source(128+j,part(seed,sizeof(seed)));
            W value[4];
            int n=131072;
            int successes=sample_norm(&stream,j ? QD->D : QD->d,value,n,true);
            if (job->error || job->invalid) return 3;
            printf("%d,%s,%d,%d,%llu\n",QD->scale,j ? "D":"d",n,successes,
                   (unsigned long long)stream.next);
            fflush(stdout);
        }
        BN_CTX_free(job->bn);
        job=NULL;
    }
    return 0;
}
