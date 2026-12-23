/* Exercise the private serializer directly. This file never enters a KEM build. */
#include "mr39_bytes_adapter.c"
#include <stdio.h>

static unsigned rand_byte(unsigned *s) {
    *s = *s * 1664525U + 1013904223U;
    return *s >> 24;
}

int main(void) {
    unsigned seed = 17;
    for (unsigned shift = 0; shift < 8; ++shift) {
        const unsigned offset = 16 + shift;
        for (unsigned width = 1; width <= MAX_H; ++width) {
            /* Exact-sized buffers let sanitizers catch even one extra access. */
            const unsigned n = BYTES(width), len = BYTES(offset + width);
            unsigned char src[n], before[len], got[len], unpacked[n];
            for (unsigned i = 0; i < n; ++i) src[i] = (unsigned char)rand_byte(&seed);
            for (unsigned i = 0; i < len; ++i) before[i] = (unsigned char)rand_byte(&seed);
            for (unsigned i = 0; i < width; ++i)
                before[(offset+i)/8] &= (unsigned char)~(1U << ((offset+i)%8));
            memcpy(got, before, len);
            pack(got, offset, src, width);
            for (unsigned i = 0; i < width; ++i)
                before[(offset+i)/8] |= (unsigned char)(((src[i/8] >> (i%8)) & 1U) << ((offset+i)%8));
            if (memcmp(got, before, len)) return 1;
            unpack(unpacked, got, offset, width);
            if (width % 8) src[n-1] &= (unsigned char)((1U << (width%8)) - 1);
            if (memcmp(unpacked, src, n)) return 2;
        }
        for (unsigned j = 0; j < 1024; ++j) {
            const unsigned len = BYTES(offset + MR_LENGTH);
            unsigned char before[len], after[len];
            mr_field value = (mr_field)rand_byte(&seed) << 32;
            value |= seed;
            if (j < 2) value = j ? ~(mr_field)0 : 0;
            value &= (UINT64_C(1) << MR_LENGTH) - 1;
            for (unsigned i = 0; i < len; ++i) before[i] = (unsigned char)rand_byte(&seed);
            for (unsigned i = 0; i < MR_LENGTH; ++i)
                before[(offset+i)/8] &= (unsigned char)~(1U << ((offset+i)%8));
            memcpy(after, before, len);
            put_field(after, offset, value);
            for (unsigned i = 0; i < MR_LENGTH; ++i)
                before[(offset+i)/8] |= (unsigned char)(((value >> i) & 1U) << ((offset+i)%8));
            if (memcmp(after, before, len) || read_field(after, offset) != value) return 3;
        }
    }
    puts("26880 widths, 8192 field values");
    return 0;
}
