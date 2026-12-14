/* Deterministic synthetic transcripts only. These entry points never
 * enter the native adapter ABI or change its entropy source. */
#include <stdio.h>
#include <string.h>
#include "../../../implementations/qfesta_adapter.c"

static int input_bytes(uint8_t *s,size_t n) {
    for (size_t j=0; j<n; ++j) {
        unsigned v;
        if (scanf("%2x",&v)!=1) return 0;
        s[j]=(uint8_t)v;
    }
    return 1;
}
static void output_bytes(uint8_t *s,size_t n) {
    for (size_t j=0; j<n; ++j) printf("%02x",s[j]);
    putchar(' ');
}
int main(void) {
    int scale;
    while (scanf("%d",&scale)==1) {
        const Profile *p=NULL;
        for (size_t i=0; i<sizeof(qprofiles)/sizeof(*qprofiles); ++i)
            if (qprofiles[i].scale==scale) p=&qprofiles[i];
        if (!begin_job(p)) return 1;
        /* A second entry on this thread cannot replace a running operation. */
        Job *active=job;
        if (begin_job(p) || job!=active || QD!=p) return 6;
        uint8_t seed[SEED_BYTES],m[Q_MAX_S],pk[MAX_PK],sk[MAX_SK],ct[MAX_CT];
        uint8_t key[KEY_BYTES],derived[KEY_BYTES],fallback[KEY_BYTES];
        if (!input_bytes(seed,sizeof(seed)) || !input_bytes(m,msglen())) return 2;
        if (!key_body(seed,pk,sk) || !seal(pk,m,ct,key) ||
            !unseal(sk,part(ct,ctlen()),derived) || memcmp(key,derived,KEY_BYTES)) return 3;
        if (!unseal(sk,part(ct,ctlen()-1),fallback) || !memcmp(key,fallback,KEY_BYTES)) return 4;
        printf("%d ",scale);
        output_bytes(pk,pklen());
        output_bytes(sk,sklen());
        output_bytes(ct,ctlen());
        output_bytes(key,KEY_BYTES);
        output_bytes(fallback,KEY_BYTES);
        puts("");
        fflush(stdout);
        if (end_job(CE_OK)!=CE_OK || job!=NULL) return 5;
    }
    return 0;
}
