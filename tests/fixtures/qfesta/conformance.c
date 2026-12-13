/* Exercise the ordinary KEM interface using disposable local exchanges.
 * No key data leaves the test process. */
#include "ce_kem.h"
#include <assert.h>
#include <stdint.h>

static void exchange(const char *scale, size_t pl, size_t sl, size_t cl) {
    uint8_t pub[255], secret[661], ciphertext[503], a[49], b[49], other[49];
    ce_buffer pk={pub,sizeof(pub),0}, sk={secret,sizeof(secret),0};
    ce_buffer ct={ciphertext,sizeof(ciphertext),0};
    ce_buffer first={a,sizeof(a),0}, second={b,sizeof(b),0};
    ce_parameter p={"scale","integer",scale};
    ce_config cfg={"fixture",&p,1,{pl,sl,cl,49}};
    void *state=NULL;
    cfg.capacities[0]--;
    assert(ce_open(&cfg,&state)==CE_CAPACITY && !state);
    cfg.capacities[0]++;
    assert(ce_open(&cfg,&state)==CE_OK && state);
    pk.capacity=pl-1;
    assert(ce_keygen(state,&pk,&sk)==CE_CAPACITY && !pk.length && !sk.length);
    pk.capacity=pl;
    assert(ce_keygen(state,&pk,&sk)==CE_OK && pk.length==pl && sk.length==sl);
    ce_input P={pub,pl}, S={secret,sl}, C={ciphertext,cl};
    assert(!memcmp(secret+sl-pl,pub,pl));
    assert(ce_encapsulate(state,P,&ct,&first)==CE_OK && first.length==49 && ct.length==cl);
    assert(ce_decapsulate(state,S,C,&second)==CE_OK && second.length==49 && !memcmp(a,b,49));

    /* A ciphertext that has the wrong envelope has one stable, separate key. */
    C.length--;
    assert(ce_decapsulate(state,S,C,&second)==CE_OK && second.length==49 && memcmp(a,b,49));
    memcpy(other,b,49);
    assert(ce_decapsulate(state,S,C,&second)==CE_OK && !memcmp(other,b,49));
    C.length++;
    ciphertext[0]^=1;
    assert(ce_decapsulate(state,S,C,&second)==CE_OK && memcmp(other,b,49) && memcmp(a,b,49));
    ciphertext[0]^=1;
    assert(ce_decapsulate(state,S,C,&second)==CE_OK && !memcmp(a,b,49));
    C.length=503;
    assert(ce_decapsulate(state,S,C,&second)==CE_REJECT && second.length==0);
    C.length=cl;
    secret[4]^=1;
    assert(ce_decapsulate(state,S,C,&second)==CE_REJECT && second.length==0);
    secret[4]^=1;
    assert(ce_decapsulate(state,S,C,&second)==CE_OK && !memcmp(a,b,49));
    pub[5]^=1;
    assert(ce_encapsulate(state,P,&ct,&first)==CE_REJECT && !first.length && !ct.length);
    ce_close(state);
}

int main(void) {
    void *state=NULL;
    ce_parameter p={"scale","integer","19"};
    ce_config cfg={"fixture",&p,1,{0,0,0,0}};
    assert(ce_open(&cfg,&state)==CE_UNSUPPORTED && !state);
    p.value="010";
    assert(ce_open(&cfg,&state)==CE_UNSUPPORTED && !state);
    exchange("10",35,133,62);
    exchange("128",255,661,502);
    return 0;
}
