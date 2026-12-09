/* MR39 linearized Welch-Berlekamp decoder over GF(2)[X]/(X^39+X^4+1). */
#include "mr39_gabidulin.h"
#include <string.h>

static mr_field multiply(mr_field a, mr_field b) {
    mr_field product = 0;
    while (b) {
        if (b & 1) product ^= a;
        b >>= 1;
        a <<= 1;
        if (a >> MR_LENGTH) a ^= (UINT64_C(1) << MR_LENGTH) | 0x11;
    }
    return product;
}

static mr_field frobenius(mr_field x, unsigned n) {
    while (n--) x = multiply(x, x);
    return x;
}

static mr_field inverse(mr_field x) {
    /* x^(2^39 - 2) for nonzero x. */
    mr_field y = x;
    for (unsigned i = 1; i < MR_LENGTH - 1; ++i) y = multiply(multiply(y, y), x);
    return multiply(y, y);
}

mr_field mr_evaluate(const mr_field coefficients[MR_DIMENSION], mr_field x) {
    mr_field y = 0;
    for (unsigned i = 0; i < MR_DIMENSION; ++i) {
        y ^= multiply(coefficients[i], x);
        x = multiply(x, x);
    }
    return y;
}

/* Choose the first available pivot and leave free coefficients at zero. */
static int interpolate(const mr_field received[MR_LENGTH], mr_field solution[MR_LENGTH]) {
    mr_field eq[MR_LENGTH][MR_LENGTH + 1];
    unsigned pivots[MR_LENGTH], rank = 0;
    for (unsigned i = 0; i < MR_LENGTH; ++i) {
        mr_field g = UINT64_C(1) << i, y = received[i];
        for (unsigned j = 0; j < MR_DIMENSION + MR_RADIUS; ++j) {
            eq[i][j] = g;
            g = multiply(g, g);
        }
        for (unsigned j = MR_DIMENSION + MR_RADIUS; j <= MR_LENGTH; ++j) {
            eq[i][j] = y;
            y = multiply(y, y);
        }
    }
    for (unsigned col = 0; col < MR_LENGTH; ++col) {
        unsigned pivot = rank;
        while (pivot < MR_LENGTH && !eq[pivot][col]) ++pivot;
        if (pivot == MR_LENGTH) continue;
        mr_field scale = inverse(eq[pivot][col]);
        for (unsigned j = col; j <= MR_LENGTH; ++j) {
            mr_field v = eq[pivot][j];
            eq[pivot][j] = eq[rank][j];
            eq[rank][j] = multiply(v, scale);
        }
        for (unsigned i = 0; i < MR_LENGTH; ++i) {
            if (i == rank || !eq[i][col]) continue;
            scale = eq[i][col];
            for (unsigned j = col; j <= MR_LENGTH; ++j) eq[i][j] ^= multiply(scale, eq[rank][j]);
        }
        pivots[rank++] = col;
    }
    for (unsigned i = rank; i < MR_LENGTH; ++i) if (eq[i][MR_LENGTH]) return 0;
    for (unsigned i = 0; i < rank; ++i) solution[pivots[i]] = eq[i][MR_LENGTH];
    return 1;
}

int mr_decode(const mr_field received[MR_LENGTH], mr_field message[MR_DIMENSION]) {
    mr_field solution[MR_LENGTH] = {0};
    if (!interpolate(received, solution)) return 0;
    mr_field *q = solution, *lambda = solution + MR_DIMENSION + MR_RADIUS;
    for (int i = MR_DIMENSION - 1; i >= 0; --i) {
        mr_field c = frobenius(q[i + MR_RADIUS], MR_LENGTH - MR_RADIUS);
        message[i] = c;
        for (unsigned j = 0; j < MR_RADIUS; ++j) {
            q[i + j] ^= multiply(lambda[j], c);
            c = multiply(c, c);
        }
        q[i + MR_RADIUS] ^= c; /* lambda is monic */
    }
    for (unsigned i = 0; i < MR_DIMENSION + MR_RADIUS; ++i) if (q[i]) return 0;

    mr_field pivots[MR_LENGTH] = {0};
    unsigned rank = 0;
    for (unsigned i = 0; i < MR_LENGTH; ++i) {
        mr_field error = received[i] ^ mr_evaluate(message, UINT64_C(1) << i);
        for (int j = MR_LENGTH - 1; j >= 0 && error; --j) {
            if (!((error >> j) & 1)) continue;
            if (pivots[j]) error ^= pivots[j];
            else {
                pivots[j] = error;
                if (++rank > MR_RADIUS) return 0;
                break;
            }
        }
    }
    return 1;
}
