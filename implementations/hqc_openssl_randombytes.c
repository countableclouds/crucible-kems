/* The production entropy provider is separate from deterministic test drivers.
 * It is part of the implementation source inventory and executes inside the
 * operation requesting randomness. OpenSSL's system-seeded DRBG is used. */
#include <stddef.h>
#include <stdint.h>
#include <openssl/rand.h>

int randombytes(uint8_t *out, size_t size) {
    return RAND_bytes_ex(NULL, out, size, 0) == 1 ? 0 : -1;
}
