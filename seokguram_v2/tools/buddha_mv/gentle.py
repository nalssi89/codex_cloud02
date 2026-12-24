"""얼굴을 (x,z) 높이맵으로 펴서 굴곡을 다듬는다: 큰 형태는 도톰하게, 중간 골은 얕게, 가는 선은 그대로"""
import numpy as np; from scipy import ndimage as nd; from scipy.interpolate import griddata; from PIL import Image
Z=dict(np.load('final2_raw.npz')); C=np.load('curls.npz'); a=float(C['yaw']); XM=-.0105; PV=np.array([XM,.309,0]); c,s=np.cos(a),np.sin(a); RY=np.array([[c,s,0],[-s,c,0],[0,0,1]])
if 'VH0' in Z and 0: Z['VH']=Z['VH0']
V0=Z['VH'].astype(float); V=(V0-PV)@RY.T+PV; h=.00025; gx=np.arange(-.052,.0521,h); gz=np.arange(.352,.466,h); GX,GZ=np.meshgrid(gx,gz)
f=(V[:,1]<.306)&(V[:,2]>.35)&(V[:,2]<.468); q=V[f]; ix=np.round((q[:,0]-XM-gx[0])/h).astype(int); iz=np.round((q[:,2]-gz[0])/h).astype(int); ok=(ix>=0)&(iz>=0)&(ix<len(gx))&(iz<len(gz)); Y=np.full(GX.shape,np.inf); np.minimum.at(Y,(iz[ok],ix[ok]),q[ok,1]); bad=~np.isfinite(Y); ii=nd.distance_transform_edt(bad,return_indices=True)[1]; Y=Y[ii[0],ii[1]]; Y=nd.gaussian_filter(nd.median_filter(Y,5),1); Y=(Y+Y[:,::-1])/2
g=lambda x,z,sx,sz:np.exp(-((np.abs(GX)-x)/sx)**2-((GZ-z)/sz)**2); G=lambda A,sg:nd.gaussian_filter(A,sg/h,mode='nearest'); st=lambda a,b,t:(lambda u:u*u*(3-2*u))(np.clip((t-a)/(b-a),0,1))
S1=G(Y,.0011); S2=G(Y,.0085); mid=S1-S2; fine=Y-S1
gm=.30+.42*g(0,.415,.0085,.020)+.35*g(0,.3925,.015,.0065)+.22*g(.019,.4285,.013,.0065); gm=np.minimum(gm,.8)
full=-.0030*g(.021,.398,.013,.016)-.0016*g(0,.374,.013,.009)+.0*GX                                  # 도톰한 뺨과 턱
soft=1-.75*g(.0145,.402,.0045,.013)-.8*g(.0205,.3815,.0065,.0085)-.45*g(.0065,.4405,.005,.006); cor=np.clip(1.5*np.maximum.reduce([g(.0178,.3925,.0036,.0050),g(.0190,.3870,.0042,.0055),g(.0200,.3800,.0055,.0070)]),0,1); soft=np.clip(soft-1.2*cor-1.0*g(.0215,.3815,.0060,.0085),.0,1); gm=gm*(1-.85*cor)                                                                     # 코 옆 팔자 골은 가는 선도 약하게
N=S2+np.where(mid>0,mid*gm*.75,mid*gm)+fine*.85*soft+full
N+=.145*(.445-GZ)*st(.349,.374,GZ)                                                                    # 고개를 살짝 숙인 각도: 턱을 뒤로
e=np.hypot(GX/.0425,(GZ-.404)/.0385); N+=.019*st(.80,1.25,e)*st(.412,.392,GZ)*st(.350,.366,GZ)                       # 둥근 턱선
w=st(.0455,.034,np.abs(GX))*st(.3525,.358,GZ)*st(.4585,.450,GZ)
np.save('Yg.npy',Y); dY=(N-Y)*w; dv=nd.map_coordinates(dY,[(V[:,2]-gz[0])/h,(V[:,0]-XM-gx[0])/h],order=1,mode='constant'); front=np.clip((.303-V[:,1])/.012,0,1); sp=lambda A:nd.map_coordinates(A,[(V[:,2]-gz[0])/h,(V[:,0]-XM-gx[0])/h],order=1,mode='nearest'); V[:,1]+=dv*front-(V[:,1]-sp(Y))*sp(G(cor,.0006))*front*(np.abs(V[:,0]-XM)<.03)*(np.abs(V[:,1]-sp(Y))<.006)      # 격자보다 가는 홈까지 메운다
Z['VH0']=V0; Z['VH']=(V-PV)@RY+PV; np.savez('final2.npz',**Z); u=C['urna'].copy(); uc=(u-PV)@RY.T+PV; k0=int(round((uc[2]-gz[0])/h)); uc[1]=N[k0,len(gx)//2]*1.0+.0003; np.savez('curls.npz',C=C['C'],N=C['N'],yaw=C['yaw'],urna=(uc-PV)@RY+PV)
def shade(A,l): zx=np.gradient(A,axis=1)/h; zz=np.gradient(A,axis=0)/h; n=np.stack([zx,-np.ones_like(A)*1.,zz],-1); n/=np.linalg.norm(n,axis=-1)[...,None]; l=np.array(l,float); l/=np.linalg.norm(l); return np.clip((n@l),0,1)**.8
Fi=Y+(N-Y)*w; R=[]
for A in (Y,Fi):
    for l in ((-.6,-1,-.15),(-.5,-1,.6)): R.append(Image.fromarray((shade(A,l)[::-1]*255).astype('uint8')).resize((420,460)))
W=Image.new('L',(1680,460)); [W.paste(r,(420*i,0)) for i,r in enumerate(R)]; W.save('vg.png')
