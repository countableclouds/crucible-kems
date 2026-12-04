/* Exact common operation boundary for the rate-path native candidate.
 * No per-key preparation or cached expanded secrets live between calls. */
#include "ce_kem.h"
#include "construction.h"
#include "research_kem.h"
#include <openssl/crypto.h>

int mc_randombytes(unsigned char *, size_t);
static int entropy(void *unused, unsigned char *out, size_t length) {
    (void)unused;
    return mc_randombytes(out, length);
}

int ce_open(const ce_config *config, void **state) {
    if (!state) return CE_ERROR;
    *state = NULL;
    if (!config || !config->id || strcmp(config->id, EXPECTED_CONFIGURATION) ||
        config->capacities[0] != MC_PK_BYTES || config->capacities[1] != MC_SK_BYTES ||
        config->capacities[2] != MC_CT_BYTES || config->capacities[3] != MC_SS_BYTES) return CE_ERROR;
    return CE_OK;
}
void ce_close(void *state) { (void)state; }

int ce_keygen(void *state, ce_buffer *pk, ce_buffer *sk) {
    unsigned char seed[32];
    unsigned attempts;
    (void)state;
    if (!pk || !sk) return CE_ERROR;
    pk->length = sk->length = 0;
    if (pk->capacity < MC_PK_BYTES || sk->capacity < MC_SK_BYTES) return CE_CAPACITY;
    if (!pk->data || !sk->data) return CE_ERROR;
    int result = mc_randombytes(seed, sizeof seed);
    if (!result) result = mc_keypair_seed(pk->data, sk->data, seed, MC_MAX_ATTEMPTS, &attempts);
    OPENSSL_cleanse(seed, sizeof seed);
    if (result) return CE_ERROR;
    pk->length = MC_PK_BYTES; sk->length = MC_SK_BYTES;
    return CE_OK;
}

int ce_encapsulate(void *state, ce_input pk, ce_buffer *ct, ce_buffer *ss) {
    (void)state;
    if (!ct || !ss) return CE_ERROR;
    ct->length = ss->length = 0;
    if (!pk.data || pk.length != MC_PK_BYTES) return CE_REJECT;
    if (PK_NCOLS % 8)
        for (int row = 0; row < PK_NROWS; ++row)
            if (pk.data[(row + 1) * PK_ROW_BYTES - 1] >> (PK_NCOLS % 8)) return CE_REJECT;
    if (ct->capacity < MC_CT_BYTES || ss->capacity < MC_SS_BYTES) return CE_CAPACITY;
    if (!ct->data || !ss->data) return CE_ERROR;
    if (mc_encaps(ct->data, ss->data, pk.data, entropy, NULL, MC_MAX_ATTEMPTS)) return CE_ERROR;
    ct->length = MC_CT_BYTES; ss->length = MC_SS_BYTES;
    return CE_OK;
}

int ce_decapsulate(void *state, ce_input sk, ce_input ct, ce_buffer *ss) {
    (void)state;
    if (!ss) return CE_ERROR;
    ss->length = 0;
    if (!sk.data || !ct.data || sk.length != MC_SK_BYTES || ct.length != MC_CT_BYTES) return CE_REJECT;
    if (PK_NROWS % 8 && ct.data[MC_CT_BYTES - 1] >> (PK_NROWS % 8)) return CE_REJECT;
    for (int i = 0; i < 8; ++i)
        if (sk.data[32 + i] != (i < 4 ? 255U : 0U)) return CE_REJECT;
    if (GFBITS % 8)
        for (int i = 0; i < SYS_T; ++i)
            if (sk.data[40 + (i + 1) * GF_BYTES - 1] >> (GFBITS % 8)) return CE_REJECT;
    if (ss->capacity < MC_SS_BYTES) return CE_CAPACITY;
    if (!ss->data) return CE_ERROR;
    if (mc_decaps(ss->data, ct.data, sk.data)) return CE_ERROR;
    ss->length = MC_SS_BYTES;
    return CE_OK;
}

int ce_self_test(const ce_config *config) { (void)config; return CE_UNSUPPORTED; }
