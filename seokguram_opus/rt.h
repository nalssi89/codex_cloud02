// 광선 추적: 8갈래 BVH + AVX2 (삼각형 8개, 상자 8개를 한 번에 검사)
#pragma once
#include "core.h"
#include <immintrin.h>
struct Hit{float t=1e30f,u=0,v=0;uint32_t prim=~0u;int inst=-1;};
struct Ray{V3 o,d;float tmax=1e30f;};
struct B2{V3 lo,hi;int l=-1,r=-1,s=0,n=0;};
struct Builder{vector<V3> lo,hi,c;vector<uint32_t> id;vector<B2> nd;int leaf=8;std::mutex mu;
  static float area(V3 a,V3 b){V3 d=b-a;return d.x*d.y+d.y*d.z+d.z*d.x;}
  void rec(vector<B2>&N,int k,int depth,vector<int>*defer,int lim){B2 b=N[k];int s=b.s,n=b.n;V3 a(1e30f),z(-1e30f),ca(1e30f),cz(-1e30f);for(int i=s;i<s+n;i++){uint32_t q=id[i];a=vmin(a,lo[q]);z=vmax(z,hi[q]);ca=vmin(ca,c[q]);cz=vmax(cz,c[q]);}N[k].lo=a;N[k].hi=z;if(n<=leaf)return;if(defer&&n<=lim){defer->push_back(k);return;}
    const int BN=16;float best=1e30f;int bax=-1,bs=0;for(int ax=0;ax<3;ax++){float e=cz[ax]-ca[ax];if(e<1e-12f)continue;V3 bl[BN],bh[BN];int cn[BN]={0};for(int i=0;i<BN;i++){bl[i]=V3(1e30f);bh[i]=V3(-1e30f);}float sc=BN*.9999f/e;int step=1;for(int i=s;i<s+n;i+=step){uint32_t q=id[i];int j=(c[q][ax]-ca[ax])*sc;cn[j]++;bl[j]=vmin(bl[j],lo[q]);bh[j]=vmax(bh[j],hi[q]);}
      float ra[BN];int rn=0;V3 l(1e30f),h(-1e30f);for(int i=BN-1;i>0;i--){l=vmin(l,bl[i]);h=vmax(h,bh[i]);rn+=cn[i];ra[i]=rn?area(l,h)*rn:0;}l=V3(1e30f);h=V3(-1e30f);int ln=0;for(int i=1;i<BN;i++){l=vmin(l,bl[i-1]);h=vmax(h,bh[i-1]);ln+=cn[i-1];if(!ln||ln==n)continue;float q=area(l,h)*ln+ra[i];if(q<best){best=q;bax=ax;bs=i;}}}
    int m;if(bax<0)m=s+n/2;else{float sc=BN*.9999f/(cz[bax]-ca[bax]);m=std::partition(id.begin()+s,id.begin()+s+n,[&](uint32_t q){return int((c[q][bax]-ca[bax])*sc)<bs;})-id.begin();if(m==s||m==s+n)m=s+n/2;}
    B2 L,R;L.s=s;L.n=m-s;R.s=m;R.n=s+n-m;int li=N.size();N.push_back(L);N.push_back(R);N[k].l=li;N[k].r=li+1;rec(N,li,depth+1,defer,lim);rec(N,li+1,depth+1,defer,lim);}
  void build(){int n=lo.size();c.resize(n);id.resize(n);for(int i=0;i<n;i++){id[i]=i;c[i]=(lo[i]+hi[i])*.5f;}nd.clear();nd.reserve(n/2+16);B2 r;r.n=n;nd.push_back(r);if(n<20000){rec(nd,0,0,nullptr,0);return;}
    vector<int> df;rec(nd,0,0,&df,n/24+1);vector<vector<B2>> sub(df.size());pfor(df.size(),1,[&](int a,int b){for(int i=a;i<b;i++){sub[i].push_back(nd[df[i]]);sub[i].reserve(nd[df[i]].n/2+8);rec(sub[i],0,0,nullptr,0);}});
    for(size_t i=0;i<df.size();i++){int off=(int)nd.size()-1;auto&S=sub[i];for(size_t j=0;j<S.size();j++){if(S[j].l>=0){S[j].l+=off;S[j].r+=off;}}nd[df[i]]=S[0];nd.insert(nd.end(),S.begin()+1,S.end());}} };
struct alignas(32) Node8{float b[6][8];uint32_t ch[8];};                        // ch: 상위 비트=잎
struct alignas(32) Tri8{float v0[3][8],e1[3][8],e2[3][8];uint32_t id[8];};
struct Bvh{vector<Node8> n;vector<Tri8> t;vector<uint32_t> leafId;V3 lo,hi;
  template<class L> uint32_t collapse(const vector<B2>&B,int k,L&&mk){int c[8],m=1;c[0]=k;for(;;){int bi=-1;float ba=-1;for(int i=0;i<m;i++)if(B[c[i]].l>=0){float a=Builder::area(B[c[i]].lo,B[c[i]].hi);if(a>ba){ba=a;bi=i;}}if(bi<0||m==8)break;int q=c[bi];c[bi]=B[q].l;c[m++]=B[q].r;}
    uint32_t me=n.size();n.emplace_back();Node8 nd;for(int i=0;i<8;i++){for(int a=0;a<3;a++){nd.b[a][i]=i<m?B[c[i]].lo[a]:1e30f;nd.b[a+3][i]=i<m?B[c[i]].hi[a]:-1e30f;}nd.ch[i]=~0u;}for(int i=0;i<m;i++)nd.ch[i]=B[c[i]].l<0?(0x80000000u|mk(B[c[i]])):collapse(B,c[i],mk);n[me]=nd;return me;}
  void build(const Mesh&m){Builder b;int N=m.f.size()/3;b.lo.resize(N);b.hi.resize(N);for(int i=0;i<N;i++){V3 a=m.p[m.f[3*i]],c=m.p[m.f[3*i+1]],d=m.p[m.f[3*i+2]];b.lo[i]=vmin(a,vmin(c,d));b.hi[i]=vmax(a,vmax(c,d));}b.build();n.clear();t.clear();n.reserve(b.nd.size()/4+4);t.reserve(b.nd.size()/2+4);
    collapse(b.nd,0,[&](const B2&q)->uint32_t{Tri8 T;memset(&T,0,sizeof T);for(int k=0;k<8;k++)T.id[k]=~0u;for(int k=0;k<q.n;k++){uint32_t i=b.id[q.s+k];V3 a=m.p[m.f[3*i]],e=m.p[m.f[3*i+1]]-a,g=m.p[m.f[3*i+2]]-a;for(int x=0;x<3;x++){T.v0[x][k]=a[x];T.e1[x][k]=e[x];T.e2[x][k]=g[x];}T.id[k]=i;}t.push_back(T);return t.size()-1;});lo=b.nd[0].lo;hi=b.nd[0].hi;}
  void buildBoxes(const vector<V3>&L,const vector<V3>&H){Builder b;b.leaf=1;b.lo=L;b.hi=H;b.build();n.clear();leafId.clear();collapse(b.nd,0,[&](const B2&q)->uint32_t{leafId.push_back(b.id[q.s]);return leafId.size()-1;});}
  template<bool ANY,class F> bool walk(const Ray&r,float&tm,F&&leaf)const{V3 inv(1/(std::fabs(r.d.x)<1e-12f?1e-12f:r.d.x),1/(std::fabs(r.d.y)<1e-12f?1e-12f:r.d.y),1/(std::fabs(r.d.z)<1e-12f?1e-12f:r.d.z));__m256 ox=_mm256_set1_ps(r.o.x),oy=_mm256_set1_ps(r.o.y),oz=_mm256_set1_ps(r.o.z),ix=_mm256_set1_ps(inv.x),iy=_mm256_set1_ps(inv.y),iz=_mm256_set1_ps(inv.z);int sx=inv.x<0,sy=inv.y<0,sz=inv.z<0;
    struct S{uint32_t c;float t;}st[192];int sp=0;st[sp++]={0,0};bool any=false;while(sp){S e=st[--sp];if(e.t>tm)continue;if(e.c&0x80000000u){if(leaf(e.c&0x7fffffffu,tm)){any=true;if(ANY)return true;}continue;}const Node8&k=n[e.c];
      __m256 t0=_mm256_max_ps(_mm256_max_ps(_mm256_mul_ps(_mm256_sub_ps(_mm256_load_ps(k.b[sx?3:0]),ox),ix),_mm256_mul_ps(_mm256_sub_ps(_mm256_load_ps(k.b[sy?4:1]),oy),iy)),_mm256_max_ps(_mm256_mul_ps(_mm256_sub_ps(_mm256_load_ps(k.b[sz?5:2]),oz),iz),_mm256_setzero_ps()));
      __m256 t1=_mm256_min_ps(_mm256_min_ps(_mm256_mul_ps(_mm256_sub_ps(_mm256_load_ps(k.b[sx?0:3]),ox),ix),_mm256_mul_ps(_mm256_sub_ps(_mm256_load_ps(k.b[sy?1:4]),oy),iy)),_mm256_min_ps(_mm256_mul_ps(_mm256_sub_ps(_mm256_load_ps(k.b[sz?2:5]),oz),iz),_mm256_set1_ps(tm)));
      int mk=_mm256_movemask_ps(_mm256_cmp_ps(t0,_mm256_mul_ps(t1,_mm256_set1_ps(1.0000005f)),_CMP_LE_OQ));if(!mk)continue;alignas(32) float d[8];_mm256_store_ps(d,t0);int b0=sp;while(mk){int i=__builtin_ctz(mk);mk&=mk-1;if(k.ch[i]==~0u)continue;S s{k.ch[i],d[i]};int j=sp++;while(j>b0&&st[j-1].t<s.t){st[j]=st[j-1];j--;}st[j]=s;}}
    return any;}
  bool tri(const Ray&r,uint32_t L,float&tm,Hit*h)const{const Tri8&T=t[L];auto S=[](float v){return _mm256_set1_ps(v);};__m256 dx=S(r.d.x),dy=S(r.d.y),dz=S(r.d.z);auto l=[](const float*p){return _mm256_load_ps(p);};__m256 ax=l(T.e1[0]),ay=l(T.e1[1]),az=l(T.e1[2]),bx=l(T.e2[0]),by=l(T.e2[1]),bz=l(T.e2[2]);
    __m256 px=_mm256_fmsub_ps(dy,bz,_mm256_mul_ps(dz,by)),py=_mm256_fmsub_ps(dz,bx,_mm256_mul_ps(dx,bz)),pz=_mm256_fmsub_ps(dx,by,_mm256_mul_ps(dy,bx));__m256 det=_mm256_fmadd_ps(ax,px,_mm256_fmadd_ps(ay,py,_mm256_mul_ps(az,pz)));__m256 id=_mm256_div_ps(S(1),det);
    __m256 tx=_mm256_sub_ps(S(r.o.x),l(T.v0[0])),ty=_mm256_sub_ps(S(r.o.y),l(T.v0[1])),tz=_mm256_sub_ps(S(r.o.z),l(T.v0[2]));__m256 u=_mm256_mul_ps(_mm256_fmadd_ps(tx,px,_mm256_fmadd_ps(ty,py,_mm256_mul_ps(tz,pz))),id);
    __m256 qx=_mm256_fmsub_ps(ty,az,_mm256_mul_ps(tz,ay)),qy=_mm256_fmsub_ps(tz,ax,_mm256_mul_ps(tx,az)),qz=_mm256_fmsub_ps(tx,ay,_mm256_mul_ps(ty,ax));__m256 v=_mm256_mul_ps(_mm256_fmadd_ps(dx,qx,_mm256_fmadd_ps(dy,qy,_mm256_mul_ps(dz,qz))),id),tt=_mm256_mul_ps(_mm256_fmadd_ps(bx,qx,_mm256_fmadd_ps(by,qy,_mm256_mul_ps(bz,qz))),id);
    __m256 z=S(-1e-6f);__m256 m=_mm256_and_ps(_mm256_and_ps(_mm256_cmp_ps(u,z,_CMP_GE_OQ),_mm256_cmp_ps(v,z,_CMP_GE_OQ)),_mm256_and_ps(_mm256_cmp_ps(_mm256_add_ps(u,v),S(1.000001f),_CMP_LE_OQ),_mm256_and_ps(_mm256_cmp_ps(tt,S(1e-5f),_CMP_GT_OQ),_mm256_cmp_ps(tt,S(tm),_CMP_LT_OQ))));int k=_mm256_movemask_ps(m);if(!k)return false;if(!h)return true;
    alignas(32) float a[8],U[8],W[8];_mm256_store_ps(a,tt);_mm256_store_ps(U,u);_mm256_store_ps(W,v);bool ok=false;while(k){int i=__builtin_ctz(k);k&=k-1;if(a[i]<tm&&T.id[i]!=~0u){tm=a[i];h->t=a[i];h->u=U[i];h->v=W[i];h->prim=T.id[i];ok=true;}}return ok;}
  bool hit(const Ray&r,Hit&h)const{float tm=h.t;return walk<false>(r,tm,[&](uint32_t L,float&q){return tri(r,L,q,&h);});}
  bool occ(const Ray&r)const{float tm=r.tmax;return walk<true>(r,tm,[&](uint32_t L,float&q){return tri(r,L,q,nullptr);});} };
struct Object{const Mesh*m;const Bvh*b;};
struct Inst{int obj;M34 x;float alpha=1;};
struct Scene{vector<Object> ob;vector<Inst> in;Bvh top;
  void commit(){vector<V3> L,H;for(auto&i:in){V3 a(1e30f),b(-1e30f);const Bvh&q=*ob[i.obj].b;for(int k=0;k<8;k++){V3 p=i.x.pt({k&1?q.lo.x:q.hi.x,k&2?q.lo.y:q.hi.y,k&4?q.lo.z:q.hi.z});a=vmin(a,p);b=vmax(b,p);}L.push_back(a);H.push_back(b);}top.buildBoxes(L,H);}
  bool hit(const Ray&r,Hit&h)const{float tm=h.t;return top.walk<false>(r,tm,[&](uint32_t L,float&q){int i=top.leafId[L];Ray s;s.o=in[i].x.ipt(r.o);s.d=in[i].x.idir(r.d);h.t=q;if(ob[in[i].obj].b->hit(s,h)){q=h.t;h.inst=i;return true;}return false;});}
  bool occ(const Ray&r)const{float tm=r.tmax;return top.walk<true>(r,tm,[&](uint32_t L,float&){int i=top.leafId[L];Ray s;s.o=in[i].x.ipt(r.o);s.d=in[i].x.idir(r.d);s.tmax=r.tmax;return ob[in[i].obj].b->occ(s);});} };
