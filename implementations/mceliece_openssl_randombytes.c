/* Production provider, kept separate from deterministic functional fixtures. */
#include <stddef.h>
#include <openssl/rand.h>
int mc_randombytes(unsigned char *out, size_t length) {
    return RAND_bytes_ex(NULL, out, length, 0) == 1 ? 0 : -1;
}
