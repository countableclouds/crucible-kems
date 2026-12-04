/* Functional linkage check for the actual OpenSSL entropy provider. No clocks,
 * measurement samples or deterministic substitute for randombytes. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "ce_kem.h"
#include "construction.h"
#include "hqc-kem.h"
#include "parameters.h"

#define CHECK(x) do { if (!(x)) { \
    fprintf(stderr, "Entropy linkage check failed at line %d: %s\n", __LINE__, #x); return 1; \
} } while (0)

int main(void) {
    uint8_t public_bytes[CRYPTO_PUBLICKEYBYTES], private_bytes[CRYPTO_SECRETKEYBYTES];
    uint8_t ciphertext_bytes[CRYPTO_CIPHERTEXTBYTES], key_bytes[CRYPTO_BYTES], recovered_bytes[CRYPTO_BYTES];
    ce_buffer pk = {public_bytes, sizeof public_bytes, 0};
    ce_buffer sk = {private_bytes, sizeof private_bytes, 0};
    ce_buffer ct = {ciphertext_bytes, sizeof ciphertext_bytes, 0};
    ce_buffer key = {key_bytes, sizeof key_bytes, 0}, recovered = {recovered_bytes, sizeof recovered_bytes, 0};
    ce_config config = {EXPECTED_CONFIGURATION, NULL, 0,
        {CRYPTO_PUBLICKEYBYTES, CRYPTO_SECRETKEYBYTES, CRYPTO_CIPHERTEXTBYTES, CRYPTO_BYTES}};
    void *state = NULL;
    CHECK(ce_open(&config, &state) == CE_OK);
    for (unsigned i = 0; i < 3; ++i) {
        CHECK(ce_keygen(state, &pk, &sk) == CE_OK);
        CHECK(pk.length == sizeof public_bytes && sk.length == sizeof private_bytes);
        CHECK(ce_encapsulate(state, (ce_input){pk.data, pk.length}, &ct, &key) == CE_OK);
        CHECK(ct.length == sizeof ciphertext_bytes && key.length == sizeof key_bytes);
        CHECK(ce_decapsulate(state, (ce_input){sk.data, sk.length},
                            (ce_input){ct.data, ct.length}, &recovered) == CE_OK);
        CHECK(recovered.length == key.length && !memcmp(key.data, recovered.data, key.length));
    }
    ce_close(state);
    puts("{\"fresh_keys\":3,\"honest_exchanges\":3,\"status\":\"passed\"}");
    return 0;
}
