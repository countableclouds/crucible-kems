/* Test-only random tape. Only the conformance binary renames RAND_bytes. */
#include "ce_kem.h"
#include "mr39_gabidulin.h"
#include <openssl/evp.h>
#include <stdio.h>
#include <stdlib.h>

static char label[64];
static uint64_t counter;
static int force_zero;

int mr39_test_random(unsigned char *out, int len) {
    unsigned char le[8];
    for (unsigned i=0; i<8; ++i) le[i] = (unsigned char)(counter >> (8*i));
    ++counter;
    if (force_zero) { memset(out, 0, len); return 1; }
    static const char domain[] = "CRUCIBLE-MR-TEST-v1";
    EVP_MD_CTX *ctx = EVP_MD_CTX_new();
    int ok = ctx && EVP_DigestInit_ex(ctx, EVP_shake256(), NULL) &&
             EVP_DigestUpdate(ctx, domain, sizeof(domain)) &&
             EVP_DigestUpdate(ctx, label, strlen(label)) &&
             EVP_DigestUpdate(ctx, le, sizeof(le)) && EVP_DigestFinalXOF(ctx, out, len);
    EVP_MD_CTX_free(ctx);
    return ok;
}

#define CHECK(c) do { if (!(c)) { fprintf(stderr,"MR39 check failed at line %d\n",__LINE__); exit(1); } } while(0)
static ce_input input(ce_buffer b) { return (ce_input){b.data,b.length}; }

int main(void) {
    const unsigned menu[] = {9,11,14,18,23,30,39,50,64,81};
    const unsigned cap[] = {26,20,15,11,8,6,5,4,3,2};
    EVP_MD_CTX *digest = EVP_MD_CTX_new();
    CHECK(digest && EVP_DigestInit_ex(digest,EVP_sha256(),NULL));
    for (unsigned i=0; i<10; ++i) {
        unsigned m=menu[i], k=3201*m*m/6561, h=m*m-k;
        char text[8]; snprintf(text,sizeof(text),"%u",m);
        ce_parameter param={"m","integer",text};
        ce_config cfg={"mr39",&param,1,{40+(39*h+7)/8,8+(39*k+7)/8,8+(39*(k+39)+7)/8,32}};
        void *state;
        CHECK(ce_open(&cfg,&state)==CE_OK);
        ce_buffer b[5];
        for (unsigned j=0;j<5;++j) {
            size_t n=cfg.capacities[j<4?j:3];
            b[j]=(ce_buffer){calloc(n+1,1),n,0}; CHECK(b[j].data);
        }
        ce_buffer *pk=&b[0], *sk=&b[1], *ct=&b[2], *key=&b[3], *out=&b[4];
        for (unsigned trial=0;trial<2;++trial) {
            snprintf(label,sizeof(label),"MR39-ladder-v1/%u/%u",m,trial);
            counter=0;
            CHECK(ce_keygen(state,pk,sk)==CE_OK);
            for (unsigned j=0;j<2;++j) {
                CHECK(ce_encapsulate(state,input(*pk),ct,key)==CE_OK);
                CHECK(ce_decapsulate(state,input(*sk),input(*ct),out)==CE_OK);
                CHECK(out->length==32 && !memcmp(out->data,key->data,32));
                for (unsigned n=0;n<4;++n) {
                    CHECK(b[n].length==b[n].capacity);
                    CHECK(EVP_DigestUpdate(digest,b[n].data,b[n].length));
                }
            }
        }
        /* Every wrong header, shape or pad bit must fail before using randomness. */
        uint64_t before=counter;
        for (unsigned n=0;n<3;++n) {
            ce_buffer saved=b[n];
            unsigned char head[8], last=saved.data[saved.length-1];
            memcpy(head,saved.data,8);
            unsigned bits=n==0?39*h:n==1?39*k:39*(k+39);
            for (unsigned change=0;change<7;++change) {
                b[n]=saved; memcpy(saved.data,head,8); saved.data[saved.length-1]=last;
                if (change==0) b[n].length--;
                if (change==1) b[n].length++;
                if (change==2) saved.data[0]='?';
                if (change==3) { saved.data[4]=0x39; saved.data[5]=4; } /* alias 1081 */
                if (change==4) { saved.data[4]=1; saved.data[5]=0; } /* raw profile */
                if (change==5) { saved.data[4]=m==81?0xf1:2; saved.data[5]=m==81?3:0; }
                if (change==6) {
                    if (!(bits%8)) continue;
                    saved.data[saved.length-1] |= (unsigned char)(1U<<(bits%8));
                }
                /* Separate output metadata so failed encapsulation cannot alter test inputs. */
                ce_buffer reject_ct=*ct, reject_key=*out;
                int rc=n==0 ? ce_encapsulate(state,input(*pk),&reject_ct,&reject_key)
                            : ce_decapsulate(state,input(*sk),input(*ct),&reject_key);
                CHECK(rc==CE_REJECT && reject_key.length==0 && before==counter);
            }
            b[n]=saved; memcpy(saved.data,head,8); saved.data[saved.length-1]=last;
        }
        force_zero=1; counter=0;
        CHECK(ce_encapsulate(state,input(*pk),ct,key)==CE_ERROR);
        CHECK(counter==cap[i] && !ct->length && !key->length);
        counter=0;
        CHECK(ce_keygen(state,pk,sk)==CE_ERROR);
        CHECK(counter==cap[i]+1 && !pk->length && !sk->length);
        force_zero=0;
        ce_close(state);
        for (unsigned n=0;n<5;++n) free(b[n].data);
    }
    /* Identity on the first 16 basis vectors is an error of exactly rank 16. */
    mr_field word[MR_LENGTH] = {0}, decoded[MR_DIMENSION];
    for (unsigned i = 0; i < MR_RADIUS; ++i) word[i] = UINT64_C(1) << i;
    CHECK(mr_decode(word, decoded));
    for (unsigned i = 0; i < MR_DIMENSION; ++i) CHECK(decoded[i] == 0);
    /* Z^(2^7) differs from every codeword by a map of rank at least 32. */
    mr_field square[MR_DIMENSION] = {0, 1};
    for (unsigned i = 0; i < MR_LENGTH; ++i) {
        word[i] = UINT64_C(1) << i;
        for (unsigned j = 0; j < MR_DIMENSION; ++j) word[i] = mr_evaluate(square, word[i]);
    }
    CHECK(!mr_decode(word, decoded));
    unsigned char result[32]; unsigned len=0;
    CHECK(EVP_DigestFinal_ex(digest,result,&len) && len==32);
    EVP_MD_CTX_free(digest);
    for (unsigned i=0;i<len;++i) printf("%02x",result[i]);
    puts("");
    return 0;
}
