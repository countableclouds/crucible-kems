/* Test-only: the upstream single-KAT coin sequence through the real adapter.
 * Keep the reference KAT in a separate process: both cores export the same names.
 * This harness implements no cryptographic primitive.
 */
#include "ce_kem.h"
#include "construction.h"
#include <oqs/oqs.h>
#include <oqs/rand_nist.h>
#include "test_helpers.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv) {
    if (argc != 2) return 64;
    const ce_config config = {EXPECTED_CONFIGURATION, NULL, 0,
                              {PK_BYTES, SK_BYTES, CT_BYTES, 32}};
    ce_buffer pk = {calloc(PK_BYTES, 1), PK_BYTES, 0};
    ce_buffer sk = {calloc(SK_BYTES, 1), SK_BYTES, 0};
    ce_buffer ct = {calloc(CT_BYTES, 1), CT_BYTES, 0};
    unsigned char secret[32] = {0}, recovered[32] = {0};
    unsigned char entropy[48], seed[48];
    ce_buffer ss = {secret, sizeof secret, 0};
    ce_buffer got = {recovered, sizeof recovered, 0};
    void *state = NULL;
    if (!pk.data || !sk.data || !ct.data) return 70;
    if (ce_open(&config, &state) != CE_OK) return 71;
    /* ce_open selects system randomness. Override it only in this test process. */
    for (size_t i = 0; i < sizeof entropy; ++i) entropy[i] = (unsigned char)i;
    /* Upstream selects SHAKE for HQC and AES-CTR-DRBG for McEliece. */
    OQS_KAT_PRNG *prng = OQS_KAT_PRNG_new(argv[1]);
    if (!prng) return 76;
    OQS_KAT_PRNG_seed(prng, entropy, NULL);
    OQS_randombytes(seed, sizeof seed);
    OQS_KAT_PRNG_seed(prng, seed, NULL);
    if (ce_keygen(state, &pk, &sk) != CE_OK ||
        pk.length != PK_BYTES || sk.length != SK_BYTES) return 72;
    if (ce_encapsulate(state, (ce_input){pk.data, pk.length}, &ct, &ss) != CE_OK ||
        ct.length != CT_BYTES || ss.length != 32) return 73;
    if (ce_decapsulate(state, (ce_input){sk.data, sk.length},
                      (ce_input){ct.data, ct.length}, &got) != CE_OK ||
        got.length != 32 || memcmp(secret, recovered, 32)) return 74;
    if (fwrite(pk.data, 1, pk.length, stdout) != pk.length ||
        fwrite(sk.data, 1, sk.length, stdout) != sk.length ||
        fwrite(ct.data, 1, ct.length, stdout) != ct.length ||
        fwrite(secret, 1, sizeof secret, stdout) != sizeof secret || fflush(stdout)) return 75;
    OQS_MEM_secure_free(sk.data, sk.capacity);
    OQS_MEM_cleanse(secret, sizeof secret);
    OQS_MEM_cleanse(recovered, sizeof recovered);
    free(pk.data); free(ct.data); OQS_KAT_PRNG_free(prng); ce_close(state);
    return 0;
}
