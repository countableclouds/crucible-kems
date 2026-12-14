/* The same synthetic entropy transcript is consumed by two separately linked
 * executables: unchanged published endpoint source, and the generalized core. */
#include <openssl/evp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#ifdef MC_ORIGINAL_ENDPOINT
#include "operations.h"
#include "params.h"
#define MC_PK_BYTES 261120
#define MC_SK_BYTES 6492
#define MC_CT_BYTES 96
#else
#include "research_kem.h"
#endif

static unsigned round_id, draw;
static void test_shake(unsigned char *out,size_t n,const unsigned char *in,size_t length) {
    EVP_MD_CTX *ctx=EVP_MD_CTX_new();
    if(!ctx || EVP_DigestInit_ex(ctx,EVP_shake256(),NULL)!=1 || EVP_DigestUpdate(ctx,in,length)!=1 ||
        EVP_DigestFinalXOF(ctx,out,n)!=1)abort();
    EVP_MD_CTX_free(ctx);
}
void shake256(unsigned char *out,size_t n,const unsigned char *in,size_t length) {test_shake(out,n,in,length);}
int randombytes(unsigned char *out,size_t n) {
    unsigned char label[16]={'M','C','E','N','D','P','O','I','N','T'};
    label[10]=(unsigned char)round_id;
    unsigned serial=draw++;
    for(int i=0;i<4;++i)label[12+i]=(unsigned char)(serial>>(8*i));
    test_shake(out,n,label,sizeof label);
    return 0;
}
#ifndef MC_ORIGINAL_ENDPOINT
static int random_callback(void *unused,unsigned char *out,size_t n) {(void)unused;return randombytes(out,n);}
#endif
int main(void) {
    unsigned char *pk=malloc(MC_PK_BYTES),*sk=malloc(MC_SK_BYTES),ct[MC_CT_BYTES],ss[32],recovered[32];
    if(!pk||!sk)return 70;
    for(round_id=0;round_id<3;++round_id) {
        draw=0;
#ifdef MC_ORIGINAL_ENDPOINT
        if(crypto_kem_keypair(pk,sk)||crypto_kem_enc(ct,ss,pk)||crypto_kem_dec(recovered,ct,sk))return 71;
#else
        unsigned char seed[32];unsigned attempts;
        if(randombytes(seed,32)||mc_keypair_seed(pk,sk,seed,256,&attempts)||
           mc_encaps(ct,ss,pk,random_callback,NULL,256)||mc_decaps(recovered,ct,sk))return 72;
#endif
        if(memcmp(ss,recovered,32))return 73;
        if(fwrite(pk,1,MC_PK_BYTES,stdout)!=MC_PK_BYTES || fwrite(sk,1,MC_SK_BYTES,stdout)!=MC_SK_BYTES ||
            fwrite(ct,1,MC_CT_BYTES,stdout)!=MC_CT_BYTES || fwrite(ss,1,32,stdout)!=32)return 74;
    }
    free(pk);free(sk);
    return ferror(stdout)?75:0;
}
