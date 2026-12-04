/* Original generic boundary around the pinned Classic McEliece primitives.
 * Non-f, non-pc, narrow decoding; all rejection limits are explicit aborts.
 * This is a research implementation, not a side-channel certification. */
#include "research_kem.h"
#include "controlbits.h"
#include "decrypt.h"
#include "pk_gen.h"
#include "sk_gen.h"
#include "util.h"
#include <openssl/crypto.h>
#include <openssl/evp.h>
#include <string.h>

int mc_shake(unsigned char *out, size_t outlen, const unsigned char *in, size_t inlen) {
    EVP_MD_CTX *ctx = EVP_MD_CTX_new();
    if (!ctx) return -1;
    int ok = EVP_DigestInit_ex(ctx, EVP_shake256(), NULL) == 1 &&
             EVP_DigestUpdate(ctx, in, inlen) == 1 &&
             EVP_DigestFinalXOF(ctx, out, outlen) == 1;
    EVP_MD_CTX_free(ctx);
    return ok ? 0 : -1;
}

int mc_keypair_seed(unsigned char *pk, unsigned char *sk, const unsigned char initial[32],
                    unsigned limit, unsigned *attempts) {
    unsigned char seed[33] = {64};
    unsigned char expanded[SYS_N / 8 + (1U << GFBITS) * 4 + 2 * SYS_T + 32];
    gf beta[SYS_T], polynomial[SYS_T];
    uint32_t tickets[1U << GFBITS];
    int16_t permutation[1U << GFBITS];
    int status = -1;
    if (!pk || !sk || !initial || !attempts || limit < 1 || limit > 4096) return -1;
    *attempts = 0;
    memcpy(seed + 1, initial, 32);
    for (unsigned attempt = 1; attempt <= limit; ++attempt) {
        *attempts = attempt;
        if (mc_shake(expanded, sizeof expanded, seed, sizeof seed)) goto done;
        memcpy(sk, seed + 1, 32);
        memcpy(seed + 1, expanded + sizeof expanded - 32, 32);
        const unsigned char *ticket_bytes = expanded + SYS_N / 8;
        const unsigned char *beta_bytes = ticket_bytes + (1U << GFBITS) * 4;
        for (int i = 0; i < SYS_T; ++i)
            beta[i] = (gf)((beta_bytes[2 * i] | ((unsigned)beta_bytes[2 * i + 1] << 8)) & GFMASK);
        if (genpoly_gen(polynomial, beta)) continue;
        for (int i = 0; i < SYS_T; ++i) store_gf(sk + 40 + GF_BYTES * i, polynomial[i]);
        for (unsigned i = 0; i < (1U << GFBITS); ++i) tickets[i] = load4(ticket_bytes + 4 * i);
        if (pk_gen(pk, sk + 40, tickets, permutation)) continue;
        if (controlbitsfrompermutation(sk + 40 + IRR_BYTES, permutation, GFBITS, 1U << GFBITS)) goto done;
        store8(sk + 32, UINT64_C(0xFFFFFFFF));
        memcpy(sk + 40 + IRR_BYTES + COND_BYTES, expanded, SYS_N / 8);
        status = 0;
        break;
    }
done:
    if (status) { OPENSSL_cleanse(pk, MC_PK_BYTES); OPENSSL_cleanse(sk, MC_SK_BYTES); }
    OPENSSL_cleanse(seed, sizeof seed); OPENSSL_cleanse(expanded, sizeof expanded);
    OPENSSL_cleanse(beta, sizeof beta); OPENSSL_cleanse(polynomial, sizeof polynomial);
    OPENSSL_cleanse(tickets, sizeof tickets); OPENSSL_cleanse(permutation, sizeof permutation);
    return status;
}

static int public_canonical(const unsigned char *pk) {
    unsigned bad = 0;
    if (PK_NCOLS % 8)
        for (int row = 0; row < PK_NROWS; ++row) bad |= pk[(row + 1) * PK_ROW_BYTES - 1] >> (PK_NCOLS % 8);
    return bad == 0;
}

static int fixed_weight(unsigned char *error, mc_random_fn random, void *state, unsigned limit) {
    unsigned char bytes[2 * SAMPLE_TAU];
    uint16_t positions[SYS_T];
    int result = -1;
    for (unsigned attempt = 0; attempt < limit; ++attempt) {
        if (random(state, bytes, sizeof bytes)) goto done;
        unsigned count = 0;
        for (int i = 0; i < SAMPLE_TAU && count < SYS_T; ++i) {
            unsigned x = (bytes[2 * i] | ((unsigned)bytes[2 * i + 1] << 8)) & GFMASK;
            if (x < SYS_N) positions[count++] = (uint16_t)x;
        }
        if (count != SYS_T) continue;
        unsigned duplicate = 0;
        for (unsigned i = 0; i < SYS_T; ++i)
            for (unsigned j = 0; j < i; ++j) duplicate |= positions[i] == positions[j];
        if (duplicate) continue;
        memset(error, 0, SYS_N / 8);
        /* Fixed-access output construction; do not index the buffer by secrets. */
        for (unsigned i = 0; i < SYS_N / 8; ++i)
            for (unsigned j = 0; j < SYS_T; ++j)
                error[i] |= (unsigned char)((1U << (positions[j] & 7)) & (0U - (i == positions[j] / 8U)));
        result = 0;
        break;
    }
done:
    OPENSSL_cleanse(bytes, sizeof bytes); OPENSSL_cleanse(positions, sizeof positions);
    return result;
}

int mc_encaps(unsigned char *ct, unsigned char *key, const unsigned char *pk,
              mc_random_fn random, void *state, unsigned limit) {
    unsigned char error[SYS_N / 8], high[PK_ROW_BYTES];
    unsigned char preimage[1 + SYS_N / 8 + SYND_BYTES] = {1};
    int status = -1;
    if (!ct || !key || !pk || !random || limit < 1 || limit > 4096) return -1;
    if (!public_canonical(pk)) goto done;
    if (fixed_weight(error, random, state, limit)) goto done;
    for (int j = 0; j < PK_ROW_BYTES; ++j) {
        unsigned index = PK_NROWS / 8 + j;
        unsigned value = error[index] >> (PK_NROWS % 8);
        if (PK_NROWS % 8 && index + 1 < SYS_N / 8)
            value |= (unsigned)error[index + 1] << (8 - PK_NROWS % 8);
        high[j] = (unsigned char)value;
    }
    memset(ct, 0, SYND_BYTES);
    for (int row = 0; row < PK_NROWS; ++row) {
        unsigned parity = 0;
        for (int j = 0; j < PK_ROW_BYTES; ++j) parity ^= pk[row * PK_ROW_BYTES + j] & high[j];
        parity ^= parity >> 4; parity ^= parity >> 2; parity ^= parity >> 1;
        parity = (parity ^ (error[row / 8] >> (row % 8))) & 1U;
        ct[row / 8] |= (unsigned char)(parity << (row % 8));
    }
    memcpy(preimage + 1, error, SYS_N / 8);
    memcpy(preimage + 1 + SYS_N / 8, ct, SYND_BYTES);
    status = mc_shake(key, 32, preimage, sizeof preimage);
done:
    if (status) { OPENSSL_cleanse(ct, SYND_BYTES); OPENSSL_cleanse(key, 32); }
    OPENSSL_cleanse(error, sizeof error); OPENSSL_cleanse(high, sizeof high);
    OPENSSL_cleanse(preimage, sizeof preimage);
    return status;
}

int mc_decaps(unsigned char *key, const unsigned char *ct, const unsigned char *sk) {
    unsigned char error[SYS_N / 8], preimage[1 + SYS_N / 8 + SYND_BYTES];
    unsigned bad = 0;
    int status = -1;
    if (!key || !ct || !sk) return -1;
    if (PK_NROWS % 8) bad |= ct[SYND_BYTES - 1] >> (PK_NROWS % 8);
    for (int i = 0; i < 8; ++i) bad |= sk[32 + i] ^ (i < 4 ? 255U : 0U);
    if (GFBITS % 8)
        for (int i = 0; i < SYS_T; ++i) bad |= sk[40 + (i + 1) * GF_BYTES - 1] >> (GFBITS % 8);
    if (bad) goto done;
    unsigned accepted = 1U ^ (unsigned)decrypt(error, sk + 40, ct);
    unsigned mask = 0U - accepted;
    const unsigned char *fallback = sk + 40 + IRR_BYTES + COND_BYTES;
    preimage[0] = (unsigned char)accepted;
    for (int i = 0; i < SYS_N / 8; ++i) preimage[1 + i] = (unsigned char)((error[i] & mask) | (fallback[i] & ~mask));
    memcpy(preimage + 1 + SYS_N / 8, ct, SYND_BYTES);
    status = mc_shake(key, 32, preimage, sizeof preimage);
done:
    if (status) OPENSSL_cleanse(key, 32);
    OPENSSL_cleanse(error, sizeof error); OPENSSL_cleanse(preimage, sizeof preimage);
    return status;
}
