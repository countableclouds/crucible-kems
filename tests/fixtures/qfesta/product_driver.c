/* Test-only transport for Sage-generated quotient fixtures. */
#include <stdio.h>
#define QFESTA_INSTRUMENT
#include "qfesta_theta.h"

static F input(void) {
    uint8_t s[2*Q_MAX_W];
    for (int j=0; j<2*QD->fw; ++j) {
        unsigned b;
        if (scanf("%2x",&b)!=1) exit(2);
        s[j]=(uint8_t)b;
    }
    return getf(s);
}
static void output(F a) {
    uint8_t s[2*Q_MAX_W];
    putf(s,a);
    for (int j=0; j<2*QD->fw; ++j) printf("%02x",s[j]);
    putchar(' ');
}
int main(void) {
    int scale,n;
    while (scanf("%d%d",&scale,&n)==2) {
        Job run={0};
        for (size_t i=0; i<sizeof(qprofiles)/sizeof(*qprofiles); ++i)
            if (qprofiles[i].scale==scale) run.profile=&qprofiles[i];
        if (!run.profile || n<1 || n>run.profile->e) return 2;
        job=&run;
        Bundle B={0};
        for (int j=0; j<2; ++j) B.A[j]=input();
        for (int i=0; i<4; ++i) for (int j=0; j<2; ++j) {
            int inf;
            if (scanf("%d",&inf)!=1) return 2;
            Point P=infinity();
            if (!inf) {
                P.inf=false;
                P.x=input();
                P.y=input();
            }
            if (!oncurve(B.A[j],P)) return 3;
            B.points[i].v[j]=P;
        }
        if (!quotient_bundle(&B,n)) return 4;
        printf("%u %u %u %u %u %u %u %u ",run.glue,run.interior,run.graph,
               run.separate,run.lastpair,run.shifted,run.single,run.redirect);
        for (int j=0; j<2; ++j) output(B.A[j]);
        for (int i=2; i<4; ++i) for (int j=0; j<2; ++j) {
            Point P=B.points[i].v[j];
            printf("%d ",P.inf);
            if (!P.inf) { output(P.x); output(P.y); }
        }
        puts("");
        fflush(stdout);
        job=NULL;
    }
    return 0;
}
