/* Functional API checks only. Deterministic test entropy must never be used
 * in a measurement or deployment binary. There are no clocks in this file. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "ce_kem.h"
#include "construction.h"
#include "hqc-kem.h"
#include "parameters.h"
#include "fips202.h"
#include "parsing.h"
#include "symmetric.h"

#define GUARD 32
#define EXTRA 16
#define CHECK(x) do { if (!(x)) { \
    fprintf(stderr, "API check failed at line %d: %s\n", __LINE__, #x); return 1; \
} } while (0)

static shake256incctx rng;
static unsigned rng_calls, fail_at;
static void reseed(unsigned value) {
    uint8_t seed[8] = {'A','P','I','H',(uint8_t)value,(uint8_t)PARAM_OMEGA,
                      (uint8_t)PARAM_K,(uint8_t)(PARAM_N2 / 128)};
    shake256_inc_init(&rng);
    shake256_inc_absorb(&rng, seed, sizeof seed);
    shake256_inc_finalize(&rng);
    rng_calls = fail_at = 0;
}

int randombytes(uint8_t *out, size_t size) {
    ++rng_calls;
    if (fail_at && rng_calls == fail_at) {
        memset(out, 0x5a, size); /* also exercise a provider's partial failure */
        return -1;
    }
    shake256_inc_squeeze(out, size, &rng);
    return 0;
}

static int guards(const uint8_t *raw, size_t size) {
    for (size_t i = 0; i < GUARD; ++i)
        if (raw[i] != 0xa5) return 0;
    for (size_t i = GUARD + size; i < 2 * GUARD + size + EXTRA; ++i)
        if (raw[i] != 0xa5) return 0;
    return 1;
}

static int untouched(const uint8_t *raw, size_t size) {
    for (size_t i = 0; i < 2 * GUARD + size + EXTRA; ++i)
        if (raw[i] != 0xa5) return 0;
    return 1;
}

static void fallback(uint8_t out[32], const uint8_t *pk, const uint8_t *sk,
                     const uint8_t *ct) {
    uint8_t hash_pk[32], seed_pke[SEED_BYTES], sigma[PARAM_K], salt[SALT_BYTES];
    uint64_t u[VEC_N_SIZE_64] = {0}, v[VEC_N1N2_SIZE_64] = {0};
    shake256_xof_ctx expansion;
    xof_init_dom_sep(&expansion, sk, SEED_BYTES, PARAM_K);
    xof_get_bytes(&expansion, seed_pke, SEED_BYTES);
    xof_get_bytes(&expansion, sigma, PARAM_K);
    hash_h(hash_pk, pk);
    hqc_c_kem_from_string(u, v, salt, ct);
    hash_j(out, hash_pk, sigma, u, v, salt);
}

int main(void) {
    uint8_t pk_raw[2 * GUARD + CRYPTO_PUBLICKEYBYTES + EXTRA];
    uint8_t sk_raw[2 * GUARD + CRYPTO_SECRETKEYBYTES + EXTRA];
    uint8_t ct_raw[2 * GUARD + CRYPTO_CIPHERTEXTBYTES + EXTRA];
    uint8_t ss_raw[2 * GUARD + CRYPTO_BYTES + EXTRA];
    uint8_t pk_expected[CRYPTO_PUBLICKEYBYTES], sk_expected[CRYPTO_SECRETKEYBYTES];
    uint8_t ct_expected[CRYPTO_CIPHERTEXTBYTES], ss_expected[CRYPTO_BYTES];
    ce_buffer pk = {pk_raw + GUARD, CRYPTO_PUBLICKEYBYTES, 0};
    ce_buffer sk = {sk_raw + GUARD, CRYPTO_SECRETKEYBYTES, 0};
    ce_buffer ct = {ct_raw + GUARD, CRYPTO_CIPHERTEXTBYTES, 0};
    ce_buffer ss = {ss_raw + GUARD, CRYPTO_BYTES, 0};
    ce_config config = {EXPECTED_CONFIGURATION, NULL, 0,
        {CRYPTO_PUBLICKEYBYTES, CRYPTO_SECRETKEYBYTES, CRYPTO_CIPHERTEXTBYTES, CRYPTO_BYTES}};
    void *state = &config;
    CHECK(ce_open(NULL, &state) == CE_ERROR && state == NULL);
    CHECK(ce_open(&config, NULL) == CE_ERROR);
    config.id = "wrong-tuple";
    CHECK(ce_open(&config, &state) == CE_ERROR);
    config.id = EXPECTED_CONFIGURATION;
    for (unsigned i = 0; i < 4; ++i) {
        ++config.capacities[i];
        CHECK(ce_open(&config, &state) == CE_ERROR);
        --config.capacities[i];
    }
    CHECK(ce_open(&config, &state) == CE_OK && state == NULL);
    CHECK(ce_self_test(&config) == CE_UNSUPPORTED);

    for (unsigned round = 0; round < 4; ++round) {
        memset(pk_raw, 0xa5, sizeof pk_raw);
        memset(sk_raw, 0xa5, sizeof sk_raw);
        memset(ct_raw, 0xa5, sizeof ct_raw);
        memset(ss_raw, 0xa5, sizeof ss_raw);
        reseed(round);
        CHECK(hqc_kem_keygen(pk_expected, sk_expected) == 0);
        reseed(round);
        CHECK(ce_keygen(state, &pk, &sk) == CE_OK);
        CHECK(pk.length == CRYPTO_PUBLICKEYBYTES && sk.length == CRYPTO_SECRETKEYBYTES);
        CHECK(!memcmp(pk.data, pk_expected, pk.length) && !memcmp(sk.data, sk_expected, sk.length));
        CHECK(guards(pk_raw, pk.length) && guards(sk_raw, sk.length));
        CHECK(rng_calls == 1);

        reseed(round + 100);
        CHECK(hqc_kem_encaps(ss_expected, ct_expected, pk_expected) == 0);
        reseed(round + 100);
        CHECK(ce_encapsulate(state, (ce_input){pk.data, pk.length}, &ct, &ss) == CE_OK);
        CHECK(ct.length == CRYPTO_CIPHERTEXTBYTES && ss.length == CRYPTO_BYTES);
        CHECK(!memcmp(ct.data, ct_expected, ct.length) && !memcmp(ss.data, ss_expected, ss.length));
        CHECK(guards(ct_raw, ct.length) && guards(ss_raw, ss.length));
        CHECK(rng_calls == 2);
        reseed(round + 200);
        CHECK(ce_decapsulate(state, (ce_input){sk.data, sk.length},
                             (ce_input){ct.data, ct.length}, &ss) == CE_OK);
        CHECK(ss.length == CRYPTO_BYTES && !memcmp(ss.data, ss_expected, ss.length));
        CHECK(guards(ss_raw, ss.length) && rng_calls == 0);

        /* Changing only salt, or setting a noncanonical ring padding bit,
           must give the specified J output, not an API error or normalized ct. */
        const size_t positions[] = {CRYPTO_CIPHERTEXTBYTES - 1, VEC_N_SIZE_BYTES - 1};
        const uint8_t masks[] = {1, 0x80};
        for (unsigned i = 0; i < 2; ++i) {
            ct.data[positions[i]] ^= masks[i];
            fallback(ss_expected, pk.data, sk.data, ct.data);
            CHECK(ce_decapsulate(state, (ce_input){sk.data, sk.length},
                                 (ce_input){ct.data, ct.length}, &ss) == CE_OK);
            CHECK(ss.length == CRYPTO_BYTES && !memcmp(ss.data, ss_expected, ss.length));
            CHECK(guards(ss_raw, ss.length) && rng_calls == 0);
            ct.data[positions[i]] ^= masks[i];
        }
    }

    /* Exercise malformed fixed-length ciphertexts and arbitrary private seeds.
       Every 32-byte seed is a valid private-key encoding. This is a finite
       memory-safety/operation-boundary probe, not a proof about all inputs. */
    for (unsigned sample = 0; sample < 32; ++sample) {
        reseed(sample + 40);
        CHECK(randombytes(sk_expected, sizeof sk_expected) == 0);
        CHECK(randombytes(ct_expected, sizeof ct_expected) == 0);
        CHECK(hqc_kem_decaps(ss_expected, sk_expected, ct_expected) == 0);
        memset(ss_raw, 0xa5, sizeof ss_raw);
        unsigned before = rng_calls;
        CHECK(ce_decapsulate(state, (ce_input){sk_expected, sizeof sk_expected},
                             (ce_input){ct_expected, sizeof ct_expected}, &ss) == CE_OK);
        CHECK(ss.length == CRYPTO_BYTES && !memcmp(ss.data, ss_expected, ss.length));
        CHECK(guards(ss_raw, ss.length) && rng_calls == before);
    }

    /* Malformed lengths, including oversized inputs, fail without drawing
       entropy, writing output data, or leaving a stale successful length. */
    memcpy(pk.data, pk_expected, sizeof pk_expected);
    memcpy(sk.data, sk_expected, sizeof sk_expected);
    memcpy(ct.data, ct_expected, sizeof ct_expected);
    reseed(17);
    for (unsigned over = 0; over < 2; ++over) {
        const size_t pk_len = CRYPTO_PUBLICKEYBYTES - 1 + 2 * over;
        const size_t sk_len = CRYPTO_SECRETKEYBYTES - 1 + 2 * over;
        const size_t ct_len = CRYPTO_CIPHERTEXTBYTES - 1 + 2 * over;
        memset(ct_raw, 0xa5, sizeof ct_raw);
        memset(ss_raw, 0xa5, sizeof ss_raw);
        ct.length = ss.length = 123;
        CHECK(ce_encapsulate(state, (ce_input){pk.data, pk_len}, &ct, &ss) == CE_REJECT);
        CHECK(ct.length == 0 && ss.length == 0 && rng_calls == 0);
        CHECK(untouched(ct_raw, CRYPTO_CIPHERTEXTBYTES) && untouched(ss_raw, CRYPTO_BYTES));
        ss.length = 123;
        CHECK(ce_decapsulate(state, (ce_input){sk.data, sk_len},
                             (ce_input){ct.data, CRYPTO_CIPHERTEXTBYTES}, &ss) == CE_REJECT);
        CHECK(ss.length == 0 && untouched(ss_raw, CRYPTO_BYTES));
        ss.length = 123;
        CHECK(ce_decapsulate(state, (ce_input){sk.data, CRYPTO_SECRETKEYBYTES},
                             (ce_input){ct.data, ct_len}, &ss) == CE_REJECT);
        CHECK(ss.length == 0 && untouched(ss_raw, CRYPTO_BYTES));
    }
    for (unsigned bit = PARAM_N % 8; bit < 8; ++bit) {
        pk.data[CRYPTO_PUBLICKEYBYTES - 1] ^= (uint8_t)(1U << bit);
        CHECK(ce_encapsulate(state, (ce_input){pk.data, CRYPTO_PUBLICKEYBYTES}, &ct, &ss) == CE_REJECT);
        CHECK(untouched(ct_raw, CRYPTO_CIPHERTEXTBYTES) && untouched(ss_raw, CRYPTO_BYTES));
        pk.data[CRYPTO_PUBLICKEYBYTES - 1] ^= (uint8_t)(1U << bit);
    }
    CHECK(rng_calls == 0);

    for (unsigned which = 0; which < 5; ++which) {
        ce_buffer *small = which == 0 ? &pk : which == 1 ? &sk : which == 2 ? &ct : &ss;
        size_t capacity = small->capacity;
        for (unsigned zero = 0; zero < 2; ++zero) {
            memset(pk_raw, 0xa5, sizeof pk_raw);
            memset(sk_raw, 0xa5, sizeof sk_raw);
            memset(ct_raw, 0xa5, sizeof ct_raw);
            memset(ss_raw, 0xa5, sizeof ss_raw);
            small->capacity = zero ? 0 : capacity - 1;
            pk.length = sk.length = ct.length = ss.length = 123;
            if (which < 2) {
                CHECK(ce_keygen(state, &pk, &sk) == CE_CAPACITY);
                CHECK(pk.length == 0 && sk.length == 0);
                CHECK(untouched(pk_raw, CRYPTO_PUBLICKEYBYTES) && untouched(sk_raw, CRYPTO_SECRETKEYBYTES));
            } else if (which < 4) {
                CHECK(ce_encapsulate(state, (ce_input){pk_expected, sizeof pk_expected}, &ct, &ss) == CE_CAPACITY);
                CHECK(ct.length == 0 && ss.length == 0);
                CHECK(untouched(ct_raw, CRYPTO_CIPHERTEXTBYTES) && untouched(ss_raw, CRYPTO_BYTES));
            } else {
                CHECK(ce_decapsulate(state, (ce_input){sk_expected, sizeof sk_expected},
                                     (ce_input){ct_expected, sizeof ct_expected}, &ss) == CE_CAPACITY);
                CHECK(ss.length == 0 && untouched(ss_raw, CRYPTO_BYTES));
            }
            CHECK(rng_calls == 0);
        }
        small->capacity = capacity;
    }

    /* Entropy failure propagates, even on encapsulation's second draw. */
    for (unsigned which = 0; which < 3; ++which) {
        memset(pk_raw, 0xa5, sizeof pk_raw);
        memset(sk_raw, 0xa5, sizeof sk_raw);
        memset(ct_raw, 0xa5, sizeof ct_raw);
        memset(ss_raw, 0xa5, sizeof ss_raw);
        pk.length = sk.length = ct.length = ss.length = 123;
        reseed(33);
        fail_at = which == 2 ? 2 : 1;
        if (which == 0) {
            CHECK(ce_keygen(state, &pk, &sk) == CE_ERROR);
            CHECK(pk.length == 0 && sk.length == 0);
            CHECK(untouched(pk_raw, CRYPTO_PUBLICKEYBYTES) && untouched(sk_raw, CRYPTO_SECRETKEYBYTES));
        } else {
            CHECK(ce_encapsulate(state, (ce_input){pk_expected, sizeof pk_expected}, &ct, &ss) == CE_ERROR);
            CHECK(ct.length == 0 && ss.length == 0);
            CHECK(untouched(ct_raw, CRYPTO_CIPHERTEXTBYTES) && untouched(ss_raw, CRYPTO_BYTES));
        }
        CHECK(rng_calls == fail_at);
    }
    ce_close(state);
    printf("{\"keys\":4,\"exchanges\":4,\"exact_fallbacks\":8,"
           "\"malformed_ciphertexts\":32,"
           "\"length_checks\":6,\"capacity_checks\":10,\"entropy_failures\":3,"
           "\"canonical_public_key_checks\":%u,\"status\":\"passed\"}\n", 8 - PARAM_N % 8);
    return 0;
}
