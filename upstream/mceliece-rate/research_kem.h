#ifndef CRUCIBLE_MCELIECE_RESEARCH_KEM_H
#define CRUCIBLE_MCELIECE_RESEARCH_KEM_H
#include <stddef.h>
#include <stdint.h>
#include "params.h"
#define MC_PK_BYTES (PK_NROWS * PK_ROW_BYTES)
#define MC_SK_BYTES (40 + IRR_BYTES + COND_BYTES + SYS_N / 8)
#define MC_CT_BYTES SYND_BYTES
#define MC_SS_BYTES 32
#define MC_MAX_ATTEMPTS 256
typedef int (*mc_random_fn)(void *, unsigned char *, size_t);
int mc_shake(unsigned char *, size_t, const unsigned char *, size_t);
int mc_keypair_seed(unsigned char *, unsigned char *, const unsigned char[32], unsigned, unsigned *);
int mc_encaps(unsigned char *, unsigned char *, const unsigned char *, mc_random_fn, void *, unsigned);
int mc_decaps(unsigned char *, const unsigned char *, const unsigned char *);
#endif
