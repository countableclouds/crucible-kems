/* Exercise the prefix boundary deterministically, in a test translation unit only.
 * Real digest operations are checked separately against the specification. */
#include <openssl/evp.h>
#include <stdio.h>
#include <string.h>

static unsigned mode, calls;
static int fake_final(EVP_MD_CTX *ctx, unsigned char *output, size_t len) {
    (void)ctx;
    if (len != ((size_t)768 << calls)) return 0;
    ++calls;
    if (mode == 2 && calls == 2) return 0;
    memset(output, 0xff, len);  /* Each 12-bit candidate exceeds q. */
    if (mode == 0) {
        /* The first 768 bytes yield 255 accepted coefficients.
         * One more comes from the longer prefix. */
        for (unsigned i = 0; i < 255; ++i) {
            output[3*i] = (unsigned char)i;
            output[3*i+1] = 0xf0;
        }
        if (len > 768) {
            output[768] = 255;
            output[769] = 0xf0;
        }
    }
    return 1;
}
#define EVP_DigestFinalXOF fake_final
#include "module_compact_adapter.c"
#undef EVP_DigestFinalXOF

int main(void) {
    for (uint32_t x = 0; x < 2*Q; ++x)
        if (reduce_once(x) != x % Q) return 5;
    for (unsigned n = 8; n <= 256; n *= 2) {
        char text[4];
        snprintf(text, sizeof(text), "%u", n);
        ce_parameter p[] = {{"n", "integer", text}, {"rank", "integer", "2"}};
        ce_config c = {"fixture", p, 2, {3*n + 32, 6*n + 96, 3*n, 32}};
        void *raw = NULL;
        if (ce_open(&c, &raw) != CE_OK) return 1;
        Module *s = raw;
        F v[256], ref[256];
        for (unsigned j = 0; j < n; ++j)
            ref[j] = v[j] = (F)((j % 3 == 0) ? Q-1 : (j % 3 == 1) ? 0 : (j * 173) % Q);
        ntt(s, v, 0);
        ntt(s, v, 1);
        if (memcmp(v, ref, n * sizeof(F))) return 2;
        if (n == 256) {
            unsigned char seed[32] = {0};
            for (mode = 0; mode < 3; ++mode) {
                calls = 0;
                int ok = sample(s, v, seed, 0, 0);
                if (ok != (mode == 0) || calls != (mode == 1 ? 7U : 2U)) return 3;
                if (ok)
                    for (unsigned i = 0; i < n; ++i)
                        if (v[i] != i) return 4;
            }
        }
        ce_close(s);
    }
    return 0;
}
