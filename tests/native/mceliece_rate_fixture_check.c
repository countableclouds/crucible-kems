/* Deterministic conformance fixture only. Never linked into a measured worker. */
#include "research_kem.h"
#include "benes.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct stream { unsigned char label[128]; size_t length, offset; };
static int random_stream(void *context, unsigned char *out, size_t length) {
    struct stream *stream = context;
    if (stream->offset + length > 1024 * 1024) return -1;
    unsigned char *prefix = malloc(stream->offset + length);
    if (!prefix) return -1;
    int result = mc_shake(prefix, stream->offset + length, stream->label, stream->length);
    if (!result) { memcpy(out, prefix + stream->offset, length); stream->offset += length; }
    free(prefix);
    return result;
}
static int unavailable(void *context, unsigned char *out, size_t length) {
    (void)context; (void)out; (void)length;
    return -1;
}
static int emit(const void *data, size_t length) { return fwrite(data, 1, length, stdout) == length ? 0 : -1; }

int main(void) {
    unsigned char *pk = calloc(MC_PK_BYTES, 1), *sk = calloc(MC_SK_BYTES, 1);
    unsigned char ct[SYND_BYTES], secret[32], recovered[32], seed[32];
    unsigned char transcripts[3 * (SYND_BYTES + 32)], fallback[1 + SYS_N / 8 + SYND_BYTES] = {0};
    gf support[SYS_N];
    unsigned attempts = 0;
    struct stream stream = {{0}, 0, 0};
    if (!pk || !sk) return 70;
    int length = snprintf((char *)stream.label, sizeof stream.label,
                          "Crucible offline McEliece rate-path fixture v1|m%d-n%d-t%d", GFBITS, SYS_N, SYS_T);
    if (length < 0 || (size_t)length + 2 >= sizeof stream.label) return 71;
    stream.length = (size_t)length;
    if (mc_shake(seed, 32, stream.label, stream.length) ||
        mc_keypair_seed(pk, sk, seed, 256, &attempts)) return 72;
    for (int index = 0; index < 3; ++index) {
        stream.label[length] = '|'; stream.label[length + 1] = (unsigned char)index;
        stream.length = (size_t)length + 2; stream.offset = 0;
        if (mc_encaps(ct, secret, pk, random_stream, &stream, 256) ||
            mc_decaps(recovered, ct, sk) || memcmp(secret, recovered, 32)) return 73 + index;
        memcpy(transcripts + index * (SYND_BYTES + 32), ct, SYND_BYTES);
        memcpy(transcripts + index * (SYND_BYTES + 32) + SYND_BYTES, secret, 32);
    }
    memset(ct, 0, sizeof ct);
    memcpy(fallback + 1, sk + 40 + IRR_BYTES + COND_BYTES, SYS_N / 8);
    if (mc_shake(secret, 32, fallback, sizeof fallback) || mc_decaps(recovered, ct, sk) ||
        memcmp(secret, recovered, 32)) return 76;
    /* Reject noncanonical narrow encodings, rather than repair their padding. */
    if (PK_NROWS % 8) {
        ct[SYND_BYTES - 1] |= 128;
        if (!mc_decaps(recovered, ct, sk)) return 77;
        ct[SYND_BYTES - 1] = 0;
    }
    if (PK_NCOLS % 8) {
        pk[PK_ROW_BYTES - 1] |= 128;
        if (!mc_encaps(ct, recovered, pk, unavailable, NULL, 256)) return 78;
        pk[PK_ROW_BYTES - 1] &= 127;
    }
    if (!mc_encaps(ct, recovered, pk, unavailable, NULL, 256)) return 79;
    support_gen(support, sk + 40 + IRR_BYTES);
    unsigned char header[8] = {'M','C','R','1', (unsigned char)attempts, (unsigned char)(attempts >> 8), 0, 0};
    if (emit(header, sizeof header) || emit(pk, MC_PK_BYTES) || emit(sk, MC_SK_BYTES) ||
        emit(transcripts, sizeof transcripts) || emit(secret, sizeof secret)) return 80;
    for (int i = 0; i < SYS_N; ++i) {
        unsigned char encoded[2] = {(unsigned char)support[i], (unsigned char)(support[i] >> 8)};
        if (emit(encoded, 2)) return 81;
    }
    free(pk); free(sk);
    return ferror(stdout) ? 82 : 0;
}
