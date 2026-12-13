// Produce a sparse, reproducible list of candidate norm witnesses.
// This sieve is an optimization only. Check the list with verify_disk.py.
// The verifier derives all weights and tests each pair from scratch.
#include <gmpxx.h>
#include <algorithm>
#include <string>
#include <utility>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <stdexcept>
#include <vector>
using u64 = unsigned long;
using u128 = unsigned __int128;
using Z = mpz_class;
using namespace std;
static_assert(sizeof(unsigned long)==8,"requires a 64-bit GMP target");
struct Sieve {
    int q, start, bit;
    vector<int16_t> roots;
};
static u64 isqrt(u64 x) {
    u64 y = (u64)std::sqrt((double)x);
    while ((y+1)*(y+1)<=x) ++y;
    while (y*y>x) --y;
    return y;
}
// Same deterministic Cornacchia criterion for the remaining odd integer.
// All small odd factors left by the sieve are 1 mod 4.
static bool residual(const Z &m) {
    if (mpz_fdiv_ui(m.get_mpz_t(),4)!=1 || m==1) return false;
    Z u,x,n,e,tmp;
    for (u=2;u<=257;++u)
        if (mpz_jacobi(u.get_mpz_t(),m.get_mpz_t())==-1) break;
    if (u>257) return false;
    e=m>>2;
    mpz_powm(x.get_mpz_t(),u.get_mpz_t(),e.get_mpz_t(),m.get_mpz_t());
    tmp=x*x+1;
    if (!mpz_divisible_p(tmp.get_mpz_t(),m.get_mpz_t())) return false;
    if (2*x>m) x=m-x;
    n=m;
    while (x*x>m) {
        mpz_mod(n.get_mpz_t(),n.get_mpz_t(),x.get_mpz_t());
        n.swap(x);
    }
    tmp=m-x*x;
    return mpz_perfect_square_p(tmp.get_mpz_t());
}
static void encode(u64 v) {
    while (v>=128) {
        if (putchar(128+(v&127))==EOF) throw runtime_error("write");
        v >>= 7;
    }
    if (putchar((int)v)==EOF) throw runtime_error("write");
}
int main(int argc,char **argv) {
    if (argc!=5) return 1;
    const Z p(argv[1]), N=Z(1)<<stoul(argv[2]), r(argv[3]);
    const Z L=4*r*(N-r), high=L/p;
    const unsigned long budget=stoul(argv[4]); // cap pairs per run, checked between rows
    if (p<=8192 || p%4!=3 || r<=0 || r>=N || L%p==0 || high<256 || high>=(Z(1)<<51)) return 2;
    const u64 H=high.get_ui(), R=isqrt(H);
    vector<Sieve> sieves;
    vector<unsigned> small;
    for (int q=3;q<=5000;q+=2) {
        bool prime=true;
        for (int i=3;i*i<=q;i+=2) if (q%i==0) {prime=false;break;}
        if (!prime) continue;
        int bit=-1;
        if (q<=541 && q%4==1) {
            bit=(int)small.size();
            small.push_back(q);
        }
        vector<int16_t> roots(q,-1);
        for (int i=0;i<=q/2;++i) roots[(i*i)%q]=i;
        Z modulus=q, inv;
        if (!mpz_invert(inv.get_mpz_t(),p.get_mpz_t(),modulus.get_mpz_t())) return 3;
        Z start=inv*L%q;
        sieves.push_back({q,(int)start.get_ui(),bit,std::move(roots)});
    }
    if (small.size()>=63) return 4;
    // Enumerate z near the edge first. Every other pair can be omitted
    // from a lower bound. The high mask bit means skip this pair.
    const u64 stop=UINT64_C(1)<<50, skip=UINT64_C(1)<<63;
    u64 mass=0, examined=0, passed=0;
    for (u64 z=R;z>0 && mass<stop && examined<budget;--z) {
        const u64 W=isqrt(H-z*z), last=min(W,z);
        vector<u64> mask(last+1);
        for (const auto &s:sieves) {
            const int q=s.q;
            int idx=s.roots[(s.start+q-(int)(z*z%q))%q];
            if (idx<0) continue;
            u64 flag=(s.bit<0)?skip:(UINT64_C(1)<<s.bit);
            for (u64 j=idx;j<=last;j+=q) mask[j]|=flag;
            if (idx) for (u64 j=q-idx;j<=last;j+=q) mask[j]|=flag;
        }
        Z base=L-p*(z*z), m;
        u64 prev=0;
        for (u64 w=0;w<=last;++w) {
            if (mask[w]&skip) continue;
            m=base-p*(w*w);
            m >>= mpz_scan1(m.get_mpz_t(),0);
            if (mpz_tstbit(m.get_mpz_t(),1)) continue;
            for (u64 flags=mask[w];flags;flags&=flags-1) {
                unsigned q=small[__builtin_ctzll(flags)];
                while (mpz_divisible_ui_p(m.get_mpz_t(),q))
                    mpz_divexact_ui(m.get_mpz_t(),m.get_mpz_t(),q);
            }
            if (!residual(m)) continue;
            ++passed;
            encode(w+1-prev);
            prev=w+1;
            u128 num=(u128(1)<<64) * (w?4:2);
            if ((z+w)&1) num>>=1;
            mass+=(u64)(num/((2*R+1)*(2*W+1)));
            if (z!=w) mass+=(u64)(num/((2*R+1)*(2*isqrt(H-w*w)+1)));
            if (mass>=stop) break;
        }
        encode(0); // end of this z
        examined+=last+1;
        if ((R-z)%64==0 || mass>=stop)
            fprintf(stderr,"outer=%llu scanned=%llu pairs=%llu mass=%.7f%%\n",
                    (unsigned long long)(R-z+1),(unsigned long long)examined,
                    (unsigned long long)passed,100.0*double(mass)/stop);
    }
    if (fflush(stdout)==EOF) return 5;
    return mass>=stop?0:6;
}
