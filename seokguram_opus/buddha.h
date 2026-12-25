// 본존불 조각. 단위 m, x: 보는 사람 오른쪽, y: 뒤(+)·앞(-), z: 위. 좌대 윗면 z=-0.08
#pragma once
#include "sdf.h"
namespace bud{
// 정면 참고 사진의 카메라(손으로 읽은 좌표로 계산). 옷주름은 이 화면 좌표(u,v)에서 그려 몸에 새긴다
struct Cam{float f=1060,D=5.0f,zc=2.9f,u0=517,v0=502.6f,c=std::cos(17*PI/180),s=std::sin(17*PI/180);
  void uv(V3 p,float&u,float&v,float&d)const{float y=p.y+D,z=p.z-zc;d=y*c-z*s;u=u0+f*p.x/d;v=v0-f*(z*c+y*s)/d;}} cam;
inline float loft(V3 p,float a,float yf,float yb,float n){float yc=(yf+yb)*.5f,d=(yb-yf)*.5f;float X=std::fabs(p.x)/a,Y=std::fabs(p.y-yc)/d;float q=std::pow(std::pow(X,n)+std::pow(Y,n)+1e-9f,1/n);float k=std::pow(q,1-n);float gx=k*std::pow(X,n-1)/a,gy=k*std::pow(Y,n-1)/d;return (q-1)/std::max(std::hypot(gx,gy),.5f/std::max(a,d));}
// ------------------------------------------------------------------ 머리 (사진의 머리 좌표계: 1 = 사진 210화소, z=0 눈높이)
const float HS=.985f, BOW=16*PI/180, YAW=3.5f*PI/180;
const V3 HO(0,-.03f,2.86f);
inline V3 toHead(V3 p){V3 q=p-HO;float c=std::cos(YAW),s=std::sin(YAW);q=V3(c*q.x+s*q.y,-s*q.x+c*q.y,q.z);c=std::cos(BOW);s=std::sin(BOW);return V3(q.x,c*q.y+s*q.z,-s*q.y+c*q.z)/HS;}
inline V3 fromHead(V3 h,bool dir=false){V3 q=dir?h:h*HS;float c=std::cos(BOW),s=std::sin(BOW);q=V3(q.x,c*q.y-s*q.z,s*q.y+c*q.z);c=std::cos(YAW);s=std::sin(YAW);q=V3(c*q.x-s*q.y,s*q.x+c*q.y,q.z);return dir?q:q+HO;}
static Curve1 fW{{-.485f,.07f},{-.465f,.140f},{-.44f,.200f},{-.40f,.257f},{-.35f,.297f},{-.28f,.322f},{-.19f,.336f},{-.08f,.347f},{.02f,.350f},{.12f,.347f},{.22f,.340f},{.32f,.325f}};
static Curve1 fF{{-.485f,-.225f},{-.46f,-.280f},{-.43f,-.315f},{-.39f,-.338f},{-.34f,-.347f},{-.27f,-.352f},{-.19f,-.352f},{-.08f,-.350f},{.02f,-.350f},{.12f,-.358f},{.22f,-.358f},{.32f,-.345f}};
static Curve1 hairPhi{{0,.281f},{40,.281f},{49,.264f},{56,.215f},{62,.140f},{69,.045f},{75,-.030f},{80,-.01f},{86,.10f},{98,.13f},{110,.02f},{126,-.20f},{150,-.30f},{180,-.31f}};
inline float hairZ(V3 h){return hairPhi(std::fabs(std::atan2(h.x,-h.y))*180/PI);}
inline float sdSup(V3 p,V3 r,float n){float X=std::fabs(p.x)/r.x,Y=std::fabs(p.y)/r.y,Z=std::fabs(p.z)/r.z;float xy=std::sqrt(X*X+Y*Y);float q=std::pow(std::pow(xy,n)+std::pow(Z,n)+1e-9f,1/n);float k=std::pow(q,1-n);float gz=k*std::pow(Z,n-1)/r.z,gr=k*std::pow(xy,n-1)/r.x;return (q-1)/std::max(std::hypot(gz,gr),.5f/r.x);}
inline float skull(V3 h){float a=sdSup(h-V3(0,.015f,.14f),V3(.372f,.378f,.405f),2.55f),b=sdEll(h-V3(0,.035f,.470f),V3(.200f,.200f,.190f));return smin(a,b,.055f);}
inline float ears(V3 h){h.x=std::fabs(h.x);if(h.x<.25f||h.z>.25f||h.z<-.52f)return 1;
  static Chain rim({{0,.018f,-.030f,.010f},{0,-.055f,-.022f,.015f},{0,-.086f,.030f,.018f},{0,-.084f,.090f,.019f},{0,-.045f,.130f,.020f},{0,.020f,.136f,.021f},{0,.068f,.100f,.022f},{0,.087f,.025f,.022f},{0,.084f,-.08f,.021f},{0,.072f,-.19f,.021f},{0,.062f,-.30f,.022f},{0,.044f,-.375f,.024f},{0,.008f,-.398f,.024f},{0,-.022f,-.35f,.023f},{0,-.034f,-.27f,.021f},{0,-.046f,-.16f,.018f},{0,-.060f,-.08f,.014f}},10);
  static Chain anti({{0,-.02f,.085f,.010f},{0,.022f,.075f,.016f},{0,.040f,.02f,.018f},{0,.036f,-.06f,.017f},{0,.012f,-.115f,.014f},{0,-.014f,-.12f,.012f}});
  float flare=.352f+.030f*sstep(-.09f,.09f,h.y)+.012f*sstep(-.1f,-.35f,h.z);V3 q(h.x-flare,h.y,h.z);V3 s(q.x*.85f,q.y,q.z);
  float d=rim(V3(s.x-.010f,s.y,s.z)); V3 r1(q.x+.012f,q.y-.005f,q.z-.045f),r2(q.x+.010f,q.y-.018f,q.z+.22f);float plate=smin(sdEll(r1,V3(.026f,.085f,.115f)),sdEll(r2,V3(.042f,.066f,.205f)),.02f);
  d=smin(d,plate,.014f);d=smin(d,anti(V3(s.x-.004f,s.y,s.z)),.010f);d=smax(d,-sdEll(q-V3(.020f,-.028f,.010f),V3(.030f,.028f,.050f)),.012f);d=smax(d,-sdCap(q,V3(.040f,.018f,-.19f),V3(.044f,.012f,-.345f),.008f,.013f),.014f);return d;}
inline float faceDetail(float X,float z){ // 앞으로 나온 양(+) — 눈·눈썹·입·턱의 굴곡
  float x=std::fabs(X),h=0,s,t;auto G=[&](float cx,float cz,float sx,float sz){return std::exp(-((x-cx)/sx)*((x-cx)/sx)-((z-cz)/sz)*((z-cz)/sz));};
  static Line2 brow({{.030f,.030f},{.050f,.060f},{.082f,.090f},{.143f,.134f},{.200f,.158f},{.257f,.163f},{.310f,.142f},{.340f,.108f}});       // 눈썹: 코뿌리 → 관자놀이
  static Line2 crease({{.066f,-.006f},{.082f,.026f},{.116f,.058f},{.176f,.084f},{.245f,.087f},{.295f,.070f},{.325f,.048f}});
  static Line2 slit({{.086f,-.013f},{.120f,-.010f},{.152f,-.003f},{.210f,.010f},{.271f,.025f},{.325f,.036f}});
  static Line2 lowlid({{.092f,-.022f},{.130f,-.046f},{.195f,-.053f},{.262f,-.034f},{.310f,-.004f}});
  static Line2 mouth({{0,-.2915f},{.018f,-.2885f},{.045f,-.2835f},{.075f,-.2845f},{.105f,-.2825f}});
  h-=.030f*G(.175f,.045f,.135f,.066f)+.018f*G(.070f,.018f,.034f,.055f);                                                         // 눈확
  if(brow.q(x,z,.13f,s,t)){float w=sstep(0,.07f,t)*sstep(1,.80f,t);h+=w*(-.018f*sstep(-.002f,.014f,s)*sstep(.115f,.035f,s)+.0050f*std::exp(-(s/.011f)*(s/.011f)));}
  {float ex=(x-.200f)/.140f,ez=(z-.026f-.10f*(x-.200f))/(z>.026f+.10f*(x-.200f)?.070f:.060f),r=ex*ex+ez*ez;if(r<1)h+=.036f*std::pow(1-r,1.15f);}        // 눈두덩 아래 안구
  if(crease.q(x,z,.03f,s,t)){float w=sstep(0,.1f,t)*sstep(1,.8f,t);h-=.0035f*w*std::exp(-(s/.0070f)*(s/.0070f));}
  if(slit.q(x,z,.05f,s,t)){float w=sstep(-.02f,.24f,t)*sstep(1.02f,.80f,t);h-=w*(.0095f*std::exp(-(s/.0042f)*(s/.0042f))+.0085f*sstep(-.001f,.003f,s)*sstep(.060f,.012f,s));h+=w*.0025f*std::exp(-((s+.010f)/.008f)*((s+.010f)/.008f));}
  if(lowlid.q(x,z,.03f,s,t)){float w=sstep(0,.15f,t)*sstep(1,.8f,t);h-=.0018f*w*std::exp(-(s/.011f)*(s/.011f));}
  h+=.014f*G(.185f,-.185f,.115f,.110f);                                                                                          // 뺨
  h-=.0028f*std::exp(-(x/.013f)*(x/.013f))*sstep(-.198f,-.215f,z)*sstep(-.268f,-.250f,z);h+=.004f*G(.021f,-.232f,.010f,.022f);       // 인중
  h-=.012f*G(0,-.342f,.075f,.016f);h+=.018f*G(0,-.398f,.085f,.038f);h-=.006f*G(.122f,-.282f,.016f,.020f);                          // 입술 밑·턱·입꼬리
  if(mouth.q(x,z,.03f,s,t))h-=.013f*sstep(1.02f,.74f,t)*std::exp(-(s/.0048f)*(s/.0048f));
  {float q=std::hypot(X,z-.150f);h+=.0045f*std::exp(-std::pow((q-.024f)/.004f,2));}
  return h;}
inline float nose(V3 h){float x=std::fabs(h.x);V3 q(x,h.y,h.z);
  static Chain br({{0,-.318f,.070f,.040f},{0,-.338f,.000f,.042f},{0,-.368f,-.080f,.046f},{0,-.394f,-.155f,.050f}});float d=br(h);
  d=smin(d,sdEll(h-V3(0,-.398f,-.166f),V3(.044f,.046f,.036f)),.03f);d=smin(d,sdEll(q-V3(.052f,-.358f,-.170f),V3(.034f,.044f,.030f)),.034f);
  d=smax(d,-(h.z+.196f+.10f*(h.y+.39f)),.014f);d=smax(d,-sdEll(q-V3(.030f,-.385f,-.200f),V3(.017f,.022f,.013f)),.008f);return d;}
inline float lips(V3 h){float x=std::fabs(h.x);V3 q(x,h.y,h.z);
  auto rot=[](V3 p,float a){float c=std::cos(a),s=std::sin(a);return V3(c*p.x+s*p.z,p.y,-s*p.x+c*p.z);};
  float u=sdEll(rot(q-V3(.046f,-.345f,-.2695f),-.16f),V3(.065f,.042f,.0245f));u=smax(u,-sdCap(h,V3(0,-.42f,-.2425f),V3(0,-.34f,-.2425f),.0070f,.0070f),.012f);
  float l=sdEll(rot(q-V3(.034f,-.340f,-.3060f),.12f),V3(.058f,.044f,.0275f));l=smin(l,sdEll(h-V3(0,-.343f,-.3065f),V3(.045f,.041f,.0245f)),.022f);return std::min(u,l);}
inline float head(V3 h,bool hairCap=true){float a=fW(h.z),f=fF(h.z);
  float d=loft(V3(h.x,h.y,h.z),a,h.y<.02f?f:-.33f,h.y<.02f?-f+.04f:mix(.30f,.37f,sstep(-.40f,-.05f,h.z)),2.25f);d=smax(d,h.z-.40f,.06f);d=smax(d,-.476f-h.z,.05f);d*=.93f;
  float fr=sstep(-.12f,-.24f,h.y);
  d=smin(d,lips(h),.012f);if(fr>0&&std::fabs(d)<.12f)d-=faceDetail(h.x,h.z)*fr*sstep(.345f,.30f,std::fabs(h.x));
  d=smin(d,nose(h),.030f);
  d=smin(d,ears(h),.022f);
  if(hairCap){float hz=hairZ(h);float k=skull(h);float cut=(hz-h.z)*.8f;d=smin(d,smax(k,cut,.02f),.012f);}
  return d;}
// ------------------------------------------------------------------ 몸
static Curve1 tA{{-.10f,.70f},{.20f,.72f},{.50f,.70f},{.80f,.645f},{1.0f,.605f},{1.15f,.600f},{1.40f,.630f},{1.70f,.680f},{1.90f,.705f},{2.05f,.70f},{2.20f,.62f},{2.32f,.46f},{2.42f,.33f}};
static Curve1 tF{{-.10f,-.30f},{.20f,-.38f},{.50f,-.44f},{.80f,-.475f},{1.0f,-.490f},{1.2f,-.478f},{1.40f,-.462f},{1.60f,-.470f},{1.75f,-.460f},{1.90f,-.405f},{2.05f,-.325f},{2.20f,-.235f},{2.32f,-.185f},{2.42f,-.17f}};
static Curve1 tB{{-.10f,.50f},{.10f,.55f},{.40f,.55f},{.70f,.515f},{1.0f,.475f},{1.40f,.475f},{1.70f,.485f},{1.95f,.460f},{2.15f,.38f},{2.30f,.30f},{2.42f,.25f}};
inline float torso(V3 p){float z=clampf(p.z,-.1f,2.42f);float d=loft(p,tA(z),tF(z),tB(z),2.5f)*.92f;d=smax(d,p.z-2.40f,.08f);
  for(int s:{-1,1}){V3 q(p.x-s*.325f,p.y+.235f,p.z-1.745f);d=smin(d,sdEll(q,V3(.350f,.238f,.260f)),.17f);}                     // 가슴
  d=smin(d,sdEll(p-V3(0,-.14f,1.02f),V3(.46f,.372f,.30f)),.10f);return d;}                                                  // 배
struct Seg{Chain c;Seg(std::initializer_list<std::array<float,4>>l,int s=6):c(l,s){}};
inline float armR(V3 p){static Chain c({{-.60f,.06f,2.06f,.235f},{-.80f,.05f,1.95f,.250f},{-.880f,.03f,1.72f,.212f},{-.888f,-.01f,1.35f,.190f},{-.885f,-.07f,1.02f,.198f},{-.890f,-.42f,.880f,.196f},{-.898f,-.80f,.760f,.170f},{-.905f,-1.10f,.655f,.146f},{-.905f,-1.22f,.600f,.140f}},20);return c.cull(p,.3f);}
inline float handR(V3 p){V3 b(-.90f,-1.33f,.40f);if(len(p-b)>.62f)return len(p-b)-.45f;
  M34 m=rotAxis({1,0,0},.62f);m.T=V3(-.903f,-1.315f,.545f);float d=sdBox(m.ipt(p),V3(.138f,.185f,.060f),.055f);d=smin(d,sdCap(p,V3(-.905f,-1.16f,.625f),V3(-.903f,-1.30f,.55f),.132f,.105f),.07f);
  static Chain f[4]={Chain({{-.995f,-1.405f,.500f,.040f},{-1.000f,-1.468f,.425f,.040f},{-.990f,-1.490f,.345f,.035f},{-.976f,-1.478f,.280f,.028f}}),
    Chain({{-.935f,-1.420f,.500f,.043f},{-.937f,-1.492f,.415f,.043f},{-.928f,-1.520f,.320f,.037f},{-.918f,-1.510f,.245f,.030f}}),
    Chain({{-.872f,-1.422f,.500f,.043f},{-.869f,-1.496f,.412f,.043f},{-.863f,-1.525f,.312f,.037f},{-.858f,-1.515f,.232f,.030f}}),
    Chain({{-.808f,-1.408f,.505f,.042f},{-.799f,-1.476f,.420f,.042f},{-.796f,-1.503f,.325f,.036f},{-.800f,-1.494f,.250f,.030f}})};
  float g=1e9f;for(auto&c:f)g=smin(g,c(p),.010f);d=smin(d,g,.030f);static Chain th({{-.785f,-1.20f,.575f,.052f},{-.742f,-1.300f,.500f,.047f},{-.720f,-1.375f,.420f,.041f},{-.722f,-1.415f,.350f,.033f}});d=smin(d,th(p),.030f);return d;}
inline float armL(V3 p){static Chain c({{.60f,.06f,2.06f,.240f},{.80f,.05f,1.94f,.258f},{.872f,.03f,1.70f,.228f},{.885f,-.01f,1.35f,.215f},{.875f,-.08f,1.02f,.222f},{.700f,-.34f,.900f,.212f},{.500f,-.56f,.835f,.180f},{.330f,-.70f,.805f,.140f}},20);return c.cull(p,.3f);}
inline float handL(V3 p){V3 b(-.10f,-.80f,.80f);if(len(p-b)>.75f)return len(p-b)-.6f;
  float d=sdCap(p,V3(.34f,-.70f,.80f),V3(.17f,-.755f,.775f),.112f,.095f);M34 m=rotAxis({0,0,1},-.10f);m.T=V3(.020f,-.790f,.755f);d=smin(d,sdBox(m.ipt(p),V3(.165f,.125f,.052f),.050f),.06f);
  d=smax(d,-sdEll(p-V3(.00f,-.785f,.832f),V3(.12f,.075f,.035f)),.03f);                                                         // 오목한 손바닥
  static Chain f[4]={Chain({{-.120f,-.895f,.755f,.040f},{-.225f,-.925f,.752f,.039f},{-.330f,-.920f,.775f,.035f},{-.400f,-.905f,.805f,.028f}}),
    Chain({{-.135f,-.835f,.758f,.041f},{-.255f,-.860f,.756f,.041f},{-.375f,-.855f,.782f,.037f},{-.450f,-.840f,.820f,.029f}}),
    Chain({{-.135f,-.770f,.762f,.041f},{-.260f,-.785f,.762f,.041f},{-.385f,-.780f,.792f,.037f},{-.458f,-.768f,.832f,.029f}}),
    Chain({{-.120f,-.705f,.768f,.040f},{-.235f,-.712f,.770f,.039f},{-.345f,-.708f,.802f,.035f},{-.410f,-.700f,.840f,.028f}})};
  float g=1e9f;for(auto&c:f)g=smin(g,c(p),.009f);d=smin(d,g,.026f);static Chain th({{.150f,-.860f,.790f,.056f},{.050f,-.905f,.835f,.050f},{-.070f,-.905f,.858f,.044f},{-.175f,-.885f,.862f,.034f}});return smin(d,th(p),.030f);}
inline float legs(V3 p){ if(p.z>1.2f)return p.z-.9f;
  static Chain rt({{-.42f,.10f,.30f,.40f},{-.80f,-.35f,.30f,.385f},{-1.13f,-.82f,.265f,.355f}},24),lt({{.42f,.10f,.30f,.40f},{.80f,-.35f,.27f,.380f},{1.12f,-.84f,.225f,.345f}},24);
  static Chain ls({{1.12f,-.90f,.215f,.325f},{.78f,-1.08f,.230f,.230f},{.42f,-1.13f,.250f,.200f},{.05f,-1.10f,.230f,.180f},{-.30f,-1.02f,.20f,.16f}},20);      // 왼 정강이(아래)
  static Chain rs({{-1.13f,-.88f,.290f,.330f},{-.76f,-1.02f,.345f,.250f},{-.38f,-1.075f,.405f,.215f},{-.05f,-1.075f,.470f,.180f},{.12f,-1.055f,.510f,.150f}},20);   // 오른 정강이(위)
  float a=smin(rt(p),lt(p),.10f);a=smin(a,sdEll(p-V3(0,.16f,.22f),V3(.86f,.52f,.50f)),.28f);float lap=sdEll(p-V3(0,-.42f,.36f),V3(.80f,.55f,.32f));a=smin(a,lap,.14f);a=smin(a,ls(p),.055f);return smin(a,rs(p),.035f);}
inline float footR(V3 p){V3 b(.55f,-1.0f,.50f);if(len(p-b)>.85f)return len(p-b)-.65f;                                                 // 왼 허벅지 위에 올린 오른발(발바닥이 위)
  static Chain c({{.05f,-1.055f,.515f,.152f},{.20f,-1.045f,.520f,.128f},{.42f,-1.040f,.540f,.106f},{.62f,-1.030f,.560f,.106f},{.76f,-1.015f,.572f,.080f}},16);V3 q(p.x,p.y,p.z);float d=c(q);d=smin(d,sdEll(p-V3(.60f,-.93f,.570f),V3(.25f,.125f,.078f)),.06f);
  static float T[5][5]={{.930f,-1.050f,.500f,.054f,.092f},{.950f,-.968f,.528f,.042f,.076f},{.930f,-.905f,.540f,.038f,.070f},{.895f,-.850f,.545f,.035f,.064f},{.850f,-.802f,.545f,.032f,.058f}};
  for(auto&t:T)d=smin(d,sdEll(p-V3(t[0]-.045f,t[1],t[2]+.068f),V3(t[4],t[3]*.90f,t[3])),.010f);return d;}
inline float neck(V3 p){static Chain c({{0,.06f,2.24f,.285f},{0,.045f,2.42f,.252f},{0,.02f,2.62f,.262f}});return c.cull(p,.3f);}
struct Fold{Line2 l;float w,A,ymax,g;};                                                                                   // 곡선, 폭(m), 높이(m), 유효 깊이 한계, 윗골 깊이
static vector<Fold>& folds(){static vector<Fold> F={
  // 가슴·배를 가로지르는 가사 주름
  {Line2({{378,498},{392,508},{414,511.5f},{432,511},{450,508},{470,502},{490,494},{508,481}}),.015f,.019f,.10f,.6f},{Line2({{418,500},{428,496},{440,491.5f},{456,486}}),.011f,.010f,.0f,.5f},
  {Line2({{380,523},{392,535},{408,543},{428,545.5f},{445,543},{460,539},{480,530},{500,518},{516,506}}),.0145f,.018f,.10f,.6f},{Line2({{388,543},{402,555},{420,561.5f},{438,562},{455,558},{475,549},{495,538},{512,526},{532,508}}),.0145f,.018f,.10f,.6f},
  {Line2({{388,564},{402,575},{418,581},{435,582},{452,580},{470,574},{490,564},{510,551},{526,537},{538,524}}),.0145f,.018f,.10f,.6f},{Line2({{386,600},{400,613},{417,622},{435,627},{455,627},{475,624},{495,618},{512,610}}),.014f,.015f,.05f,.6f},
  {Line2({{380,640},{400,650},{430,658},{465,661},{500,658},{535,650}}),.016f,.012f,-.2f,.5f},
  // 왼어깨와 소매
  {Line2({{628,338},{640,365},{650,390},{656,415},{658,436},{655,462},{650,490}}),.012f,.012f,.12f,.9f},{Line2({{612,345},{612,372},{608,402},{598,440},{585,470}}),.013f,.007f,-.05f,.5f},
  {Line2({{668,440},{665,480},{660,520},{656,555},{651,580}}),.012f,.013f,.10f,.7f},{Line2({{692,420},{690,465},{684,500},{676,530},{667,560},{657,580}}),.012f,.014f,.10f,.8f},{Line2({{711,430},{708,478},{702,510},{692,540},{679,565},{664,582}}),.012f,.013f,.15f,.7f},{Line2({{723,500},{719,540},{709,563},{692,577},{668,587}}),.013f,.013f,.15f,.7f},
  {Line2({{655,599},{685,605},{706,608.5f},{728,607}}),.012f,.012f,.15f,1.f},{Line2({{622,618},{650,625},{680,630},{702,630},{724,625}}),.013f,.015f,.1f,.6f},{Line2({{602,624},{630,628},{655,637},{682,646},{714,647}}),.013f,.016f,.1f,.6f},{Line2({{596,628},{620,638},{645,650},{670,661},{694,669}}),.013f,.016f,.05f,.6f},{Line2({{588,632},{610,643},{630,658},{650,674},{673,689}}),.013f,.015f,.0f,.6f},{Line2({{577,636},{600,651},{620,669},{640,685},{662,698}}),.013f,.014f,.0f,.6f},
  // 소맷부리 단
  {Line2({{554,650},{563,644.5f},{578,650},{592,662},{607,677},{622,689},{640,698},{668,703}}),.011f,.017f,-.3f,1.4f},{Line2({{546,653},{560,651.5f},{577,662},{590,675},{605,686},{625,700},{650,711},{702,723}}),.011f,.017f,-.3f,1.4f},{Line2({{532,658},{547,658.5f},{562,668},{573,681},{580,693},{593,707},{612,718},{645,725}}),.011f,.015f,-.3f,1.2f},
  // 오른 정강이
  {Line2({{338,776},{346,797},{354,817},{366,839},{384,863}}),.014f,.018f,-.6f,.7f},{Line2({{350,770},{361,794},{374,818},{392,840},{420,861}}),.014f,.018f,-.6f,.7f},{Line2({{366,762},{377,786},{393,808},{413,827},{436,841}}),.014f,.019f,-.6f,.7f},{Line2({{392,750},{397,773},{411,797},{431,818},{452,832},{472,836}}),.014f,.019f,-.6f,.7f},
  // 왼 정강이와 무릎
  {Line2({{586,784},{577,811},{560,836}}),.013f,.015f,-.6f,.7f},{Line2({{616,783},{608,807},{594,828},{574,845}}),.013f,.016f,-.6f,.7f},{Line2({{642,784},{636,806},{622,832},{598,858}}),.013f,.016f,-.6f,.7f},{Line2({{674,788},{663,816},{648,842},{626,870}}),.013f,.016f,-.6f,.7f},{Line2({{676,784},{700,794},{717,808},{727,826},{728,848},{722,866}}),.014f,.013f,-.6f,.7f},{Line2({{700,782},{726,796},{746,812},{758,830},{762,852},{758,872}}),.014f,.012f,-.6f,.7f},{Line2({{740,784},{768,800},{788,820},{797,845},{796,868}}),.015f,.009f,-.6f,.6f},
  {Line2({{262,742},{290,752},{325,752},{372,752},{402,748}}),.012f,.010f,-.5f,.6f}};return F;}
static Line2 collar({{600,285},{588,294},{584,312},{580.5f,340},{573,366},{563,391},{552,416},{540,440},{525,461},{508,480},{490,493.5f},{470,501},{450,506},{428,508.5f},{404,505},{380,490},{362,470}},8);
static vector<Line2>& neckL(){static vector<Line2> N={Line2({{462,296},{490,306},{520,307.5f},{548,302},{572,290}}),Line2({{458,312},{485,322},{516,324},{545,318},{572,304}}),Line2({{460,328},{490,339},{518,341},{546,336},{570,322}})};return N;}
inline float body(V3 p){
  float ar=armR(p),hr=handR(p),hl=handL(p),ft=footR(p),nk=neck(p);
  float tr=torso(p),al=armL(p),lg=legs(p);
  float cloth=smin(smin(tr,al,.055f),lg,.16f);                                 // 가사에 덮인 부분
  float u,v,d;cam.uv(p,u,v,d);float px=d/cam.f;                                    // 화소당 미터
  if(cloth<.13f&&cloth>-.13f){
    // 드러난 오른 가슴·어깨 쪽은 가사 두께만큼 얇다
    float s=0,t,cl=1;if(p.z>1.15f&&p.x<.75f){if(p.y<.05f){if(collar.q(u,v,400,s,t))cl=sstep(-.004f,.010f,s*px*-1);}else{float k=(p.x-.30f)*.72f-(p.z-2.25f)*.70f+(-.0f);cl=sstep(-.01f,.02f,k);}}
    cloth-=.021f*cl;if(p.z>1.15f&&p.y<.05f&&collar.q(u,v,30,s,t))cloth-=.006f*std::exp(-std::pow((-s*px-.018f)/.013f,2));
    for(auto&F:folds()){if(p.y>F.ymax)continue;float m=F.w*4.5f/px;if(!F.l.q(u,v,m,s,t))continue;float q=s*px;float e=sstep(-.02f,.26f,t)*sstep(1.02f,.66f,t);float r=std::exp(-(q/F.w)*(q/F.w));float g=std::exp(-std::pow((q+F.w*1.9f)/(F.w*1.5f),2));cloth-=e*F.A*(r-(F.A>0?F.g*.55f*g:0));}
  }
  float bare=smin(ar,hr,.045f);
  {float s,t;V3 q=p;if(nk<.1f&&p.y<.12f)for(auto&L:neckL())if(L.q(u,v,14,s,t))nk+=.011f*sstep(0,.12f,t)*sstep(1,.88f,t)*std::exp(-std::pow(s*px/.010f,2));(void)q;}
  float dd=smin(cloth,bare,p.z>1.25f?mix(.045f,.11f,sstep(1.45f,1.95f,p.z)):.028f);dd=smin(dd,nk,.09f);
  // 오른 소매가 없는 팔의 팔꿈치 주름
  dd=smin(dd,hl,.012f);dd=smin(dd,ft,.020f);
  for(int k:{-1,1}){V3 q=p-V3(k*.415f,-.497f,1.70f);if(len(q)<.1f&&k<0)dd=smin(dd,sdEll(q,V3(.018f,.022f,.018f)),.010f);}
  return smax(dd,-.08f-p.z,.012f);}
// 백호(수정)와 둘레 테
inline Mesh urna(){Mesh m;V3 c(0,-.372f,.150f);m=meshSdf([&](V3 p){return len(p-c)-.0185f;},c-V3(.03f),c+V3(.03f),.003f);for(auto&q:m.p)q=fromHead(q);for(auto&q:m.n)q=fromHead(q,true);return m;}
// 무릎 앞에 부채꼴로 펼쳐진 옷자락
inline float fan(V3 p){if(p.z>.5f||p.y>-.55f||p.y<-1.85f||std::fabs(p.x)>1.25f)return .25f;float ax=p.x,ay=-(p.y+.62f);float r=std::hypot(ax,ay),th=std::atan2(ax,ay);const float TH=1.02f;const int n=7;float q=clampf((th/TH*.5f+.5f)*n,0,n-.001f);
  static const float B[8]={0,.98f,1.93f,2.95f,4.25f,5.25f,6.15f,7};int id=0;while(id<6&&q>B[id+1])id++;float fr=(q-B[id])/(B[id+1]-B[id]);float m=std::sin(PI*fr);
  float tt=th/TH;float R=mix(.835f,1.01f,tt*tt)-.030f+.055f*std::pow(std::max(m,0.f),.6f);float g=sstep(.32f,.86f,r);
  float hgt=mix(.170f,.035f,sstep(.38f,.86f,r))+.030f*g*std::pow(std::max(m,0.f),.8f)+.006f*g*std::cos(6*PI*fr)*m;
  float d=smax(smax((p.z+.08f-hgt)*.82f,(r-R)*.9f,.022f),(std::fabs(th)-TH)*r,.02f);
  float e=std::min(fr,1-fr)*(B[id+1]-B[id])/n*2*TH*r;d+=.020f*g*std::exp(-(e/.012f)*(e/.012f));                                    // 주름 골
  if(r>.6f){float a=(B[id]/n*2-1)*TH+.03f;V3 c((R+.0f)*std::sin(a)*.985f,-.62f-(R)*std::cos(a)*.985f,-.055f);if(id>0){float w=len(p-c);d=smin(d,w-.034f,.02f);d=smax(d,-(w-.014f),.008f);}}             // 끝이 말린 고리
  return smax(d,-.08f-p.z,.01f);}
inline float full(V3 p){float h=1e9f;V3 c=p-HO;if(dot(c,c)<1.1f)h=head(toHead(p))*HS;float b=body(p);float d=h<1e8f?smin(b,h,.028f):b;d=smin(d,fan(p),.012f);return d;}
// 나발 하나: 달팽이처럼 말린 머리카락
inline Mesh curl(float r,float phase){Mesh m;const int R=9,T=26;m.p.push_back({0,0,r*.98f});for(int i=1;i<=R;i++)for(int j=0;j<T;j++){float q=float(i)/R,t=2*PI*j/T;float sp=std::cos(t+phase+2*PI*2.05f*q);float h=.98f*std::pow(std::max(0.f,1-q*q*q),.55f)+.115f*sp*sstep(0,.25f,q)*sstep(1.05f,.8f,q);if(i==R)h=-1.5f;m.p.push_back({r*q*std::cos(t),r*q*std::sin(t),r*h});}
  for(int j=0;j<T;j++){for(uint32_t k:{0u,uint32_t(1+j),uint32_t(1+(j+1)%T)})m.f.push_back(k);for(int i=1;i<R;i++){uint32_t a=1+(i-1)*T+j,b=1+i*T+j,c=1+i*T+(j+1)%T,d=1+(i-1)*T+(j+1)%T;for(uint32_t k:{a,b,c,a,c,d})m.f.push_back(k);}}m.smoothNormals();return m;}
inline Mesh hair(){Mesh H;vector<V3> C;const float P=.0585f;V3 ctr(0,.015f,.20f);auto hit=[&](V3 d){float a=.1f,b=.9f;for(int i=0;i<40;i++){float m=(a+b)/2;(skull(ctr+d*m)>0?b:a)=m;}for(int i=0;i<30&&head(ctr+d*a)>.001f;i++)a-=.002f;return ctr+d*a;};   // 머리선 가까이에서는 얼굴 면까지 내려앉힌다
  auto ok=[&](V3 q){return q.z>hairZ(q)-.004f&&!(ears(q)<.012f);};
  // 머리선 첫 줄
  {vector<V3> L;for(int i=0;i<=1440;i++){float a=(-180+i*.25f)*PI/180;V3 best;float bz=1e9f;for(int k=0;k<200;k++){float t=k*.0125f;V3 d(std::sin(t)*std::sin(a),-std::sin(t)*std::cos(a),std::cos(t));if(t>2.6f)break;V3 q=hit(d);float e=std::fabs(q.z-hairZ(q)-.014f);if(e<bz){bz=e;best=q;}}L.push_back(best);}
    float acc=0;C.push_back(L[0]);for(size_t i=1;i<L.size();i++){acc+=len(L[i]-L[i-1]);if(acc>=P){C.push_back(L[i]);acc=0;}}}
  float t=0;int row=0;while(t<2.6f){float r=std::sin(t);V3 q0=hit(V3(0,-std::sin(t),std::cos(t)));float rad=0;for(int k=0;k<24;k++){float a=k*PI/12;V3 q=hit(V3(r*std::sin(a),-r*std::cos(a),std::cos(t)));rad+=std::hypot(q.x,q.y-ctr.y)/24;}int m=std::max(1,(int)std::lround(2*PI*rad/P));for(int j=0;j<m;j++){float a=2*PI*(j+.5f*(row&1))/m;V3 q=hit(V3(r*std::sin(a),-r*std::cos(a),std::cos(t)));if(!ok(q))continue;bool far=true;for(auto&c:C)if(len(c-q)<P*.80f){far=false;break;}if(far)C.push_back(q);}
    float R=len(q0-ctr);t+=P*.88f/R;row++;}
  Rng g(5);Sdf S=[](V3 p){return skull(p);};int n=0;for(auto&c:C){if(ears(c)<.010f)continue;V3 N=norm(sdGrad(S,c,.002f));V3 a=norm(cross(std::fabs(N.z)<.9f?V3(0,0,1):V3(1,0,0),N)),b=cross(N,a);Mesh m=curl(.0325f,g.f()*6.28f);for(size_t i=0;i<m.p.size();i++){V3 q=m.p[i];V3 w=c+N*.002f+a*q.x+b*q.y+N*q.z*.92f;m.p[i]=fromHead(w);V3 k=m.n[i];m.n[i]=fromHead(a*k.x+b*k.y+N*k.z,true);}H.add(m);n++;}
  printf("나발 %d개\n",n);return H;}
}
