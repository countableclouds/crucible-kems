/* Functional boundary checks. Synthetic entropy only; no resource clocks. */
#include "ce_kem.h"
#include "construction.h"
#include "research_kem.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define GUARD 32
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "Failed at line %d: %s\n", __LINE__, #x); return 1; } } while (0)
static unsigned calls, fail, label, zero_mode;
static void reset(unsigned value) { calls = fail = zero_mode = 0; label = value; }
int mc_randombytes(unsigned char *out, size_t length) {
    unsigned char input[16] = {'M','C','A','P','I', GFBITS, SYS_T};
    unsigned serial = ++calls;
    if (fail == serial) { memset(out, 0x5a, length); return -1; }
    if (zero_mode) { memset(out, 0, length); return 0; }
    for (int i = 0; i < 4; ++i) { input[8+i] = (unsigned char)(label >> (8*i)); input[12+i] = (unsigned char)(serial >> (8*i)); }
    return mc_shake(out, length, input, sizeof input);
}
static unsigned char *guarded(size_t n) {
    unsigned char *p = malloc(n + 2 * GUARD);
    if (p) memset(p, 0xa5, n + 2 * GUARD);
    return p;
}
static int intact(const unsigned char *p, size_t n) {
    for (int i = 0; i < GUARD; ++i) if (p[i] != 0xa5 || p[GUARD+n+i] != 0xa5) return 0;
    return 1;
}
int main(void) {
    unsigned char *pkr = guarded(MC_PK_BYTES), *skr = guarded(MC_SK_BYTES), *ctr = guarded(MC_CT_BYTES), *ssr = guarded(32);
    CHECK(pkr && skr && ctr && ssr);
    ce_buffer pk = {pkr + GUARD, MC_PK_BYTES, 123}, sk = {skr + GUARD, MC_SK_BYTES, 123};
    ce_buffer ct = {ctr + GUARD, MC_CT_BYTES, 123}, ss = {ssr + GUARD, 32, 123};
    ce_config config = {EXPECTED_CONFIGURATION, NULL, 0, {MC_PK_BYTES,MC_SK_BYTES,MC_CT_BYTES,32}};
    void *state = &config;
    CHECK(ce_open(NULL, &state) == CE_ERROR && state == NULL);
    CHECK(ce_open(&config, NULL) == CE_ERROR);
    config.id = "wrong"; CHECK(ce_open(&config, &state) == CE_ERROR); config.id = EXPECTED_CONFIGURATION;
    for (int i = 0; i < 4; ++i) { ++config.capacities[i]; CHECK(ce_open(&config, &state) == CE_ERROR); --config.capacities[i]; }
    CHECK(ce_open(&config, &state) == CE_OK && state == NULL && ce_self_test(&config) == CE_UNSUPPORTED);
    unsigned char expected[32], zero_preimage[1+SYS_N/8+SYND_BYTES];
    for (unsigned round = 0; round < 3; ++round) {
        reset(round);
        CHECK(ce_keygen(state, &pk, &sk) == CE_OK && pk.length == MC_PK_BYTES && sk.length == MC_SK_BYTES && calls == 1);
        CHECK(ce_encapsulate(state, (ce_input){pk.data,pk.length}, &ct, &ss) == CE_OK);
        CHECK(ct.length == MC_CT_BYTES && ss.length == 32);
        memcpy(expected, ss.data, 32); unsigned before = calls;
        CHECK(ce_decapsulate(state, (ce_input){sk.data,sk.length}, (ce_input){ct.data,ct.length}, &ss) == CE_OK);
        CHECK(!memcmp(expected, ss.data, 32) && calls == before);
        memset(ct.data, 0, MC_CT_BYTES); memset(zero_preimage, 0, sizeof zero_preimage);
        memcpy(zero_preimage+1, sk.data+MC_SK_BYTES-SYS_N/8, SYS_N/8);
        CHECK(mc_shake(expected, 32, zero_preimage, sizeof zero_preimage) == 0);
        CHECK(ce_decapsulate(state, (ce_input){sk.data,sk.length}, (ce_input){ct.data,ct.length}, &ss) == CE_OK);
        CHECK(!memcmp(expected, ss.data, 32) && calls == before);
        CHECK(intact(pkr,MC_PK_BYTES) && intact(skr,MC_SK_BYTES) && intact(ctr,MC_CT_BYTES) && intact(ssr,32));
    }
    reset(100);
    for (int delta = -1; delta <= 1; delta += 2) {
        CHECK(ce_encapsulate(state,(ce_input){pk.data,MC_PK_BYTES+delta},&ct,&ss)==CE_REJECT && ct.length==0 && ss.length==0);
        CHECK(ce_decapsulate(state,(ce_input){sk.data,MC_SK_BYTES+delta},(ce_input){ct.data,MC_CT_BYTES},&ss)==CE_REJECT && ss.length==0);
        CHECK(ce_decapsulate(state,(ce_input){sk.data,MC_SK_BYTES},(ce_input){ct.data,MC_CT_BYTES+delta},&ss)==CE_REJECT && ss.length==0);
    }
    CHECK(calls==0);
    for (int which=0; which<5; ++which) {
        ce_buffer *small=which==0?&pk:which==1?&sk:which==2?&ct:&ss;
        size_t original=small->capacity;
        for (int zero=0; zero<2; ++zero) {
            small->capacity=zero?0:original-1;
            int result=which<2?ce_keygen(state,&pk,&sk):which<4?
                ce_encapsulate(state,(ce_input){pk.data,MC_PK_BYTES},&ct,&ss):
                ce_decapsulate(state,(ce_input){sk.data,MC_SK_BYTES},(ce_input){ct.data,MC_CT_BYTES},&ss);
            CHECK(result==CE_CAPACITY && calls==0);
        }
        small->capacity=original;
    }
    unsigned padding_checks=0;
    if (PK_NCOLS%8) for (unsigned bit=PK_NCOLS%8;bit<8;++bit) {
        pk.data[PK_ROW_BYTES-1]^=(unsigned char)(1U<<bit);
        CHECK(ce_encapsulate(state,(ce_input){pk.data,MC_PK_BYTES},&ct,&ss)==CE_REJECT && calls==0);
        pk.data[PK_ROW_BYTES-1]^=(unsigned char)(1U<<bit); ++padding_checks;
    }
    if (PK_NROWS%8) for (unsigned bit=PK_NROWS%8;bit<8;++bit) {
        ct.data[MC_CT_BYTES-1]^=(unsigned char)(1U<<bit);
        CHECK(ce_decapsulate(state,(ce_input){sk.data,MC_SK_BYTES},(ce_input){ct.data,MC_CT_BYTES},&ss)==CE_REJECT);
        ct.data[MC_CT_BYTES-1]^=(unsigned char)(1U<<bit); ++padding_checks;
    }
    sk.data[32]^=1;
    CHECK(ce_decapsulate(state,(ce_input){sk.data,MC_SK_BYTES},(ce_input){ct.data,MC_CT_BYTES},&ss)==CE_REJECT);
    sk.data[32]^=1;
    for (int which=0;which<2;++which) {
        reset(777);fail=1;
        int result=which?ce_encapsulate(state,(ce_input){pk.data,MC_PK_BYTES},&ct,&ss):ce_keygen(state,&pk,&sk);
        CHECK(result==CE_ERROR && calls==1);
        CHECK(which?(ct.length==0 && ss.length==0):(pk.length==0 && sk.length==0));
        CHECK(intact(pkr,MC_PK_BYTES) && intact(skr,MC_SK_BYTES) && intact(ctr,MC_CT_BYTES) && intact(ssr,32));
    }
    reset(999);zero_mode=1;
    CHECK(ce_encapsulate(state,(ce_input){pk.data,MC_PK_BYTES},&ct,&ss)==CE_ERROR);
    CHECK(calls==MC_MAX_ATTEMPTS && ct.length==0 && ss.length==0);
    for(unsigned sample=0;sample<16;++sample) {
        reset(2000+sample);
        CHECK(mc_randombytes(sk.data,MC_SK_BYTES)==0 && mc_randombytes(ct.data,MC_CT_BYTES)==0);
        for(int i=0;i<8;++i)sk.data[32+i]=(unsigned char)(i<4?255:0);
        if(GFBITS%8)for(int i=0;i<SYS_T;++i)sk.data[40+(i+1)*GF_BYTES-1]&=(1U<<(GFBITS%8))-1U;
        if(PK_NROWS%8)ct.data[MC_CT_BYTES-1]&=(1U<<(PK_NROWS%8))-1U;
        CHECK(mc_decaps(expected,ct.data,sk.data)==0);
        unsigned before=calls;
        CHECK(ce_decapsulate(state,(ce_input){sk.data,MC_SK_BYTES},(ce_input){ct.data,MC_CT_BYTES},&ss)==CE_OK);
        CHECK(ss.length==32 && !memcmp(ss.data,expected,32) && calls==before);
        CHECK(intact(pkr,MC_PK_BYTES) && intact(skr,MC_SK_BYTES) && intact(ctr,MC_CT_BYTES) && intact(ssr,32));
    }
    ce_close(state);
    printf("{\"keys\":3,\"exchanges\":3,\"fallbacks\":3,\"lengths\":6,\"capacities\":10,\"entropy_failures\":2,\"sampler_exhaustion\":1,\"malformed_pairs\":16,\"padding_checks\":%u,\"status\":\"passed\"}\n",padding_checks);
    free(pkr);free(skr);free(ctr);free(ssr);
    return 0;
}
