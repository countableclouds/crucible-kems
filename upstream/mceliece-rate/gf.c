/* Original generalized polynomial-basis arithmetic for the research family.
 * All loop bounds and reduction coefficients are public parameters. */
#include "gf.h"
#include "params.h"

gf gf_iszero(gf a) { return (gf)(((uint32_t)a - 1U) >> 19); }
gf gf_add(gf a, gf b) { return a ^ b; }

gf gf_mul(gf a, gf b) {
    uint32_t product = 0;
    for (int i = 0; i < GFBITS; ++i) product ^= (uint32_t)a * (b & (1U << i));
    for (int i = 2 * GFBITS - 2; i >= GFBITS; --i)
        product ^= ((uint32_t)FIELD_MODULUS << (i - GFBITS)) & (0U - ((product >> i) & 1U));
    return (gf)product;
}

gf gf_inv(gf a) {
    /* a^(2^m-2), with the upstream zero -> zero convention. */
    gf out = a;
    for (int i = 1; i < GFBITS - 1; ++i) out = gf_mul(gf_mul(out, out), a);
    return gf_mul(out, out);
}

gf gf_frac(gf den, gf num) { return gf_mul(gf_inv(den), num); }

void GF_mul(gf *out, gf *a, gf *b) {
    static const gf extension[SYS_T] = EXTENSION_COEFFICIENTS;
    gf product[2 * SYS_T - 1] = {0};
    for (int i = 0; i < SYS_T; ++i)
        for (int j = 0; j < SYS_T; ++j) product[i + j] ^= gf_mul(a[i], b[j]);
    for (int i = 2 * SYS_T - 2; i >= SYS_T; --i)
        for (int j = 0; j < SYS_T; ++j)
            if (extension[j]) product[i - SYS_T + j] ^= gf_mul(product[i], extension[j]);
    for (int i = 0; i < SYS_T; ++i) out[i] = product[i];
}
