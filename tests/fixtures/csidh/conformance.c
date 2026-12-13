/* Independent-vector consumer. Only the test build redirects RAND_priv_bytes. */
#include "ce_kem.h"
#include <openssl/bn.h>
#include <openssl/evp.h>
#include <stdio.h>
#include <stdlib.h>

#define EXPECT(x) do { if (!(x)) { \
    fprintf(stderr, "n=%d, failed at line %d\n", n, __LINE__); exit(1); \
} } while (0)

static unsigned char tape[32768];
static size_t pos, zeros, forced = 0;
static int n;

int csidh_test_random(unsigned char *out, int bytes) {
    if (bytes <= 0) return 0;
    if (forced && bytes == 1) {
        *out = forced == (size_t)n ? 6 : 5;
        --forced;
        return 1;
    }
    if (zeros && bytes > 1) {
        memset(out, 0, (size_t)bytes);
        --zeros;
        return 1;
    }
    if ((size_t)bytes > sizeof(tape)-pos) return 0;
    memcpy(out, tape+pos, (size_t)bytes);
    pos += (size_t)bytes;
    return 1;
}

static void reset(const char *label) {
    char seed[80];
    int used = snprintf(seed, sizeof(seed), "crucible-csidh-test-v1/%d/%s", n, label);
    EXPECT(used > 0 && (size_t)used < sizeof(seed));
    EVP_MD_CTX *ctx = EVP_MD_CTX_new();
    EXPECT(ctx && EVP_DigestInit_ex(ctx, EVP_shake256(), NULL));
    EXPECT(EVP_DigestUpdate(ctx, seed, (size_t)used));
    EXPECT(EVP_DigestFinalXOF(ctx, tape, sizeof(tape)));
    EVP_MD_CTX_free(ctx);
    pos = zeros = forced = 0;
}

static void transcript(ce_buffer *b) {
    unsigned char digest[32];
    unsigned int size = 0;
    EXPECT(b->length == b->capacity);
    EXPECT(EVP_Digest(b->data, b->length, digest, &size, EVP_sha256(), NULL) && size == 32);
    for (unsigned i = 0; i < size; ++i) printf("%02x", digest[i]);
    putchar('\n');
}

int main(int argc, char **argv) {
    EXPECT(argc == 3);
    n = atoi(argv[1]);
    EXPECT(n >= 11 && n <= 74);
    BIGNUM *prime = NULL;
    EXPECT(BN_hex2bn(&prime, argv[2]) > 0);
    size_t len = (size_t)BN_num_bytes(prime);
    EXPECT(len && len <= 64);
    ce_parameter param = {"n", "integer", argv[1]};
    ce_config cfg = {"fixture", &param, 1, {len, n+len, len, 32}};
    unsigned char a[64], sk[138], b[64], k[32], other[32], tmp[64];
    ce_buffer pub = {a, len, 0}, priv = {sk, n+len, 0}, ciphertext = {b, len, 0};
    ce_buffer alice = {k, 32, 0}, bob = {other, 32, 0};
    ce_input pk = {a,len}, secret = {sk,n+len}, ct = {b,len};
    void *d = NULL;
    EXPECT(ce_open(&cfg, &d) == CE_OK && d);
    reset("keygen");
    EXPECT(ce_keygen(d, &pub, &priv) == CE_OK);
    EXPECT(!memcmp(a, sk+n, len));
    reset("encaps");
    EXPECT(ce_encapsulate(d, pk, &ciphertext, &alice) == CE_OK);
    reset("decaps");
    EXPECT(ce_decapsulate(d, secret, ct, &bob) == CE_OK);
    EXPECT(bob.length == 32 && !memcmp(k, other, 32));
    transcript(&pub); transcript(&priv); transcript(&ciphertext); transcript(&alice);

    /* Decoder and buffer boundaries. Verify the exact refusal, not just failure. */
    ce_input short_ct = {b, len-1};
    EXPECT(ce_decapsulate(d, secret, short_ct, &bob) == CE_REJECT && !bob.length);
    unsigned char keep = sk[0]; sk[0] = 6;
    EXPECT(ce_decapsulate(d, secret, ct, &bob) == CE_REJECT && !bob.length);
    sk[0] = keep;
    ce_buffer small = {other, 31, 1};
    EXPECT(ce_decapsulate(d, secret, ct, &small) == CE_CAPACITY && !small.length);
    EXPECT(ce_encapsulate(d, pk, &ciphertext, &small) == CE_CAPACITY && !ciphertext.length);
    ce_input bad = {tmp, len};
    for (int j = 0; j < 3; ++j) {
        if (j == 1) EXPECT(BN_sub_word(prime, 2));
        if (j == 2) EXPECT(BN_set_word(prime, 2));
        EXPECT(BN_bn2lebinpad(prime, tmp, (int)len) == (int)len);
        EXPECT(ce_decapsulate(d, secret, bad, &bob) == CE_REJECT && !bob.length);
        EXPECT(ce_encapsulate(d, bad, &ciphertext, &alice) == CE_REJECT);
        EXPECT(!alice.length && !ciphertext.length);
    }
    BN_free(prime);

    /* Zero x has no sign. It cannot contribute a validation factor. */
    reset("zeros"); zeros = 64;
    EXPECT(ce_encapsulate(d, pk, &ciphertext, &alice) == CE_ERROR);
    EXPECT(zeros == 0 && pos == 0 && !ciphertext.length && !alice.length);
    reset("sample"); memset(tape, 255, 32);
    EXPECT(ce_keygen(d, &pub, &priv) == CE_ERROR && pos == 32);
    EXPECT(!pub.length && !priv.length);
    reset("failure"); pos = sizeof(tape);
    EXPECT(ce_keygen(d, &pub, &priv) == CE_ERROR);
    EXPECT(!pub.length && !priv.length);

    /* Exactly one positive exponent. Spend the first attempt on zero
     * draws and require the same key from a fresh, bounded second action. */
    reset("retry"); forced = (size_t)n;
    EXPECT(ce_keygen(d, &pub, &priv) == CE_OK);
    memcpy(tmp, a, len);
    const size_t limit = 64*(n+1);
    reset("retry"); forced = (size_t)n; zeros = limit;
    EXPECT(ce_keygen(d, &pub, &priv) == CE_OK);
    EXPECT(!zeros && !forced && !memcmp(tmp, a, len));
    reset("abort"); forced = (size_t)n; zeros = 2*limit;
    EXPECT(ce_keygen(d, &pub, &priv) == CE_ERROR);
    EXPECT(!zeros && !forced && pos == 0 && !pub.length && !priv.length);
    ce_close(d);

    cfg.capacities[1] -= 1;
    EXPECT(ce_open(&cfg, &d) == CE_CAPACITY && !d);
    cfg.capacities[1] += 1;
    param.type = "string";
    EXPECT(ce_open(&cfg, &d) == CE_UNSUPPORTED && !d);
    param.type = "integer";
    const char *invalid[] = {"", "1", "10", "75", "011", "+11", "11.0", "11 ", NULL};
    for (size_t i = 0; i < sizeof(invalid)/sizeof(invalid[0]); ++i) {
        param.value = invalid[i];
        EXPECT(ce_open(&cfg, &d) == CE_UNSUPPORTED && !d);
    }
    return 0;
}
