/* General-width Benes application in the specification's layer order.
 * The unchanged upstream canonical control-bit generator supplies the bits.
 * This portable array form deliberately makes no vectorized speed claim. */
#include "benes.h"
#include "params.h"
#include "util.h"
#include <openssl/crypto.h>

static void layer(gf *values, const unsigned char *bits, unsigned log_stride) {
    unsigned stride = 1U << log_stride, index = 0;
    for (unsigned i = 0; i < (1U << GFBITS); i += 2 * stride) {
        for (unsigned j = 0; j < stride; ++j, ++index) {
            gf mask = (gf)(0U - ((bits[index / 8] >> (index % 8)) & 1U));
            gf delta = (values[i + j] ^ values[i + j + stride]) & mask;
            values[i + j] ^= delta;
            values[i + j + stride] ^= delta;
        }
    }
}

void support_gen(gf *support, const unsigned char *control) {
    gf values[1 << GFBITS];
    for (unsigned i = 0; i < (1U << GFBITS); ++i) values[i] = bitrev((gf)i);
    for (int s = 0; s < GFBITS; ++s) {
        layer(values, control, (unsigned)s);
        control += (1U << GFBITS) / 16;
    }
    for (int s = GFBITS - 2; s >= 0; --s) {
        layer(values, control, (unsigned)s);
        control += (1U << GFBITS) / 16;
    }
    for (int i = 0; i < SYS_N; ++i) support[i] = values[i];
    OPENSSL_cleanse(values, sizeof values);
}
