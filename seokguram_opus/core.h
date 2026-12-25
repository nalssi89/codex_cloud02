// 기본 도구: 벡터, 난수, 병렬 처리, 메시, 3차원 잡음
#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>
#include <string>
#include <algorithm>
#include <functional>
#include <thread>
#include <atomic>
#include <mutex>
#include <unordered_map>
#include <array>
using std::vector; using std::string;
const float PI = 3.14159265358979f;
struct V3 { float x=0,y=0,z=0; V3(){} V3(float a,float b,float c):x(a),y(b),z(c){} explicit V3(float a):x(a),y(a),z(a){}
  float& operator[](int i){return (&x)[i];} float operator[](int i)const{return (&x)[i];} };
inline V3 operator+(V3 a,V3 b){return {a.x+b.x,a.y+b.y,a.z+b.z};} inline V3 operator-(V3 a,V3 b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
inline V3 operator-(V3 a){return {-a.x,-a.y,-a.z};} inline V3 operator*(V3 a,float s){return {a.x*s,a.y*s,a.z*s};} inline V3 operator*(float s,V3 a){return a*s;}
inline V3 operator*(V3 a,V3 b){return {a.x*b.x,a.y*b.y,a.z*b.z};} inline V3 operator/(V3 a,float s){return a*(1/s);}
inline V3& operator+=(V3&a,V3 b){a=a+b;return a;} inline V3& operator*=(V3&a,float s){a=a*s;return a;}
inline float dot(V3 a,V3 b){return a.x*b.x+a.y*b.y+a.z*b.z;} inline V3 cross(V3 a,V3 b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
inline float len(V3 a){return std::sqrt(dot(a,a));} inline V3 norm(V3 a){float l=len(a);return l>1e-20f?a/l:V3(0,0,1);}
inline float clampf(float x,float a,float b){return x<a?a:x>b?b:x;} inline float mix(float a,float b,float t){return a+(b-a)*t;} inline V3 mix(V3 a,V3 b,float t){return a+(b-a)*t;}
inline float sstep(float a,float b,float x){float t=clampf((x-a)/(b-a),0,1);return t*t*(3-2*t);}
inline V3 vmin(V3 a,V3 b){return {std::min(a.x,b.x),std::min(a.y,b.y),std::min(a.z,b.z)};} inline V3 vmax(V3 a,V3 b){return {std::max(a.x,b.x),std::max(a.y,b.y),std::max(a.z,b.z)};}
struct M34 { V3 X{1,0,0},Y{0,1,0},Z{0,0,1},T{0,0,0};       // 열벡터 기저 + 이동
  V3 pt(V3 p)const{return X*p.x+Y*p.y+Z*p.z+T;} V3 dir(V3 p)const{return X*p.x+Y*p.y+Z*p.z;}
  V3 ipt(V3 p)const{V3 q=p-T;return {dot(q,X),dot(q,Y),dot(q,Z)};} V3 idir(V3 q)const{return {dot(q,X),dot(q,Y),dot(q,Z)};} };   // 회전+이동 전용 역변환
inline M34 rotAxis(V3 a,float t){a=norm(a);float c=std::cos(t),s=std::sin(t);auto r=[&](V3 v){return v*c+cross(a,v)*s+a*(dot(a,v)*(1-c));};M34 m;m.X=r({1,0,0});m.Y=r({0,1,0});m.Z=r({0,0,1});return m;}
inline M34 mul(const M34&a,const M34&b){M34 m;m.X=a.dir(b.X);m.Y=a.dir(b.Y);m.Z=a.dir(b.Z);m.T=a.pt(b.T);return m;}
struct Rng{uint64_t s;Rng(uint64_t a=1){s=a*0x9E3779B97F4A7C15ull^0xD1B54A32D192ED03ull;next();next();}uint32_t next(){s^=s<<13;s^=s>>7;s^=s<<17;return uint32_t(s>>24);}float f(){return (next()&0xffffff)*(1.f/16777216.f);}};
inline void pfor(int n,int grain,const std::function<void(int,int)>&fn){int T=std::max(1u,std::thread::hardware_concurrency());std::atomic<int> k{0};vector<std::thread> v;for(int t=0;t<T;t++)v.emplace_back([&]{for(;;){int a=k.fetch_add(grain);if(a>=n)break;fn(a,std::min(n,a+grain));}});for(auto&t:v)t.join();}
struct Mesh{vector<V3> p,n;vector<uint32_t> f; float mat=0; float seed=0;         // mat: 재질 번호, seed: 돌마다 다른 색
  void add(const Mesh&m){uint32_t o=p.size();p.insert(p.end(),m.p.begin(),m.p.end());n.insert(n.end(),m.n.begin(),m.n.end());for(auto i:m.f)f.push_back(i+o);}
  void smoothNormals(){n.assign(p.size(),V3());for(size_t i=0;i<f.size();i+=3){V3 a=p[f[i]],b=p[f[i+1]],c=p[f[i+2]];V3 g=cross(b-a,c-a);for(int k=0;k<3;k++)n[f[i+k]]+=g;}for(auto&v:n)v=norm(v);}
  void bounds(V3&a,V3&b)const{a=V3(1e9f);b=V3(-1e9f);for(auto&q:p){a=vmin(a,q);b=vmax(b,q);}} };
inline uint32_t hash3(int x,int y,int z){uint32_t h=x*374761393u+y*668265263u+z*2147483647u*3u+z*1274126177u;h=(h^(h>>13))*1274126177u;return h^(h>>16);}
inline float vnoise(V3 p){int X=(int)std::floor(p.x),Y=(int)std::floor(p.y),Z=(int)std::floor(p.z);float x=p.x-X,y=p.y-Y,z=p.z-Z;auto w=[](float t){return t*t*(3-2*t);};x=w(x);y=w(y);z=w(z);auto h=[&](int i,int j,int k){return (hash3(X+i,Y+j,Z+k)&0xffff)*(1.f/65535.f);};
  return mix(mix(mix(h(0,0,0),h(1,0,0),x),mix(h(0,1,0),h(1,1,0),x),y),mix(mix(h(0,0,1),h(1,0,1),x),mix(h(0,1,1),h(1,1,1),x),y),z);}
inline float fbm(V3 p,int o){float a=.5f,s=0,t=0;for(int i=0;i<o;i++){s+=a*vnoise(p);t+=a;a*=.55f;p=p*2.03f+V3(17.1f,3.7f,9.2f);}return s/t;}
struct Curve1{vector<float> x,y;Curve1(std::initializer_list<std::array<float,2>> l){for(auto&a:l){x.push_back(a[0]);y.push_back(a[1]);}}     // 단조 보간(부드러운 1차원 표)
  float operator()(float t)const{int n=x.size();if(t<=x[0])return y[0];if(t>=x[n-1])return y[n-1];int i=std::upper_bound(x.begin(),x.end(),t)-x.begin()-1;float h=x[i+1]-x[i],u=(t-x[i])/h;auto m=[&](int k){if(k<=0||k>=n-1)return k<=0?(y[1]-y[0])/(x[1]-x[0]):(y[n-1]-y[n-2])/(x[n-1]-x[n-2]);float a=(y[k]-y[k-1])/(x[k]-x[k-1]),b=(y[k+1]-y[k])/(x[k+1]-x[k]);return a*b<=0?0.f:2*a*b/(a+b);};
    float u2=u*u,u3=u2*u;return (2*u3-3*u2+1)*y[i]+(u3-2*u2+u)*h*m(i)+(-2*u3+3*u2)*y[i+1]+(u3-u2)*h*m(i+1);}};
