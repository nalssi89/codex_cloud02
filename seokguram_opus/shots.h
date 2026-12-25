// 30초 연출: 카메라 길, 돌이 날아오는 시각, 조명 분위기
struct Mood{float key=1,sun=1,ring=1,sky=1,expo=1,fade=1,vol=0,ind=.56f;};
static V3 AZ(float deg,float r,float z,float cy=-1.6f){float a=deg*PI/180;return {r*std::cos(a),cy+r*std::sin(a),z};}
static const V3 HEAD(0,BUDY-.10f,PED+.08f+2.80f);
static vector<Shot> SHOTS={
  {0,3.4f,false,{{0,HEAD+V3(-1.25f,-2.45f,-.12f),HEAD+V3(.46f,0,.06f),1.12f},{3.4f,HEAD+V3(-.95f,-2.40f,-.02f),HEAD+V3(.45f,0,.06f),1.20f}},.008f},                                  // 어둠 속의 얼굴, 제목
  {3.4f,14.4f,true,{{0,AZ(-118,13.0f,7.0f),V3(0,-.3f,1.7f),1.16f},{3.6f,AZ(-100,14.0f,8.0f),V3(0,-.7f,2.4f),1.06f},{7.2f,AZ(-72,17.5f,11.4f),V3(0,-1.0f,5.0f),.98f},{9.4f,AZ(-57,18.6f,14.0f),V3(0,-.9f,5.7f),1.02f},{11.f,AZ(-49,18.9f,15.6f),V3(0,-.8f,5.6f),1.05f}},0},  // 돌이 모여 석굴이 된다
  {14.4f,19.4f,false,{{0,V3(-.35f,-10.0f,1.80f),V3(0,0,2.75f),.76f},{1.1f,V3(-.30f,-9.0f,1.80f),V3(0,0,2.85f),.76f},{3.1f,V3(-.12f,-5.9f,1.90f),V3(0,0,3.15f),.78f},{5.f,V3(0,-3.75f,2.30f),V3(0,.4f,3.72f),.76f}},0},                 // 전실에서 주실로
  {19.4f,22.4f,false,{{0,V3(-2.12f,.72f,2.30f),V3(-1.45f,3.30f,2.46f),.72f},{3.f,V3(-1.62f,1.22f,2.42f),V3(-.24f,3.62f,2.58f),.84f}},0},                                            // 벽의 부조
  {22.4f,26.4f,false,{{0,HEAD+V3(1.95f,-2.75f,-.75f),HEAD+V3(0,0,-.55f),.74f},{4.f,HEAD+V3(.42f,-2.55f,-.22f),HEAD+V3(0,0,.06f),1.16f}},.005f},                                   // 본존불
  {26.4f,28.2f,false,{{0,V3(-.9f,-1.9f,2.6f),V3(0,1.9f,6.1f),.62f},{1.8f,V3(-.7f,-1.7f,2.7f),V3(0,.9f,8.2f),.62f}},0},                                                              // 돔과 천개석
  {28.2f,30.01f,false,{{0,V3(0,-4.7f,2.30f),V3(0,.4f,3.22f),.80f},{1.8f,V3(0,-6.3f,2.15f),V3(0,.4f,3.00f),.86f}},0}};
static Mood mood(const Shot&s,float t){Mood m;float l=t-s.t0,r=s.t1-t;if(s.asmb){m.key=1;m.sky=1;m.expo=.95f;m.fade=sstep(0,.45f,l)*sstep(0,.35f,r);return m;}
  m.key=1;m.ring=1;m.sun=1;m.sky=1;m.vol=.006f;m.expo=1.f;
  if(s.t0<.1f){m.key=.10f+.90f*sstep(.2f,2.6f,l);m.ring=.10f+.5f*sstep(.8f,3.f,l);m.sun=.0f;m.sky=.2f;m.vol=0;m.fade=sstep(0,.8f,l)*sstep(0,.35f,r);}
  else if(s.t0<14.5f)m.fade=sstep(-.05f,.28f,l);else if(s.t0>19&&s.t0<20){m.ring=3.6f;m.ind=.42f;m.expo=1.08f;}else if(s.t0>28)m.fade=sstep(0,.75f,r);
  return m;}
// 부재마다 날아오는 시각 (조립 장면 안의 초)
static bool place(const Stone&s,float t,M34&x,float&a){static const float T[13][3]={{-9,-9,1},{.1f,1.9f,1.f},{1.5f,2.7f,1.2f},{.2f,1.9f,.8f},{2.3f,4.6f,.95f},{4.1f,5.4f,.9f},{4.6f,6.1f,.9f},{5.1f,7.0f,.95f},{6.3f,7.2f,.9f},{6.9f,8.9f,.85f},{7.7f,9.3f,.75f},{7.9f,9.2f,.9f},{0,0,0}};
  int k=s.stage==CAP?11:s.stage==ROOF?12:s.stage;float b=T[std::min(k,11)][0],e=T[std::min(k,11)][1],d=T[std::min(k,11)][2];if(s.stage==FLOOR){a=1;return true;}if(s.stage==CAP){b=9.0f;e=10.0f;d=1.f;}if(s.stage==ROOF){b=7.4f;e=8.8f;d=.9f;}
  float st=b+(e-b-d)*clampf(s.ord,0,1),u=(t-st)/d;if(u<=0){a=0;return false;}if(u>=1){a=1;return true;}a=sstep(0,.30f,u);float q=1-std::pow(1-u,3.f);float w=1-q;x.T=s.from*w;
  V3 ax=norm(V3(std::sin(s.seed*40),std::cos(s.seed*31),.35f*std::sin(s.seed*77)));float ang=(s.stage==BUDDHA||s.stage==PEDESTAL)?0:.42f*w;M34 R=rotAxis(ax,ang);V3 c=s.c;R.T=c-R.dir(c)+x.T;x=R;return true;}
