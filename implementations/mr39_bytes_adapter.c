/* Derived from mr39_adapter.c. Variable-time native implementation of the ten seeded MR39 revision 4 profiles. */
#include "ce_kem.h"
#include "mr39_gabidulin.h"
#include <openssl/crypto.h>
#include <openssl/evp.h>
#include <openssl/rand.h>
#include <stdlib.h>

enum { RANK = 4, MAX_M = 81, MAX_K = 3201, MAX_H = 3360 };
#define BYTES(bits) (((bits) + 7) / 8)
typedef struct {
    unsigned m, k, h, id, cap;
    size_t pk, sk, ct;
} Profile;
typedef unsigned char Basis[RANK][BYTES(MAX_M)];

int ce_open(const ce_config *config, void **state) {
    static const struct { const char *label; unsigned m, cap; } menu[] = {
        {"9",9,26}, {"11",11,20}, {"14",14,15}, {"18",18,11}, {"23",23,8},
        {"30",30,6}, {"39",39,5}, {"50",50,4}, {"64",64,3}, {"81",81,2}
    };
    *state = NULL;
    const char *m = ce_param(config, "m");
    if (!m || config->parameter_count != 1) return CE_UNSUPPORTED;
    for (unsigned i = 0; i < sizeof(menu)/sizeof(menu[0]); ++i) {
        if (strcmp(m, menu[i].label)) continue;
        Profile p = {.m = menu[i].m, .cap = menu[i].cap};
        p.k = 3201 * p.m * p.m / 6561;
        p.h = p.m * p.m - p.k;
        p.id = p.m == 81 ? 2 : 1000 + p.m;
        p.pk = 40 + BYTES(MR_LENGTH * p.h);
        p.sk = 8 + BYTES(MR_LENGTH * p.k);
        p.ct = 8 + BYTES(MR_LENGTH * (p.k + MR_LENGTH));
        if (p.pk != config->capacities[0] || p.sk != config->capacities[1] ||
            p.ct != config->capacities[2] || config->capacities[3] != 32) return CE_CAPACITY;
        Profile *result = malloc(sizeof(p));
        if (!result) return CE_ERROR;
        *result = p;
        *state = result;
        return CE_OK;
    }
    return CE_UNSUPPORTED;
}

void ce_close(void *state) { free(state); }
int ce_self_test(const ce_config *config) { (void)config; return CE_UNSUPPORTED; }

static void header(unsigned char out[8], const char kind[4], unsigned id) {
    memcpy(out, kind, 4);
    for (unsigned j = 0; j < 4; ++j) out[4+j] = (unsigned char)(id >> (8*j));
}

static int valid(ce_input in, const char kind[4], unsigned id, size_t size, unsigned bits) {
    unsigned char expected[8];
    header(expected, kind, id);
    return in.data && in.length == size && !memcmp(in.data, expected, 8) &&
           (!(bits % 8) || !(in.data[size-1] >> (bits % 8)));
}

static unsigned bit(const unsigned char *a, unsigned i) { return (a[i/8] >> (i%8)) & 1; }

/* Wire rows abut at bit boundaries. In memory each row starts on a byte boundary. */
static void unpack(unsigned char *out, const unsigned char *in, unsigned offset, unsigned width) {
    unsigned shift = offset % 8;
    in += offset / 8;
    for (unsigned j = 0; j < BYTES(width); ++j) {
        unsigned v = in[j] >> shift;
        if (shift && (j+1)*8 < width+shift) v |= (unsigned)in[j+1] << (8-shift);
        out[j] = (unsigned char)v;
    }
    if (width % 8) out[width/8] &= (1U << (width%8)) - 1;
}

/* Append only width bits, preserving both neighboring fields. Public
 * lengths determine all byte offsets, including the final partial byte. */
static void pack(unsigned char *out, unsigned offset, const unsigned char *in, unsigned width) {
    out += offset / 8;
    unsigned shift = offset % 8;
    unsigned whole = width / 8, rem = width % 8;
    if (shift == 0) {
        for (unsigned j = 0; j < whole; ++j) out[j] |= in[j];
        if (rem) out[whole] |= (unsigned char)(in[whole] & ((1U << rem) - 1));
        return;
    }
    unsigned carry = 0;
    for (unsigned j = 0; j < whole; ++j) {
        unsigned v = (unsigned)in[j] << shift;
        out[j] |= (unsigned char)(carry | v);
        carry = v >> 8;
    }
    if (rem) carry |= ((unsigned)in[whole] & ((1U << rem) - 1)) << shift;
    out[whole] |= (unsigned char)carry;
    if (shift + rem > 8) out[whole+1] |= (unsigned char)(carry >> 8);
}

static mr_field read_field(const unsigned char *data, unsigned offset) {
    mr_field y = 0;
    const unsigned shift = offset % 8;
    data += offset / 8;
    for (unsigned i = 0; i < BYTES(MR_LENGTH + shift); ++i)
        y |= (mr_field)data[i] << (8 * i);
    return (y >> shift) & ((UINT64_C(1) << MR_LENGTH) - 1);
}

static void put_field(unsigned char *out, unsigned offset, mr_field x) {
    const unsigned shift = offset % 8;
    x = (x & ((UINT64_C(1) << MR_LENGTH) - 1)) << shift;
    out += offset / 8;
    for (unsigned i = 0; i < BYTES(MR_LENGTH + shift); ++i)
        out[i] |= (unsigned char)(x >> (8 * i));
}

/* This release uses 39-bit field values. Largest shifted span is 46 bits. */
_Static_assert(MR_LENGTH == 39 && sizeof(mr_field) >= 8, "MR39 field width");

static unsigned dot(const unsigned char *a, const unsigned char *b, size_t n) {
    unsigned acc = 0;
    for (size_t j = 0; j < n; ++j) acc ^= a[j] & b[j];
    return __builtin_parity(acc);
}

static int basis(const Profile *p, Basis out) {
    /* Rank is four, so all vectors in the existing span fit into sixteen slots. */
    unsigned char span[1 << RANK][BYTES(MAX_M)] = {{0}};
    unsigned width = BYTES(p->m);
    for (unsigned i = 0; i < RANK; ++i) {
        unsigned attempts = 0, count = 1U << i;
        for (;;) {
            if (attempts++ == p->cap) return CE_ERROR;
            if (RAND_bytes(out[i], (int)width) != 1) return CE_ERROR;
            if (p->m % 8) out[i][width-1] &= (1U << (p->m%8)) - 1;
            unsigned j = 0;
            while (j < count && memcmp(span[j], out[i], width)) ++j;
            if (j == count) break;
        }
        for (unsigned j = 0; j < count; ++j)
            for (unsigned k = 0; k < width; ++k) span[count+j][k] = span[j][k] ^ out[i][k];
    }
    return CE_OK;
}

static void split_product(const Profile *p, const Basis left, const Basis right,
                          unsigned char *head, unsigned char *tail) {
    unsigned char product[BYTES(MAX_M * MAX_M)] = {0};
    for (unsigned i = 0; i < p->m; ++i) {
        unsigned char row[BYTES(MAX_M)] = {0};
        for (unsigned j = 0; j < RANK; ++j)
            if (bit(left[j], i))
                for (unsigned k = 0; k < BYTES(p->m); ++k) row[k] ^= right[j][k];
        pack(product, i*p->m, row, p->m);
    }
    unpack(head, product, 0, p->k);
    unpack(tail, product, p->k, p->h);
}

static unsigned char *expand(const Profile *p, const unsigned char seed[32]) {
    const char *domain = p->m == 81 ? "CRUCIBLE-MR39-A-v1" : "CRUCIBLE-MR39-A-v2";
    unsigned char id[8];
    header(id, "MRPK", p->id);
    unsigned char *packed = malloc(BYTES(p->k*p->h));
    EVP_MD_CTX *ctx = EVP_MD_CTX_new();
    int ok = packed && ctx && EVP_DigestInit_ex(ctx, EVP_shake256(), NULL) &&
             EVP_DigestUpdate(ctx, domain, strlen(domain)+1) && EVP_DigestUpdate(ctx, id+4, 4) &&
             EVP_DigestUpdate(ctx, seed, 32) && EVP_DigestFinalXOF(ctx, packed, BYTES(p->k*p->h));
    EVP_MD_CTX_free(ctx);
    if (ok && p->h % 8 == 0) return packed;
    unsigned stride = BYTES(p->h);
    unsigned char *rows = ok ? malloc(p->k * stride) : NULL;
    if (rows)
        for (unsigned i = 0; i < p->k; ++i) unpack(rows+i*stride, packed, i*p->h, p->h);
    free(packed);
    return rows;
}

int ce_keygen(void *state, ce_buffer *pk, ce_buffer *sk) {
    const Profile *p = state;
    pk->length = sk->length = 0;
    if (pk->capacity < p->pk || sk->capacity < p->sk) return CE_CAPACITY;
    memset(pk->data, 0, p->pk);
    memset(sk->data, 0, p->sk);
    if (RAND_bytes(pk->data+8, 32) != 1) return CE_ERROR;
    unsigned char *a = expand(p, pk->data+8);
    if (!a) return CE_ERROR;
    Basis support, rows;
    int rc = basis(p, support);
    unsigned stride = BYTES(p->h);
    for (unsigned i = 0; i < MR_LENGTH && rc == CE_OK; ++i) {
        rc = basis(p, rows);
        if (rc != CE_OK) break;
        unsigned char s[BYTES(MAX_K)], t[BYTES(MAX_H)];
        split_product(p, support, rows, s, t);
        for (unsigned j = 0; j < p->k; ++j)
            if (bit(s,j))
                for (unsigned k = 0; k < stride; ++k) t[k] ^= a[j*stride+k];
        pack(sk->data+8, i*p->k, s, p->k);
        pack(pk->data+40, i*p->h, t, p->h);
    }
    free(a);
    if (rc != CE_OK) {
        OPENSSL_cleanse(sk->data, p->sk);
        memset(pk->data, 0, p->pk);
        return rc;
    }
    header(pk->data, "MRPK", p->id);
    header(sk->data, "MRSK", p->id);
    pk->length = p->pk;
    sk->length = p->sk;
    return CE_OK;
}

int ce_encapsulate(void *state, ce_input pk, ce_buffer *ct, ce_buffer *key) {
    const Profile *p = state;
    ct->length = key->length = 0;
    if (!valid(pk, "MRPK", p->id, p->pk, MR_LENGTH*p->h)) return CE_REJECT;
    if (ct->capacity < p->ct || key->capacity < 32) return CE_CAPACITY;
    unsigned char *a = expand(p, pk.data+8);
    if (!a) return CE_ERROR;
    unsigned char t[MR_LENGTH][BYTES(MAX_H)], msg[BYTES(MR_LENGTH*MR_DIMENSION)];
    mr_field coefficients[MR_DIMENSION];
    Basis d, columns;
    int rc = basis(p, d);
    if (rc != CE_OK) goto done;
    if (RAND_bytes(msg, sizeof(msg)) != 1) { rc = CE_ERROR; goto done; }
    /* Only the first 273 bits enter the encoder. */
    for (unsigned i = 0; i < MR_DIMENSION; ++i) coefficients[i] = read_field(msg, i*MR_LENGTH);
    for (unsigned i = 0; i < MR_LENGTH; ++i) unpack(t[i], pk.data+40, i*p->h, p->h);
    memset(ct->data, 0, p->ct);
    for (unsigned i = 0; i < MR_LENGTH; ++i) {
        rc = basis(p, columns);
        if (rc != CE_OK) goto done;
        unsigned char u[BYTES(MAX_K)], f1[BYTES(MAX_H)];
        split_product(p, columns, d, u, f1);
        unsigned stride = BYTES(p->h), offset = i*(p->k+MR_LENGTH);
        for (unsigned j = 0; j < p->k; ++j)
            u[j/8] ^= (unsigned char)(dot(f1, a+j*stride, stride) << (j%8));
        mr_field v = mr_evaluate(coefficients, UINT64_C(1) << i);
        for (unsigned j = 0; j < MR_LENGTH; ++j) v ^= (mr_field)dot(f1, t[j], stride) << j;
        pack(ct->data+8, offset, u, p->k);
        put_field(ct->data+8, offset+p->k, v);
    }
    header(ct->data, "MRCT", p->id);
    memcpy(key->data, msg, 32);
    ct->length = p->ct;
    key->length = 32;
done:
    if (rc != CE_OK) memset(ct->data, 0, p->ct);
    OPENSSL_cleanse(msg, sizeof(msg));
    free(a);
    return rc;
}

int ce_decapsulate(void *state, ce_input sk, ce_input ct, ce_buffer *key) {
    const Profile *p = state;
    key->length = 0;
    if (!valid(sk, "MRSK", p->id, p->sk, MR_LENGTH*p->k) ||
        !valid(ct, "MRCT", p->id, p->ct, MR_LENGTH*(p->k+MR_LENGTH))) return CE_REJECT;
    if (key->capacity < 32) return CE_CAPACITY;
    unsigned char s[MR_LENGTH][BYTES(MAX_K)], u[BYTES(MAX_K)];
    mr_field received[MR_LENGTH], message[MR_DIMENSION];
    for (unsigned j = 0; j < MR_LENGTH; ++j) unpack(s[j], sk.data+8, j*p->k, p->k);
    for (unsigned i = 0; i < MR_LENGTH; ++i) {
        unsigned offset = i*(p->k+MR_LENGTH);
        unpack(u, ct.data+8, offset, p->k);
        received[i] = read_field(ct.data+8, offset+p->k);
        for (unsigned j = 0; j < MR_LENGTH; ++j)
            received[i] ^= (mr_field)dot(u, s[j], BYTES(p->k)) << j;
    }
    if (!mr_decode(received, message)) return CE_REJECT;
    unsigned char packed[BYTES(MR_LENGTH*MR_DIMENSION)] = {0};
    for (unsigned i = 0; i < MR_DIMENSION; ++i) put_field(packed, i*MR_LENGTH, message[i]);
    memcpy(key->data, packed, 32);
    OPENSSL_cleanse(packed, sizeof(packed));
    key->length = 32;
    return CE_OK;
}
