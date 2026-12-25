// 조각 확인용: 사진과 같은 카메라로 렌더
#include "buddha.h"
#include "rt.h"
#include <chrono>
using clk=std::chrono::steady_clock;static double sec(clk::time_point a){return std::chrono::duration<double>(clk::now()-a).count();}
int main(int c,char**v){string mode=c>1?v[1]:"body";float h=c>2?atof(v[2]):.012f;auto t0=clk::now();Mesh M;
  if(mode=="head"){Sdf f=[](V3 p){return bud::head(bud::toHead(p))*bud::HS;};V3 o=bud::HO;M=meshSdf(f,o-V3(.55f,.62f,.62f),o+V3(.55f,.62f,.75f),h);M.add(bud::hair());}
  else{Sdf f=bud::full;M=meshSdf(f,V3(-1.75f,-1.85f,-.16f),V3(1.75f,.85f,3.65f),h);if(mode!="nohair")M.add(bud::hair());}
  printf("mesh %zu v %.1fs\n",M.p.size(),sec(t0));t0=clk::now();Bvh b;b.build(M);printf("bvh %.1fs\n",sec(t0));
  // 시점 목록
  struct Vw{V3 o,t;float f;const char*n;};float hh=2.86f;vector<Vw> W;if(mode=="head")W={{bud::fromHead(V3(0,-5.05f,.10f)),bud::fromHead(V3(0,0,.10f)),4.1f,"front"},{V3(-2.6f,-3.6f,3.0f),V3(0,-.05f,2.93f),3.0f,"q"},{V3(-4.4f,-.5f,2.9f),V3(0,-.05f,2.93f),3.2f,"side"}};
  else W={{V3(0,-5,2.9f),V3(0,-5+std::cos(17*PI/180),2.9f-std::sin(17*PI/180)),1.06f,"cam"},{V3(-3.2f,-4.2f,4.4f),V3(-.05f,-.45f,1.45f),1.25f,"q3"},{V3(-6.5f,-.6f,1.8f),V3(0,-.5f,1.6f),1.45f,"side"},{V3(-1.3f,-3.6f,2.6f),V3(-.05f,-1.15f,.32f),1.7f,"legs"}};
  (void)hh;int S=c>3?atoi(v[3]):640;vector<uint8_t> img(S*W.size()*S*3);t0=clk::now();
  for(size_t w=0;w<W.size();w++){V3 F=norm(W[w].t-W[w].o),R=norm(cross(F,V3(0,0,1))),U=cross(R,F);bool cm=string(W[w].n)=="cam";V3 L=norm(cm||mode=="head"?V3(-.75f,-.80f,cm?.05f:.22f):V3(-.8f,-.65f,.75f));
    if(c>4)L=norm(V3(atof(v[4]),atof(v[5]),atof(v[6])));
    pfor(S,4,[&](int a,int e){for(int y=a;y<e;y++)for(int x=0;x<S;x++){Rng g(y*S+x+1);float o=0;const int N=9;for(int s=0;s<N;s++){float X=(x+(s%3+g.f())/3)/S-.5f,Y=.5f-(y+(s/3+g.f())/3)/S;if(cm)X-=.017f;Ray r{W[w].o,norm(F*W[w].f+R*X+U*Y)};Hit H;if(!b.hit(r,H)){o+=.16f;continue;}uint32_t i=H.prim*3;V3 nn=norm(M.n[M.f[i]]*(1-H.u-H.v)+M.n[M.f[i+1]]*H.u+M.n[M.f[i+2]]*H.v);V3 p=r.o+r.d*H.t;if(dot(nn,r.d)>0)nn=-nn;
        V3 l=norm(L+V3(g.f()-.5f,g.f()-.5f,g.f()-.5f)*.06f);float k=std::max(0.f,dot(nn,l));if(k>0&&b.occ({p+nn*.002f,l,20}))k=0;V3 d;float z=2*g.f()-1,q=std::sqrt(1-z*z),ph=6.2831853f*g.f();d=norm(nn+V3(q*std::cos(ph),q*std::sin(ph),z)*.999f);float ao=b.occ({p+nn*.002f,d,1.5f})?0:1;o+=.50f*k+.13f*ao*(.7f+.3f*nn.z);}
      uint8_t q=255*std::pow(clampf(o/N,0,1),1/2.2f);uint8_t*z=&img[(y*S*W.size()+x+w*S)*3];z[0]=z[1]=z[2]=q;}});}
  printf("render %.1fs\n",sec(t0));FILE*fp=fopen(getenv("OUT")?getenv("OUT"):"preview.ppm","wb");fprintf(fp,"P6 %zu %d 255\n",S*W.size(),S);fwrite(img.data(),1,img.size(),fp);fclose(fp);}
