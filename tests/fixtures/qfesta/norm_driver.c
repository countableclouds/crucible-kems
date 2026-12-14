/* Feed public, synthetic integer witnesses to the exact native sampler.
 * Each record holds the bytes of two already-in-range draws, followed by
 * the orientation choices. Toggle only the swap bit of the first choice.
 * No production randomness or user inputs are used.
 */
#include <stdio.h>
#include "qfesta_norm.h"

enum { RECORD = 160 };
_Static_assert(RECORD <= BLOCK_BYTES, "one block per test case");
_Static_assert(Q_MAX_S == 49, "test record size");

int main(void) {
    int scale = getchar(), which = getchar();
    if (which != 'd' && which != 'D') return 1;
    Job run = {0};
    for (size_t i=0; i < sizeof(qprofiles)/sizeof(*qprofiles); ++i)
        if (qprofiles[i].scale == scale) run.profile = qprofiles+i;
    if (!run.profile || !(run.bn = BN_CTX_new())) return 2;
    job = &run;
    W degree = which == 'd' ? QD->d : QD->D;
    int offset;
    while ((offset = getchar()) != EOF) {
        Coins coins = {0};
        if (offset+101 > RECORD || fread(coins.buf,1,RECORD,stdin) != RECORD) return 3;
        for (int j=0; j<2; ++j) {
            W result[4] = {0};
            coins.used = 0;
            coins.buf[offset] ^= (uint8_t)j;
            int ok = sample_norm(&coins,degree,result,1,false);
            if (job->error || job->invalid || coins.next || coins.used > RECORD ||
                coins.used < (size_t)offset || (ok != 0 && ok != 1)) return 4;
            if (putchar(ok)==EOF) return 5;
            if (ok) {
                uint8_t bytes[Q_MAX_S];
                for (int k=0; k<4; ++k) {
                    putwbe(bytes,sizeof(bytes),result[k]);
                    if (fwrite(bytes,1,sizeof(bytes),stdout) != sizeof(bytes)) return 6;
                }
            }
        }
    }
    BN_CTX_free(run.bn);
    return ferror(stdin) || fflush(stdout) == EOF;
}
