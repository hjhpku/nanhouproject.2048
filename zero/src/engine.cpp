// CPU batched rules. All boards are signed exponents, measured in units of 2.
// One row of C ABI output: A and rotated/sign-flipped B line codes, then
// mass difference, vacancy difference, immediate outcome, live sample flag.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <random>
#include <omp.h>
using namespace std;
namespace {
struct Board { int8_t x[32]; };
struct Enc { int v[28]; };
constexpr int side(int i) {return (i&7)<4?1:-1;}
constexpr int sign(int i){return (i>0)-(i<0);}
template<int D> inline bool slide(const Board &b, Board &out, int s) {
    constexpr int d=D==0?-8:D==1?8:D==2?-1:1;
    out=b;
    unsigned merged=0;
    bool changed=false;
    for(int k=0;k<32;k++) {
        int i=d>0?31-k:k;
        int u=out.x[i];
        if(u*s<=0) continue;
        int j=i;
        for(;;){
            int t=j+d;
            if(unsigned(t)>=32 || (D>=2 && (j>>3)!=(t>>3))) break;
            if(!out.x[t]){
                if(side(t)!=s)break;
                j=t;
            } else {
                if(abs(int(out.x[t]))==abs(u) && !(merged&(1u<<t))){
                    u+=s;
                    j=t;
                    merged|=1u<<j;
                }
                break;
            }
        }
        if(j!=i) {
            changed=true;
            out.x[i]=0;
            out.x[j]=int8_t(u);
        }
    }
    return changed;
}
int generate(const Board &b,int p,int r,Board *kids,int *a) {
    int s=(p&1)?-1:1;
    int n=0;
    if(p<2){
        int home[16],h=0;
        for(int i=0;i<32;i++) if(!b.x[i]){
            if(side(i)==s) home[h++]=i;
            else a[n++]=i;
        }
        if(h) {
            int u=home[s>0?r%h:h-1-r%h],j=n++;
            while(j>0 && a[j-1]>u) {a[j]=a[j-1];j--;}
            a[j]=u;
        }
        for(int i=0;i<n;i++){
            kids[i]=b;
            kids[i].x[a[i]]=int8_t(side(a[i]));
        }
    } else {
        if(slide<0>(b,kids[n],s)) a[n++]=0;
        if(slide<1>(b,kids[n],s)) a[n++]=1;
        if(slide<2>(b,kids[n],s)) a[n++]=2;
        if(slide<3>(b,kids[n],s)) a[n++]=3;
    }
    if(!n){kids[0]=b;a[0]=-1;return 1;}
    return n;
}
template<int S> inline void lines(const Board &b,int *v){
    auto cell=[&](int i){return 10+S*b.x[S==1?i:31-i];};
    for(int r=0;r<4;r++){
        auto lane=[&](int i,int d){return ((cell(i)*21+cell(i+d))*21+cell(i+d+d))*21+cell(i+3*d);};
        v[r]=lane(r*8,1);
        v[4+r]=lane(r,8);
        v[8+r]=lane(r*8+2,1);
    }
}
inline void encode(const Board &b,Enc &e){
    lines<1>(b,e.v);
    lines<-1>(b,e.v+12);
    int count[11]={},mass=0,free=0;
    for(int i=0;i<32;i++){
        int x=b.x[i];
        if(x) {
            int k=abs(x);
            count[k]+=sign(x);
            mass+=sign(x)*(1<<(k-1));
        } else free+=side(i);
    }
    int k=10;while(k && !count[k])k--;
    e.v[24]=mass;e.v[25]=free;e.v[26]=sign(count[k]);e.v[27]=1;
}
}
extern "C" int expand(int n,int threads,int ply,const int *randoms,const Board *boards,
                      const unsigned char *dead,Board *kids,int *actions,int *offset,Enc *features){
    int phase=ply%4;
    // Counts, followed by a packed transfer. No network calls for absorbed boards.
    #pragma omp parallel num_threads(threads) if(threads>1)
    {
        #pragma omp for schedule(static)
        for(int i=0;i<n;i++)
            offset[i+1]=dead[i]>=4?0:generate(boards[i],phase,randoms[i],kids+17*i,actions+17*i);
        #pragma omp single
        {
            offset[0]=0;
            for(int i=0;i<n;i++)offset[i+1]+=offset[i];
        }
        #pragma omp for schedule(static)
        for(int i=0;i<n;i++)
            for(int j=0;j<offset[i+1]-offset[i];j++)encode(kids[17*i+j],features[offset[i]+j]);
    }
    return offset[n];
}
extern "C" void select_moves(int n,int nt,int ply,Board *boards,unsigned char *dead,const Board *kids,
                  const int *actions,const int *offset,const Enc *features,const float *score,
                  const float *noise,float eps,float scale,Enc *history,int *stats) {
    int live=0,decision=0,skip=0,home=0,away=0,explored=0;
    int p=ply%4, s=(p&1)?-1:1;
    #pragma omp parallel for num_threads(nt) if(nt>1) reduction(+:live,decision,skip,home,away,explored)
    for(int i=0;i<n;i++){
        int a=offset[i],num=offset[i+1]-a;
        if(!num){
            history[i]=history[i-n];
            history[i].v[27]=0;
            continue;
        }
        live++;decision+=(num>1);
        int pick=0;
        if(num>1){
            const float *rng=noise+18*i;
            if(rng[17]<eps){pick=min(num-1,int(rng[0]*num));explored++;}
            else{
                float best=-1e30f;
                for(int j=0;j<num;j++){
                    float x=s*score[a+j];
                    if(scale>0) x-=scale*logf(-logf(max(1.e-8f,rng[j])));
                    if(x>best){pick=j;best=x;}
                }
            }
        }
        boards[i]=kids[17*i+pick];
        history[i]=features[a+pick];
        int action=actions[17*i+pick];
        if(action<0){skip++;dead[i]++;}
        else {
            dead[i]=0;
            if(p<2){home+=(side(action)==s);away+=(side(action)!=s);}
        }
        // A skipped placement implies a full board. Four consecutive skips
        // therefore prove absorption under every future public sequence.
        if(dead[i]>=4) dead[i]=4;
    }
    stats[0]=live;stats[1]=decision;stats[2]=skip;
    stats[3]=home;stats[4]=away;stats[5]=explored;
}
extern "C" int team(int nt){
    int used=0;
    #pragma omp parallel num_threads(nt) reduction(+:used)
    {used++;}
    return used;
}
