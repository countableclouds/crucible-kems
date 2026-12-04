/* Common native operation boundary for one exact HQC v5.1 research tuple.
 *
 * construction.h identifies the tuple compiled into the pinned upstream core.
 * No key, expanded seed or derived public key is retained between operations.
 * In particular, decapsulation includes upstream's regeneration of the PKE
 * keypair from the 32-byte private seed. Entropy is supplied by the linked
 * randombytes provider, which must be identified by the final build receipt.
 */
#include "ce_kem.h"
#include "construction.h"
#include "hqc-kem.h"
#include "parameters.h"

_Static_assert(PARAM_N % 8 != 0, "This family uses odd prime ring lengths");

int ce_open(const ce_config *config, void **state) {
    if (state == NULL) return CE_ERROR;
    *state = NULL;
    if (config == NULL || config->id == NULL ||
        strcmp(config->id, EXPECTED_CONFIGURATION) ||
        config->capacities[0] != CRYPTO_PUBLICKEYBYTES ||
        config->capacities[1] != CRYPTO_SECRETKEYBYTES ||
        config->capacities[2] != CRYPTO_CIPHERTEXTBYTES ||
        config->capacities[3] != CRYPTO_BYTES) return CE_ERROR;
    return CE_OK;
}

void ce_close(void *state) { (void)state; }

int ce_keygen(void *state, ce_buffer *pk, ce_buffer *sk) {
    (void)state;
    if (pk == NULL || sk == NULL) return CE_ERROR;
    pk->length = 0;
    sk->length = 0;
    if (pk->capacity < CRYPTO_PUBLICKEYBYTES ||
        sk->capacity < CRYPTO_SECRETKEYBYTES) return CE_CAPACITY;
    if (pk->data == NULL || sk->data == NULL) return CE_ERROR;
    if (hqc_kem_keygen(pk->data, sk->data)) return CE_ERROR;
    pk->length = CRYPTO_PUBLICKEYBYTES;
    sk->length = CRYPTO_SECRETKEYBYTES;
    return CE_OK;
}

int ce_encapsulate(void *state, ce_input pk, ce_buffer *ct, ce_buffer *ss) {
    (void)state;
    if (ct == NULL || ss == NULL) return CE_ERROR;
    ct->length = 0;
    ss->length = 0;
    if (pk.data == NULL || pk.length != CRYPTO_PUBLICKEYBYTES) return CE_REJECT;
    /* The ring element has exactly n bits. The unused high bits of its final
       byte are not part of an encapsulation key's canonical encoding. */
    if (pk.data[CRYPTO_PUBLICKEYBYTES - 1] >> (PARAM_N % 8)) return CE_REJECT;
    if (ct->capacity < CRYPTO_CIPHERTEXTBYTES || ss->capacity < CRYPTO_BYTES)
        return CE_CAPACITY;
    if (ct->data == NULL || ss->data == NULL) return CE_ERROR;
    if (hqc_kem_encaps(ss->data, ct->data, pk.data)) return CE_ERROR;
    ct->length = CRYPTO_CIPHERTEXTBYTES;
    ss->length = CRYPTO_BYTES;
    return CE_OK;
}

int ce_decapsulate(void *state, ce_input sk, ce_input ct, ce_buffer *ss) {
    (void)state;
    if (ss == NULL) return CE_ERROR;
    ss->length = 0;
    if (sk.data == NULL || ct.data == NULL ||
        sk.length != CRYPTO_SECRETKEYBYTES || ct.length != CRYPTO_CIPHERTEXTBYTES)
        return CE_REJECT;
    if (ss->capacity < CRYPTO_BYTES) return CE_CAPACITY;
    if (ss->data == NULL) return CE_ERROR;
    /* Fixed-length invalid ciphertexts retain upstream's exact implicit
       rejection, including nonzero padding bits. Do not normalize them. */
    if (hqc_kem_decaps(ss->data, sk.data, ct.data)) return CE_ERROR;
    ss->length = CRYPTO_BYTES;
    return CE_OK;
}

int ce_self_test(const ce_config *config) {
    (void)config;
    /* Independent functional receipts are supplied outside this hook. */
    return CE_UNSUPPORTED;
}
