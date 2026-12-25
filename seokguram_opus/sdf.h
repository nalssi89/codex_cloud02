// 거리함수(SDF) 조각 도구와 희소 격자 메시 추출기
#pragma once
#include "core.h"
inline float smin(float a,float b,float k){float h=clampf(.5f+.5f*(b-a)/k,0,1);return mix(b,a,h)-k*h*(1-h);}
inline float smax(float a,float b,float k){return -smin(-a,-b,k);}
inline float sdEll(V3 p,V3 r){V3 q(p.x/r.x,p.y/r.y,p.z/r.z);float k0=len(q);V3 g(p.x/(r.x*r.x),p.y/(r.y*r.y),p.z/(r.z*r.z));float k1=len(g);return k1<1e-9f?-std::min(r.x,std::min(r.y,r.z)):k0*(k0-1)/k1;}
inline float sdCap(V3 p,V3 a,V3 b,float ra,float rb){V3 pa=p-a,ba=b-a;float h=clampf(dot(pa,ba)/dot(ba,ba),0,1);return len(pa-ba*h)-mix(ra,rb,h);}
inline float sdBox(V3 p,V3 b,float r){V3 q(std::fabs(p.x)-b.x+r,std::fabs(p.y)-b.y+r,std::fabs(p.z)-b.z+r);return len(vmax(q,V3(0)))+std::min(std::max(q.x,std::max(q.y,q.z)),0.f)-r;}
struct Chain{vector<V3> p;vector<float> r;                                      // 굵기가 변하는 관절 사슬 (Catmull-Rom으로 매끈하게)
  Chain(std::initializer_list<std::array<float,4>> l,int sub=6){vector<std::array<float,4>> q(l);int n=q.size();for(int i=0;i+1<n;i++)for(int s=0;s<sub;s++){float t=float(s)/sub;std::array<float,4> o;for(int k=0;k<4;k++){float a=q[std::max(0,i-1)][k],b=q[i][k],c=q[i+1][k],d=q[std::min(n-1,i+2)][k];o[k]=.5f*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t*t*t);}p.push_back({o[0],o[1],o[2]});r.push_back(o[3]);}p.push_back({q[n-1][0],q[n-1][1],q[n-1][2]});r.push_back(q[n-1][3]);bb();}
  V3 c;float R; void bb(){V3 a(1e9f),b(-1e9f);float m=0;for(size_t i=0;i<p.size();i++){a=vmin(a,p[i]);b=vmax(b,p[i]);m=std::max(m,r[i]);}c=(a+b)*.5f;R=len(b-a)*.5f+m;}
  float operator()(V3 q,float*t=nullptr)const{float b=1e9f;for(size_t i=0;i+1<p.size();i++){V3 pa=q-p[i],ba=p[i+1]-p[i];float h=clampf(dot(pa,ba)/(dot(ba,ba)+1e-12f),0,1);float d=len(pa-ba*h)-mix(r[i],r[i+1],h);if(d<b){b=d;if(t)*t=(i+h)/(p.size()-1);}}return b;}
  float cull(V3 q,float m)const{float d=len(q-c)-R;return d>m?d:(*this)(q);} };
struct Line2{vector<std::array<float,2>> p;vector<float> L;float a0=1e9f,a1=-1e9f,b0=1e9f,b1=-1e9f;                 // 2차원 곡선(옷주름·눈매 등)까지의 부호 있는 거리
  Line2(std::initializer_list<std::array<float,2>> l,int sub=6){vector<std::array<float,2>> q(l);int n=q.size();for(int i=0;i+1<n;i++)for(int s=0;s<sub;s++){float t=float(s)/sub;std::array<float,2> o;for(int k=0;k<2;k++){float a=q[std::max(0,i-1)][k],b=q[i][k],c=q[i+1][k],d=q[std::min(n-1,i+2)][k];o[k]=.5f*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t*t*t);}p.push_back(o);}p.push_back(q[n-1]);L.push_back(0);for(size_t i=1;i<p.size();i++)L.push_back(L[i-1]+std::hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]));for(auto&o:p){a0=std::min(a0,o[0]);a1=std::max(a1,o[0]);b0=std::min(b0,o[1]);b1=std::max(b1,o[1]);}}
  // s: 부호 거리(진행 방향 오른쪽 +), t: 0..1 위치
  bool q(float x,float y,float m,float&s,float&t)const{if(x<a0-m||x>a1+m||y<b0-m||y>b1+m)return false;float b=1e9f;for(size_t i=0;i+1<p.size();i++){float dx=p[i+1][0]-p[i][0],dy=p[i+1][1]-p[i][1],ax=x-p[i][0],ay=y-p[i][1],h=clampf((ax*dx+ay*dy)/(dx*dx+dy*dy+1e-12f),0,1),ex=ax-dx*h,ey=ay-dy*h,d=ex*ex+ey*ey;if(d<b){b=d;s=(dx*ay-dy*ax)>0?1:-1;t=mix(L[i],L[i+1],h)/L.back();}}b=std::sqrt(b);s*=b;return b<m;} };

typedef std::function<float(V3)> Sdf;
inline V3 sdGrad(const Sdf&f,V3 p,float e){return V3(f(p+V3(e,0,0))-f(p-V3(e,0,0)),f(p+V3(0,e,0))-f(p-V3(0,e,0)),f(p+V3(0,0,e))-f(p-V3(0,0,e)))/(2*e);}
// 표면 근처 블록만 계산하는 Surface Nets. h: 격자 간격, ne: 법선용 미분 간격
inline Mesh meshSdf(const Sdf&f,V3 lo,V3 hi,float h,float ne=0,float lip=1.6f){
  const int B=8; int nx=(int)std::ceil((hi.x-lo.x)/h/B),ny=(int)std::ceil((hi.y-lo.y)/h/B),nz=(int)std::ceil((hi.z-lo.z)/h/B); if(!ne)ne=h*.7f;
  int N=nx*ny*nz; vector<uint8_t> act(N,0); float R=B*h*.5f*1.7321f*lip;
  pfor(N,64,[&](int a,int b){for(int i=a;i<b;i++){int x=i%nx,y=(i/nx)%ny,z=i/nx/ny;V3 c=lo+V3((x+.5f)*B*h,(y+.5f)*B*h,(z+.5f)*B*h);act[i]=std::fabs(f(c))<R;}});
  vector<int> bl;for(int i=0;i<N;i++)if(act[i])bl.push_back(i);
  struct Out{vector<std::pair<uint64_t,V3>> v;vector<std::array<uint64_t,4>> q;};vector<Out> out(bl.size());
  auto key=[&](int x,int y,int z){return (uint64_t(x+1)<<42)|(uint64_t(y+1)<<21)|uint64_t(z+1);};
  pfor(bl.size(),4,[&](int a,int b){vector<float> g((B+1)*(B+1)*(B+1));for(int k=a;k<b;k++){int i=bl[k],bx=i%nx*B,by=(i/nx)%ny*B,bz=i/nx/ny*B;auto G=[&](int x,int y,int z)->float&{return g[(z*(B+1)+y)*(B+1)+x];};bool pos=false,neg=false;
    for(int z=0;z<=B;z++)for(int y=0;y<=B;y++)for(int x=0;x<=B;x++){float v=f(lo+V3((bx+x)*h,(by+y)*h,(bz+z)*h));G(x,y,z)=v;(v<0?neg:pos)=true;}
    if(!pos||!neg)continue;Out&o=out[k];
    for(int z=0;z<B;z++)for(int y=0;y<B;y++)for(int x=0;x<B;x++){float c[8];int m=0;for(int q=0;q<8;q++){c[q]=G(x+(q&1),y+((q>>1)&1),z+(q>>2));if(c[q]<0)m|=1<<q;}if(m==0||m==255)continue;V3 s;int ct=0;
      for(int q=0;q<8;q++)for(int d=0;d<3;d++){int r=q|(1<<d);if(r==q)continue;if((c[q]<0)!=(c[r]<0)){float t=c[q]/(c[q]-c[r]);V3 A(q&1,(q>>1)&1,q>>2);A[d]+=t;s+=A;ct++;}}
      s=s/ct;V3 p=lo+V3((bx+x+s.x)*h,(by+y+s.y)*h,(bz+z+s.z)*h);o.v.push_back({key(bx+x,by+y,bz+z),p});}
    for(int z=0;z<B;z++)for(int y=0;y<B;y++)for(int x=0;x<B;x++){float v=G(x,y,z);int X=bx+x,Y=by+y,Z=bz+z;
      auto E=[&](float w,uint64_t A,uint64_t Bk,uint64_t C,uint64_t D){if((v<0)==(w<0))return;if(v<0)o.q.push_back({A,Bk,C,D});else o.q.push_back({D,C,Bk,A});};
      E(G(x+1,y,z),key(X,Y-1,Z-1),key(X,Y,Z-1),key(X,Y,Z),key(X,Y-1,Z));E(G(x,y+1,z),key(X-1,Y,Z-1),key(X-1,Y,Z),key(X,Y,Z),key(X,Y,Z-1));E(G(x,y,z+1),key(X-1,Y-1,Z),key(X,Y-1,Z),key(X,Y,Z),key(X-1,Y,Z));}
  }});
  Mesh m;std::unordered_map<uint64_t,uint32_t> id;size_t nv=0;for(auto&o:out)nv+=o.v.size();id.reserve(nv*1.3);m.p.reserve(nv);for(auto&o:out)for(auto&v:o.v)if(id.emplace(v.first,(uint32_t)m.p.size()).second)m.p.push_back(v.second);
  for(auto&o:out)for(auto&q:o.q){uint32_t w[4];bool ok=true;for(int k=0;k<4;k++){auto it=id.find(q[k]);if(it==id.end()){ok=false;break;}w[k]=it->second;}if(ok)for(int k:{0,1,2,0,2,3})m.f.push_back(w[k]);}
  m.n.resize(m.p.size());pfor(m.p.size(),4096,[&](int a,int b){for(int i=a;i<b;i++){V3 p=m.p[i];for(int k=0;k<2;k++){V3 g=sdGrad(f,p,ne);float d=f(p),l=dot(g,g);if(l>1e-8f){V3 s=g*(-d/l);float q=len(s);if(q>h*.6f)s*=h*.6f/q;p+=s;}}m.p[i]=p;m.n[i]=norm(sdGrad(f,p,ne));}});
  return m;}
