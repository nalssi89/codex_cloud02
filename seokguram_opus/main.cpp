// 석굴암: 모델 만들기 → 빛 굽기 → 정지화면/영상 렌더링
//   ./seokguram build 부조.bin 모델.bin        ./seokguram still 모델.bin 시각(초) 폭 표본수 out.ppm        ./seokguram movie 모델.bin 첫프레임 끝프레임 폭 표본수 > rgb24
#include "buddha.h"
#include "temple.h"
#include "rt.h"
#include <chrono>
using namespace tmp;
typedef std::chrono::steady_clock clk;static double sec(clk::time_point a){return std::chrono::duration<double>(clk::now()-a).count();}
struct F4{float v[4]={0,0,0,0};};
struct Item{Stone s;vector<float> cav;vector<F4> ind;Bvh b;};
static vector<Item> W;const V3 BO(0,BUDY,PED+.08f);
// ---------------------------------------------------------------- 빛
struct Light{int type;V3 p;float r;V3 c;};                                          // 0: 구, 1: 해(방향), 2: 감실 앞 고리 조명
static inline V3 ball(Rng&g){float z=2*g.f()-1,q=std::sqrt(std::max(0.f,1-z*z)),a=2*PI*g.f();return {q*std::cos(a),q*std::sin(a),z};}
static inline V3 cosDir(V3 n,Rng&g){return norm(n+ball(g)*.999f);}
// 빛 하나가 p에 주는 조도. ref=true면 광원 중심 기준(잡음 없음)
struct Strat{float a,b;V3 ball()const{float z=2*a-1,q=std::sqrt(std::max(0.f,1-z*z));return {q*std::cos(2*PI*b),q*std::sin(2*PI*b),z};}};   // 표본끼리 고르게 퍼진 난수
static inline float lightE(const Light&L,V3 p,V3 n,const Strat*g,V3&d,float&dist){
  if(L.type==1){d=norm(L.p+(g?g->ball()*L.r:V3()));dist=60;return std::max(0.f,dot(n,d));}
  V3 c=L.p;if(L.type==2){float a=std::atan2(p.y,p.x);if(g){float u=g->a*2-1;a+=(u<0?-1:1)*(1-std::sqrt(1-std::fabs(u)))*.85f;}c=V3(L.p.x*std::cos(a),L.p.x*std::sin(a),L.p.z);}
  if(g)c+=g->ball()*L.r;V3 q=c-p;dist=len(q);d=q/dist;return std::max(0.f,dot(n,d))/std::max(dist*dist,.09f);}
static const Light IN[3]={{0,V3(-1.55f,-1.95f,6.35f),.32f,V3(1.f,.92f,.80f)*10.5f},{1,norm(V3(-.17f,-1.f,.235f)),.035f,V3(1.f,.70f,.42f)*.80f},{2,V3(2.45f,0,5.05f),.10f,V3(1.f,.86f,.68f)*.42f}};
static const Light OUT[2]={{1,norm(V3(-.62f,-.55f,.80f)),.045f,V3(1.f,.92f,.80f)*1.30f},{1,norm(V3(.75f,.65f,.38f)),.03f,V3(.55f,.68f,1.f)*.42f}};
static V3 skyIn(V3 d){float t=clampf(d.z,0,1);V3 c=mix(V3(1.05f,.66f,.42f),V3(.30f,.42f,.68f),std::pow(t,.55f));float s=std::max(0.f,dot(d,IN[1].p));return c+V3(1.f,.55f,.25f)*std::pow(s,24.f)*.9f;}
static V3 skyOut(V3 d){return mix(V3(.030f,.033f,.042f),V3(.006f,.008f,.013f),clampf(d.z*1.6f+.35f,0,1));}
// ---------------------------------------------------------------- 돌 재질
static inline float vnd(V3 p,V3&g){int X=(int)std::floor(p.x),Y=(int)std::floor(p.y),Z=(int)std::floor(p.z);float x=p.x-X,y=p.y-Y,z=p.z-Z;auto h=[&](int i,int j,int k){return (hash3(X+i,Y+j,Z+k)&0xffff)*(1.f/65535.f);};float u=x*x*(3-2*x),v=y*y*(3-2*y),w=z*z*(3-2*z),du=6*x*(1-x),dv=6*y*(1-y),dw=6*z*(1-z);
  float a=h(0,0,0),b=h(1,0,0),c=h(0,1,0),d=h(1,1,0),e=h(0,0,1),f=h(1,0,1),i=h(0,1,1),j=h(1,1,1);float k0=a,k1=b-a,k2=c-a,k3=e-a,k4=a-b-c+d,k5=a-c-e+i,k6=a-b-e+f,k7=-a+b+c-d+e-f-i+j;g=V3(du*(k1+k4*v+k6*w+k7*v*w),dv*(k2+k5*w+k4*u+k7*w*u),dw*(k3+k6*u+k5*v+k7*u*v));return k0+k1*u+k2*v+k3*w+k4*u*v+k5*v*w+k6*w*u+k7*u*v*w;}
static void stone(int mat,float seed,V3 p,float cav,float fw,V3&n,V3&alb){
  static const V3 base[6]={{.455f,.435f,.400f},{.525f,.503f,.465f},{.30f,.285f,.262f},{.60f,.576f,.535f},{.75f,.82f,.90f},{.040f,.041f,.046f}};V3 c=base[mat];V3 g1,g2,g3;V3 q=p+V3(seed*37.f,seed*91.f,seed*53.f);
  float a=vnd(q*1.7f,g1);float b=vnd(q*13.f+V3(3,1,7),g1);float tone=1+(seed-.5f)*(mat==0?.20f:mat==2?.22f:.09f)+(a-.5f)*.16f+(b-.5f)*.09f;
  float w1=clampf(1.6f-fw*70.f,0,1),w2=clampf(1.7f-fw*260.f,0,1);float rough=mat==0?1.f:mat==2?.8f:mat==3?.32f:.45f;
  if(mat<4&&w1>0){float m=vnd(q*58.f,g2);n=norm(n-(g2-n*dot(g2,n))*(.26f*rough*w1));tone*=1+(m-.5f)*.10f*w1;}
  if(mat<4&&w2>0){float m=vnd(q*235.f,g3);n=norm(n-(g3-n*dot(g3,n))*(.20f*(.5f+.5f*rough)*w2));tone*=1+w2*((m-.5f)*.22f-(m>.79f?.30f*(m-.79f)/.21f*1.6f:0));}
  if(mat<4){tone*=1-.42f*clampf(cav*1.0f,0,1)+.10f*clampf(-cav,0,1);c=mix(c,c*V3(1.04f,.99f,.91f),clampf(a*1.4f-.4f,0,1));}
  alb=c*std::max(.2f,tone);}
// ---------------------------------------------------------------- 모델 만들기
static void build(const char*rel,const char*out){auto t0=clk::now();tmp::Builder B;B.rel.load(rel);B.floor();B.pedestal();B.rotunda();B.approach();B.niches();B.halo();B.dome();fprintf(stderr,"건축 %zu개 부재 %.1fs\n",B.S.size(),sec(t0));t0=clk::now();
  {Sdf f=bud::full;Mesh m=meshSdf(f,V3(-1.75f,-1.85f,-.16f),V3(1.75f,.85f,2.33f),.0085f);V3 a(-.62f,-.75f,2.30f),b(.62f,.62f,3.65f);m.add(meshSdf(f,a,b,.0031f));m.add(bud::hair());moveM(m,BO);B.put(std::move(m),3,BUDDHA,0,V3(0,0,3.6f));Mesh u=bud::urna();moveM(u,BO);B.put(std::move(u),4,BUDDHA,0,V3(0,0,3.6f));}
  {Mesh g=block({60,60,.3f},.01f,1.5f);moveM(g,V3(0,-3,-.29f));B.put(std::move(g),5,FLOOR,0,V3());}
  fprintf(stderr,"불상 %.1fs\n",sec(t0));t0=clk::now();size_t nv=0,nf=0;for(auto&s:B.S){Item it;it.s=std::move(s);nv+=it.s.m.p.size();nf+=it.s.m.f.size()/3;W.push_back(std::move(it));}
  // 오목한 곳(때가 끼는 곳)
  pfor(W.size(),1,[&](int a,int b){for(int i=a;i<b;i++){auto&m=W[i].s.m;auto&c=W[i].cav;c.assign(m.p.size(),0);vector<float> k(m.p.size(),0);for(size_t j=0;j<m.f.size();j+=3)for(int q=0;q<3;q++){uint32_t u=m.f[j+q],v=m.f[j+(q+1)%3];V3 e=m.p[v]-m.p[u];float l=len(e);if(l<1e-5f)continue;c[u]+=dot(m.n[u],e)/(l*l);k[u]++;c[v]-=dot(m.n[v],e)/(l*l);k[v]++;}for(size_t j=0;j<c.size();j++)c[j]=k[j]?clampf(c[j]/k[j]*.030f,-1,1):0;}});
  // 빛 굽기: 네 갈래(주광·햇빛·고리 조명·하늘)를 따로 저장해 나중에 밝기를 조절한다
  pfor(W.size(),1,[&](int a,int b){for(int i=a;i<b;i++)W[i].b.build(W[i].s.m);});Scene S;for(auto&w:W)S.ob.push_back({&w.s.m,&w.b});for(size_t i=0;i<W.size();i++)S.in.push_back({(int)i,M34(),1});S.commit();fprintf(stderr,"정점 %zu 삼각형 %zu, 준비 %.1fs\n",nv,nf,sec(t0));t0=clk::now();
  vector<vector<F4>> dir(W.size());struct Job{int i,a,b;};vector<Job> J;for(size_t i=0;i<W.size();i++){int n=W[i].s.m.p.size();dir[i].resize(n);W[i].ind.assign(n,F4());for(int a=0;a<n;a+=4096)J.push_back({(int)i,a,std::min(n,a+4096)});}
  pfor(J.size(),1,[&](int a,int b){for(int j=a;j<b;j++){auto&m=W[J[j].i].s.m;Rng g(j*7919+1);for(int k=J[j].a;k<J[j].b;k++){V3 n=m.n[k],p=m.p[k]+n*.004f;for(int l=0;l<3;l++){const int N=4;float e=0;for(int q=0;q<N;q++){V3 d;Strat sr{(q+g.f())/N,g.f()};float D,E=lightE(IN[l],p,n,&sr,d,D);if(E>0&&!S.occ({p,d,D}))e+=E/N;}dir[J[j].i][k].v[l]=e;}}}});fprintf(stderr,"직접광 %.1fs\n",sec(t0));
  // 촘촘한 표면은 일부 정점만 계산하고 이웃으로 퍼뜨린다(간접광은 완만하게 변하므로)
  vector<int> skip(W.size()),rep(W.size());for(size_t i=0;i<W.size();i++){auto&m=W[i].s.m;double e=0;size_t n=0;for(size_t j=0;j<m.f.size();j+=3*(1+m.f.size()/60000)){e+=len(m.p[m.f[j]]-m.p[m.f[j+1]]);n++;}e/=n;skip[i]=(int)clampf(std::lround(std::pow(.020/e,2)),1,14);rep[i]=(int)clampf(std::lround(std::pow(.040/e,2)),2,22);}
  const int RAYS[3]={16,24,112};for(int it=0;it<3;it++){vector<vector<F4>> nw(W.size());for(size_t i=0;i<W.size();i++)nw[i].resize(dir[i].size());
    pfor(J.size(),1,[&](int a,int b){for(int j=a;j<b;j++){int id=J[j].i;auto&m=W[id].s.m;Rng g(j*104729+it*31+5);for(int k=J[j].a;k<J[j].b;k++){if(hash3(k,id,9)%skip[id])continue;V3 n=m.n[k],p=m.p[k]+n*.004f;F4 s;for(int q=0;q<RAYS[it];q++){V3 d=cosDir(n,g);Hit h;if(!S.hit({p,d},h)){s.v[3]+=1;continue;}const Mesh&o=W[h.inst].s.m;const uint32_t*f=&o.f[h.prim*3];V3 hn=o.n[f[0]]*(1-h.u-h.v)+o.n[f[1]]*h.u+o.n[f[2]]*h.v;if(dot(hn,d)>0)continue;float r=W[h.inst].s.mat==5?.05f:W[h.inst].s.mat==2?.28f:.47f;const F4*A=dir[h.inst].data(),*I=W[h.inst].ind.data();float w0=1-h.u-h.v;for(int c=0;c<4;c++)s.v[c]+=r*(w0*(A[f[0]].v[c]+I[f[0]].v[c])+h.u*(A[f[1]].v[c]+I[f[1]].v[c])+h.v*(A[f[2]].v[c]+I[f[2]].v[c]));}for(int c=0;c<4;c++)nw[id][k].v[c]=s.v[c]/RAYS[it];}}});
    pfor(W.size(),1,[&](int a,int b){for(int ii=a;ii<b;ii++){int i=W.size()-1-ii;auto&m=W[i].s.m;auto&I=nw[i];int n=I.size();vector<__m128> v(n),t(n);vector<float> w(n),k(n);for(int j=0;j<n;j++){w[j]=hash3(j,i,9)%skip[i]?0.f:1.f;v[j]=_mm_mul_ps(_mm_loadu_ps(I[j].v),_mm_set1_ps(w[j]));}vector<uint32_t> E;E.reserve(m.f.size());for(size_t j=0;j<m.f.size();j+=3)for(int q=0;q<3;q++){uint32_t u=m.f[j+q],z=m.f[j+(q+1)%3];if(u<z&&dot(m.n[u],m.n[z])>.6f){E.push_back(u);E.push_back(z);}}
      const __m128 H=_mm_set1_ps(.17f);for(int r=0;r<rep[i];r++){t=v;k=w;for(size_t j=0;j<E.size();j+=2){uint32_t u=E[j],z=E[j+1];t[u]=_mm_add_ps(t[u],_mm_mul_ps(v[z],H));t[z]=_mm_add_ps(t[z],_mm_mul_ps(v[u],H));k[u]+=w[z]*.17f;k[z]+=w[u]*.17f;}for(int j=0;j<n;j++){v[j]=_mm_mul_ps(t[j],_mm_set1_ps(.5f));w[j]=k[j]*.5f;}}
      for(int j=0;j<n;j++)_mm_storeu_ps(I[j].v,w[j]>1e-12f?_mm_div_ps(v[j],_mm_set1_ps(w[j])):_mm_setzero_ps());W[i].ind.swap(I);}});fprintf(stderr,"간접광 %d회 %.1fs\n",it+1,sec(t0));}
  FILE*f=fopen(out,"wb");int n=W.size();fwrite(&n,4,1,f);for(auto&w:W){auto&s=w.s;uint32_t a=s.m.p.size(),b=s.m.f.size();fwrite(&a,4,1,f);fwrite(&b,4,1,f);fwrite(s.m.p.data(),12,a,f);fwrite(s.m.n.data(),12,a,f);fwrite(s.m.f.data(),4,b,f);fwrite(w.cav.data(),4,a,f);fwrite(w.ind.data(),16,a,f);fwrite(&s.mat,4,1,f);fwrite(&s.seed,4,1,f);fwrite(&s.stage,4,1,f);fwrite(&s.ord,4,1,f);fwrite(&s.c,12,1,f);fwrite(&s.from,12,1,f);}fclose(f);fprintf(stderr,"저장 끝 %.1fs\n",sec(t0));}
static void load(const char*in){FILE*f=fopen(in,"rb");if(!f){fprintf(stderr,"모델 파일이 없습니다\n");exit(1);}int n;size_t ok=fread(&n,4,1,f);W.resize(n);for(auto&w:W){auto&s=w.s;uint32_t a,b;ok+=fread(&a,4,1,f);ok+=fread(&b,4,1,f);s.m.p.resize(a);s.m.n.resize(a);s.m.f.resize(b);w.cav.resize(a);w.ind.resize(a);ok+=fread(s.m.p.data(),12,a,f);ok+=fread(s.m.n.data(),12,a,f);ok+=fread(s.m.f.data(),4,b,f);ok+=fread(w.cav.data(),4,a,f);ok+=fread(w.ind.data(),16,a,f);ok+=fread(&s.mat,4,1,f);ok+=fread(&s.seed,4,1,f);ok+=fread(&s.stage,4,1,f);ok+=fread(&s.ord,4,1,f);ok+=fread(&s.c,12,1,f);ok+=fread(&s.from,12,1,f);}fclose(f);if(!ok)exit(1);pfor(n,1,[&](int a,int b){for(int i=a;i<b;i++)W[i].b.build(W[i].s.m);});}
// 실내 장면은 돌이 멈춰 있으므로 전체를 하나의 가속 구조로 합친다
static Bvh BIG;static vector<uint32_t> OFF;
static void mergeAll(){if(!OFF.empty())return;Mesh m;size_t a=0,b=0;for(auto&w:W){a+=w.s.m.p.size();b+=w.s.m.f.size();}m.p.reserve(a);m.f.reserve(b);for(auto&w:W){OFF.push_back(m.f.size()/3);uint32_t o=m.p.size();m.p.insert(m.p.end(),w.s.m.p.begin(),w.s.m.p.end());for(auto i:w.s.m.f)m.f.push_back(i+o);}BIG.build(m);}
struct World{Scene s;bool big=false;
  bool hit(const Ray&r,Hit&h)const{if(!big)return s.hit(r,h);if(!BIG.hit(r,h))return false;int i=std::upper_bound(OFF.begin(),OFF.end(),h.prim)-OFF.begin()-1;h.inst=i;h.prim-=OFF[i];return true;}
  bool occ(const Ray&r)const{return big?BIG.occ(r):s.occ(r);}};
// ---------------------------------------------------------------- 연출
struct Key{float t;V3 o,a;float f;};
struct Shot{float t0,t1;bool asmb;vector<Key> k;float lens;};
#include "shots.h"
static Key camAt(const Shot&s,float t){auto&k=s.k;int n=k.size();if(t<=k[0].t)return k[0];if(t>=k[n-1].t)return k[n-1];int i=0;while(t>k[i+1].t)i++;auto K=[&](int j){return k[std::min(n-1,std::max(0,j))];};Key a=K(i-1),b=K(i),c=K(i+1),d=K(i+2);float h=c.t-b.t,u=(t-b.t)/h;auto H=[&](V3 A,V3 B,V3 C,V3 D){V3 m0=i>0?(C-A)/(c.t-a.t)*h:V3(),m1=i+2<n?(D-B)/(d.t-b.t)*h:V3();float u2=u*u,u3=u2*u;return B*(2*u3-3*u2+1)+m0*(u3-2*u2+u)+C*(-2*u3+3*u2)+m1*(u3-u2);};Key r;r.t=t;r.o=H(a.o,b.o,c.o,d.o);r.a=H(a.a,b.a,c.a,d.a);r.f=mix(b.f,c.f,sstep(0,1,u));return r;}
struct Pix{V3 u[3],ind,n,p,vol;F4 v,w;float z=0,hit=0;};
static void render(float t,float dt,int X,int Y,int N,vector<uint8_t>&img){const Shot*sh=&SHOTS[0];for(auto&s:SHOTS)if(t>=s.t0-1e-4f)sh=&s;float lt=t-sh->t0;bool A=sh->asmb;
  // 표본마다 셔터 안의 다른 순간을 찍어 움직임 흐림과 서서히 나타남을 만든다
  vector<World> S(N);vector<Key> C(N);if(!A)mergeAll();for(int k=0;k<N;k++){float q=lt+dt*.5f*(k+.5f)/N;C[k]=camAt(*sh,q);S[k].big=!A;S[k].s.ob.reserve(W.size());for(auto&w:W)S[k].s.ob.push_back({&w.s.m,&w.b});for(size_t i=0;i<W.size();i++){Inst I;I.obj=i;if(A){float a;if(!place(W[i].s,q,I.x,a))continue;if(a<(k+std::fmod(i*.618f,1.f))/N&&a<1)continue;}S[k].s.in.push_back(I);}if(A)S[k].s.commit();}
  auto Ta=clk::now();Mood md=mood(*sh,t);const Light*Ls=A?OUT:IN;int nl=A?2:3;vector<Pix> P(X*Y);
  pfor(Y,2,[&](int y0,int y1){for(int y=y0;y<y1;y++)for(int x=0;x<X;x++){Pix&P0=P[y*X+x];Rng g((uint64_t)(y*X+x)*2654435761u+(uint64_t)(t*1000)*7919+3);float ox=.37f,oy=.61f,lx=g.f(),ly=g.f();
    for(int k=0;k<N;k++){const Key&c=C[k];V3 F=norm(c.a-c.o),R=norm(cross(F,V3(0,0,1))),U=cross(R,F);float jx=std::fmod(ox+k*.7548777f,1.f),jy=std::fmod(oy+k*.5698403f,1.f);float px=(x+jx)/X-.5f,py=(.5f*Y-(y+jy))/X;V3 d=norm(F*c.f+R*px+U*py),o=c.o;if(sh->lens>0){float fd=len(c.a-c.o);V3 fp=o+d*(fd/dot(d,F));float a=2.3999632f*k+.6f*g.f(),r=sh->lens*std::sqrt((k+.5f)/N);o=o+R*(r*std::cos(a))+U*(r*std::sin(a));d=norm(fp-o);}
      Ray r{o,d};Hit h;bool ok=S[k].hit(r,h);float zz=ok?h.t:40;
      if(md.vol>0&&(k&1)){float s=g.f()*std::min(zz,14.f);V3 q=o+d*s;V3 l=IN[1].p;if(!S[k].occ({q,l,60})){float cs=dot(d,l);P0.vol+=IN[1].c*(md.vol*2*std::min(zz,14.f)*(.35f+.9f*std::pow(std::max(0.f,cs*.5f+.5f),6.f))/N);}}
      if(!ok){V3 b=A?skyOut(d):o.y>CY1&&(d.y>-1e-4f||(o+d*((CY1-o.y)/d.y)).z>SPR)?V3():skyIn(d)*md.sky;P0.ind+=b/N;P0.z+=40.f/N;continue;}
      const Inst&in=S[k].s.in[h.inst];const Item&it=W[in.obj];const Mesh&m=it.s.m;const uint32_t*f=&m.f[h.prim*3];float w0=1-h.u-h.v;V3 gn=norm(m.n[f[0]]*w0+m.n[f[1]]*h.u+m.n[f[2]]*h.v);V3 lp=in.x.ipt(o+d*h.t);gn=in.x.dir(gn);if(dot(gn,d)>0)gn=norm(gn-d*(1.02f*dot(gn,d)));V3 p=o+d*h.t;float cav=it.cav[f[0]]*w0+it.cav[f[1]]*h.u+it.cav[f[2]]*h.v;float fw=h.t/(c.f*X);V3 n=gn,al;stone(it.s.mat,it.s.seed,in.x.idir(gn).x*0+lp.x==lp.x?lp:lp,cav,fw,n,al);if(dot(n,d)>-.02f)n=gn;
      float fog=A?1-std::exp(-std::pow(std::max(0.f,len(V3(p.x,p.y+2,0))-9.f)/9.f,2.f)):0;V3 q=p+gn*(.0015f+h.t*2e-4f);
      for(int l=0;l<nl;l++){V3 ld;float D;float E0=lightE(Ls[l],p,n,nullptr,ld,D);float I=A?md.key:l==0?md.key:l==1?md.sun:md.ring;if(I<=0)continue;V3 hv=norm(ld-d);float sp=std::pow(std::max(0.f,dot(n,hv)),it.s.mat==4?220.f:26.f)*(it.s.mat==4?6.f:.10f);float ew=E0+.02f;P0.u[l]+=(al*ew+V3(sp*(E0>0?1:0)*E0))*Ls[l].c*(I*(1-fog)/N);if(!A&&l&&((k+l)&1)&&!(l==1&&p.y<-2.4f))continue;P0.w.v[l]+=ew;if(dot(gn,ld)<-.35f&&l!=2)continue;V3 sd;Strat sr{std::fmod(lx+(k+l*.31f)*.7548777f,1.f),std::fmod(ly+(k+l*.17f)*.5698403f,1.f)};float E=lightE(Ls[l],p,n,&sr,sd,D);if(E>0&&dot(gn,sd)>0&&!S[k].occ({q,sd,D}))P0.v.v[l]+=E;}
      if(A){V3 a=cosDir(gn,g);float vis=S[k].occ({q,a,6.f})?0:1;P0.v.v[3]+=vis;P0.w.v[3]+=1;V3 amb=mix(V3(.10f,.098f,.095f),V3(.30f,.34f,.43f),n.z*.5f+.5f)*.62f;P0.u[2]+=al*amb*(md.sky*(1-fog)/N);P0.ind+=al*V3(.022f,.021f,.020f)*(md.sky*(1-fog)/N)+skyOut(V3(d.x,d.y,0))*(fog/N);}
      else{const F4&a=it.ind[f[0]],&b=it.ind[f[1]],&e=it.ind[f[2]];auto I=[&](int l){return a.v[l]*w0+b.v[l]*h.u+e.v[l]*h.v;};float bn=1+.55f*(dot(n,V3(0,0,1))-dot(gn,V3(0,0,1)));P0.ind+=al*(IN[0].c*(I(0)*md.key)+IN[1].c*V3(1,.93f,.84f)*(I(1)*md.sun)+IN[2].c*(I(2)*md.ring)+V3(.62f,.60f,.62f)*(it.s.stage>=DOME0&&it.s.stage<=CAP?0:I(3)*md.sky*1.15f))*(md.ind*bn/N);if(it.s.mat==4)P0.ind+=V3(.10f,.11f,.13f)*(md.key/N);}
      P0.n+=gn;P0.p+=p/N;P0.z+=h.t/N;P0.hit+=1.f/N;}
    P0.n=norm(P0.n);}});
  bool prof=getenv("PROF");auto T0=clk::now();if(prof)fprintf(stderr,"  광선 추적 %.2fs\n",sec(Ta));
  // 그림자 잡음 지우기: 같은 면끼리만 섞는 à-trous 필터
  vector<__m128> a(X*Y),b(X*Y);vector<float> va(X*Y),vb(X*Y);vector<V3> vl(X*Y),vm(X*Y);for(int i=0;i<X*Y;i++){float r[4];for(int c=0;c<4;c++)r[c]=P[i].w.v[c]>0?P[i].v.v[c]/P[i].w.v[c]:0;a[i]=_mm_loadu_ps(r);vl[i]=P[i].vol;}
  static const float K[3]={.375f,.25f,.0625f};float sg=.80f;vector<__m128> gd(X*Y);for(int L=0;L<5;L++){int st=L<4?1<<L:1;if(L==4)sg=.5f;__m128 is=_mm_set1_ps(1/(sg*sg));
    pfor(Y,8,[&](int y0,int y1){for(int y=y0;y<y1;y++)for(int x=0;x<X;x++){__m128 s=_mm_setzero_ps();float w=0;for(int j=-1;j<=1;j++)for(int k=-1;k<=1;k++){int xx=x+k,yy=y+j;if(xx<0||yy<0||xx>=X||yy>=Y)continue;int q=yy*X+xx;if(q!=y*X+x&&dot(P[q].n,P[y*X+x].n)<.85f)continue;s=_mm_add_ps(s,a[q]);w++;}gd[y*X+x]=_mm_mul_ps(s,_mm_set1_ps(1/std::max(w,1.f)));}});
    pfor(Y,4,[&](int y0,int y1){for(int y=y0;y<y1;y++)for(int x=0;x<X;x++){int i=y*X+x;const Pix&c=P[i];if(c.hit<=0){b[i]=a[i];continue;}__m128 s=_mm_setzero_ps(),w=_mm_setzero_ps();float pd=1/(.0035f*c.z*(1+st*.5f)+.002f);for(int j=-2;j<=2;j++)for(int k=-2;k<=2;k++){int xx=x+k*st,yy=y+j*st;if(xx<0||yy<0||xx>=X||yy>=Y)continue;int q=yy*X+xx;const Pix&e=P[q];if(e.hit<=0)continue;float dn=dot(c.n,e.n);if(dn<.75f)continue;dn=dn*dn;dn=dn*dn;dn=dn*dn;float pl=std::fabs(dot(c.n,e.p-c.p))*pd;float ww=K[abs(j)]*K[abs(k)]*dn*std::exp(-pl);__m128 df=_mm_sub_ps(gd[q],gd[i]);__m128 dd=_mm_mul_ps(_mm_mul_ps(df,df),is);__m128 vw=_mm_div_ps(_mm_set1_ps(ww),_mm_add_ps(_mm_set1_ps(1),_mm_mul_ps(dd,_mm_add_ps(_mm_set1_ps(1),dd))));s=_mm_add_ps(s,_mm_mul_ps(vw,a[q]));w=_mm_add_ps(w,vw);}b[i]=_mm_div_ps(s,_mm_max_ps(w,_mm_set1_ps(1e-6f)));}});a.swap(b);sg*=.75f;}
  if(md.vol>0)for(int L=0;L<5;L++){int st=1<<L;pfor(Y,4,[&](int y0,int y1){for(int y=y0;y<y1;y++)for(int x=0;x<X;x++){int i=y*X+x;V3 s;float w=0;for(int j=-2;j<=2;j++)for(int k=-2;k<=2;k++){int xx=x+k*st,yy=y+j*st;if(xx<0||yy<0||xx>=X||yy>=Y)continue;int q=yy*X+xx;float ww=K[abs(j)]*K[abs(k)]*std::exp(-std::fabs(P[q].z-P[i].z)*.6f);s+=vl[q]*ww;w+=ww;}vm[i]=s/w;}});vl.swap(vm);}
  if(prof)fprintf(stderr,"  잡음 제거 %.2fs\n",sec(T0));
  // 합치기 + 번짐 + 필름 색조
  vector<V3> O(X*Y);for(int i=0;i<X*Y;i++){float r[4];_mm_storeu_ps(r,a[i]);V3 c=P[i].ind+vl[i];if(A)c+=P[i].u[0]*r[0]+P[i].u[1]*r[1]+P[i].u[2]*r[3];else for(int l=0;l<3;l++)c+=P[i].u[l]*r[l];O[i]=c*md.expo;}
  int bx=X/8,by=Y/8;vector<V3> B(bx*by),Bt(bx*by);for(int y=0;y<by;y++)for(int x=0;x<bx;x++){V3 s;for(int j=0;j<8;j++)for(int i=0;i<8;i++){V3 c=O[(y*8+j)*X+x*8+i];float l=(c.x+c.y+c.z)/3;s+=c*(std::max(0.f,l-.55f)/std::max(l,1e-4f));}B[y*bx+x]=s/64;}
  float gs=bx*.022f;int gr=gs*2.5f+1;for(int ps=0;ps<2;ps++){pfor(by,4,[&](int y0,int y1){for(int y=y0;y<y1;y++)for(int x=0;x<bx;x++){V3 s;float w=0;for(int k=-gr;k<=gr;k++){int xx=ps?x:x+k,yy=ps?y+k:y;if(xx<0||yy<0||xx>=bx||yy>=by)continue;float q=std::exp(-k*k/(2*gs*gs));s+=B[yy*bx+xx]*q;w+=q;}Bt[y*bx+x]=s/w;}});B.swap(Bt);}
  img.resize(X*Y*3);pfor(Y,8,[&](int y0,int y1){for(int y=y0;y<y1;y++)for(int x=0;x<X;x++){V3 c=O[y*X+x];float fx=clampf((x+.5f)/8-.5f,0,bx-1.001f),fy=clampf((y+.5f)/8-.5f,0,by-1.001f);int i=fx,j=fy;fx-=i;fy-=j;c+=mix(mix(B[j*bx+i],B[j*bx+i+1],fx),mix(B[(j+1)*bx+i],B[(j+1)*bx+i+1],fx),fy)*.35f;
    float u=(x+.5f)/X-.5f,v=((y+.5f)-.5f*Y)/X;c*=(1-1.05f*(u*u+v*v))*md.fade;Rng g((uint64_t)(y*X+x)*40503u+(uint64_t)(t*2400)*65537u+11);float gn=(g.f()+g.f()-1)*.011f;for(int k=0;k<3;k++){float q=std::max(0.f,c[k]);q=(q*(2.51f*q+.03f))/(q*(2.43f*q+.59f)+.14f);q=std::pow(clampf(q,0,1),1/2.2f);q=mix(q,q*q*(3-2*q),.42f);q=q+gn*(1-q*.5f)*std::min(1.f,md.fade*3+.0f);img[(y*X+x)*3+k]=uint8_t(clampf(q,0,1)*255+.5f);}}});}
int main(int c,char**v){string m=c>1?v[1]:"";if(m=="build"&&c>3){build(v[2],v[3]);return 0;}
  if(m=="still"&&c>6){auto t0=clk::now();load(v[2]);fprintf(stderr,"읽기 %.1fs\n",sec(t0));int X=atoi(v[4]),Y=X*9/16;for(int i=6;i<c;i+=1){string s=v[i];float t=atof(s.c_str());t0=clk::now();vector<uint8_t> im;render(t,1/24.f,X,Y,atoi(v[5]),im);string fn=string(v[3])+"_"+s+".ppm";FILE*f=fopen(fn.c_str(),"wb");fprintf(f,"P6 %d %d 255\n",X,Y);fwrite(im.data(),1,im.size(),f);fclose(f);fprintf(stderr,"%s초 %.2fs\n",s.c_str(),sec(t0));}return 0;}
  if(m=="movie"&&c>6){load(v[2]);int a=atoi(v[3]),b=atoi(v[4]),X=atoi(v[5]),Y=X*9/16;auto t0=clk::now();for(int i=a;i<b;i++){vector<uint8_t> im;render(i/24.f,1/24.f,X,Y,atoi(v[6]),im);if(fwrite(im.data(),1,im.size(),stdout)!=im.size())return 1;if((i-a)%24==23)fprintf(stderr,"프레임 %d, 장당 %.2fs\n",i,sec(t0)/(i-a+1));}return 0;}
  fprintf(stderr,"사용법은 파일 맨 위 주석 참고\n");return 1;}
