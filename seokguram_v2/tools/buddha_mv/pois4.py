import numpy as np,sys; from scipy import ndimage as nd; from PIL import Image; import trimesh
np.seterr(all='ignore'); Z=np.load('al3.npz'); n=str(Z['names']).split(','); D,Mk,E,K,me=Z['depth'].astype(np.float64),Z['mask'],Z['ext'],Z['K'],Z['me']; N=len(n); s=D.shape[1]; W=np.array([dict(a=1,b=.95,c=.62,e=.4,f=.5,g=.72,h=.72)[a[0]] for a in n]); cl=np.load('cloud.npz'); up=cl['up']; c0=cl['c0']
def proj(X,j): c=X@E[j,:3,:3].T+E[j,:3,3]; return c[:,0]/c[:,2]*K[j,0,0]+s/2,c[:,1]/c[:,2]*K[j,1,1]+s/2,c[:,2]
def back(i,v,u,z): c=np.stack([(u-s/2)/K[i,0,0]*z,(v-s/2)/K[i,1,1]*z,z],1); return (c-E[i,:3,3])@E[i,:3,:3]
_c=np.load('cloud2.npz'); R_,x0_=_c['R'],float(_c['x0']); D0a=D[0].copy(); ss=lambda a,b,t: (lambda q:q*q*(3-2*q))(np.clip((t-a)/(b-a),0,1))
WC=[]
for i in range(N):
    v,u=np.mgrid[:s,:s]; f=K[i,0,0]; ray=np.stack([(u-s/2)/f,(v-s/2)/f,np.ones((s,s))],-1)@E[i,:3,:3]; o=-E[i,:3,:3].T@E[i,:3,3]; P3=((o+ray*D[i][...,None])-c0)@R_.T; P3[...,0]-=x0_; rx=(ray@R_.T)[...,0]
    if n[i][0]=='h': dx=.032*ss(.25,.11,P3[...,1])*ss(.115,.06,P3[...,2]); D[i]=D[i]+np.where(np.abs(rx)>.25,dx/np.where(np.abs(rx)>.25,rx,1),0); P3=((o+ray*D[i][...,None])-c0)@R_.T; P3[...,0]-=x0_
    if n[i][0]=='a':                                 # 콧대가 과하게 나온 만큼 눌러 준다
        yy=P3[...,1]; tgt=np.where(yy<.2575,.2575-(.2575-yy)*.80,yy); ry=(ray@R_.T)[...,1]; w=(P3[...,2]>.37)&(P3[...,2]<.44)&(np.abs(P3[...,0]+.0105)<.03); w=nd.gaussian_filter(w.astype(float),6); D[i]=D[i]+np.where(np.abs(ry)>.25,(tgt-yy)*w/np.where(np.abs(ry)>.25,ry,1),0); P3=((o+ray*D[i][...,None])-c0)@R_.T; P3[...,0]-=x0_
    if n[i][0]=='a':                                 # 얼굴 요철 완화: 온화하고 도톰한 얼굴로
        F_=((P3[...,2]>.362)&(P3[...,2]<.4585)&(P3[...,1]<.300)&Mk[i]).astype(float); q_=nd.gaussian_filter(F_,16); S1=nd.gaussian_filter(D[i]*F_,16)/np.maximum(q_,1e-6); w_=nd.gaussian_filter(nd.binary_erosion(F_>0,iterations=8).astype(float),5); D[i]=np.where(F_>0,D[i]-(D[i]-S1)*.60*w_,D[i])
        P3=((o+ray*D[i][...,None])-c0)@R_.T; P3[...,0]-=x0_
    WC.append(P3.astype(np.float32))
SM=[np.asarray(Image.open(f'sm_{a}.png').resize((s,s),Image.LANCZOS))>128 for a in n]
me=[nd.binary_erosion(SM[i],iterations=11)&me[i] for i in range(N)]
sc0=[]
for i in range(N):
    z=nd.gaussian_filter(D[i],2.); gy,gx=np.gradient(z); q=K[i,0,0]/z; sc0.append(1/np.sqrt(1+(gx*q)**2+(gy*q)**2))
for i in range(N):
    q=WC[i]
    if n[i][0]=='h': me[i]&=~((q[...,1]<.045)&(q[...,2]<.09))
    bx=lambda x0,x1,y0,y1,z0,z1:(q[...,0]>x0)&(q[...,0]<x1)&(q[...,1]>y0)&(q[...,1]<y1)&(q[...,2]>z0)&(q[...,2]<z1)
    if n[i][0]!='a': me[i]&=~bx(-.170,-.092,-.05,.080,-.02,.058)      # 오른손 손가락: 정면 사진
    if n[i][0]!='b': me[i]&=~bx(-.095,.030,.100,.225,.084,.128)       # 왼손 손바닥: 위에서 본 사진
    if n[i][0] not in 'ac': me[i]&=~bx(.050,.175,.085,.165,.050,.100) # 오른발: 왼쪽 위 사진
    if n[i][0]=='e': me[i]&=q[...,2]>.12
    if n[i][0]=='c': me[i]&=(q[...,2]>.12)|bx(.050,.175,.085,.165,.050,.100)
    if n[i][0] in 'ef': me[i]&=~((q[...,2]>.20)&(np.abs(q[...,0]+.008)>.10))
    if n[i][0] in 'abc': me[i]&=~((q[...,2]>.24)&(q[...,2]<.345)&(np.abs(q[...,0]+.008)>.118)&(sc0[i]<.42))
    if n[i][0] in 'ghef': me[i]&=~((q[...,2]>.335)&(q[...,1]<.302)&(np.abs(q[...,0]+.016)<.043))      # 얼굴 앞면은 정면 사진으로
    if n[i][0] in 'bc': me[i]&=~((q[...,2]>.335)&(q[...,2]<.455)&(q[...,1]<.302)&(np.abs(q[...,0]+.016)<.045))
G=[nd.gaussian_filter(d,1.) for d in D]; NN=[]; sc=[]
for i in range(N):
    z=G[i]; f=K[i,0,0]; gx=nd.sobel(z,1)/8; gy=nd.sobel(z,0)/8; v,u=np.mgrid[:s,:s]; nn=np.stack([gx*f/z,gy*f/z,-(1+((u-s/2)*gx+(v-s/2)*gy)/z)],-1); nn/=np.linalg.norm(nn,axis=-1)[...,None]; NN.append(nn)
    r=np.stack([(u-s/2)/f,(v-s/2)/f,np.ones_like(z)],-1); r/=np.linalg.norm(r,axis=-1)[...,None]; c=-(nn*r).sum(-1); q=W[i]*np.clip(c,0,1)**1.2; sc.append(nd.gaussian_filter(np.where(me[i],q,0),9)/np.maximum(nd.gaussian_filter(me[i].astype(float),9),.2)*(c>.22))
PT,NM,VW=[],[],[]; im=[nd.binary_erosion(nd.binary_closing(np.asarray(Image.open(f'mv/{a}.png').convert('L').resize((s,s)))>0,iterations=8),iterations=12) for a in n]
for i in range(N):
    m=me[i]&(sc[i]>.29*W[i]); v,u=np.nonzero(m); st=2; k=(v%st==0)&(u%st==0); v,u=v[k],u[k]; X=back(i,v,u,D[i][v,u]); nn=NN[i][v,u]@E[i,:3,:3]; keep=np.ones(len(X),bool); my=sc[i][v,u]
    for j in range(N):
        if j==i: continue
        a,b,z=proj(X,j); ok=(a>2)&(b>2)&(a<s-3)&(b<s-3)&(z>.05); a,b=a.clip(0,s-1).astype(int),b.clip(0,s-1).astype(int); r=z/D[j][b,a]-1; good=ok&me[j][b,a]; o=sc[j][b,a]
        keep&=~(good&(np.abs(r)<.035)&(o>my*1.10)); keep&=~(good&(r<-.02)&(o>.35))
        if n[j][0]!='c': keep&=~(ok&im[j][b,a]&(nd.distance_transform_edt(~Mk[j])[b,a]>5))
    PT.append(X[keep]); NM.append(nn[keep]); VW.append(np.full(keep.sum(),i)); print(n[i],keep.sum())
# 몸 중심면과 축
ray=back(0,np.array([s*.5]),np.array([(468/900*2537+6)/2550*s]),np.array([1.]))[0]-(-E[0,:3,:3].T@E[0,:3,3]); lat=np.cross(ray,up); lat/=np.linalg.norm(lat); fr=np.cross(up,lat); C=-E[0,:3,:3].T@E[0,:3,3]; print('lat',lat.round(2),'fwd',fr.round(2)); sg=1 if fr@(C-c0)>0 else -1; fr*=sg; 
# 등: 옆모습 두 장의 뒤쪽 윤곽선
bp,bn=[],[]
for a in ('g_side',):
    i=n.index(a); m=nd.binary_opening(Mk[i],iterations=4); o=-E[i,:3,:3].T@E[i,:3,3]; rows=[r for r in range(s) if m[r].any()]; xs=np.array([np.nonzero(m[r])[0][0] for r in rows],float); xs=nd.gaussian_filter1d(xs,5); q=[]
    for r,x in zip(rows,xs): d=np.array([(x-s/2)/K[i,0,0],(r-s/2)/K[i,1,1],1])@E[i,:3,:3]; t=((C-o)@lat)/(d@lat); q.append(o+d*t)
    q=np.array(q); hgt=(q-c0)@up; top=hgt.max(); ok=(hgt>.02); q,hgt=q[ok],hgt[ok]; tn=np.gradient(q,axis=0); nb=np.cross(tn,lat); nb/=np.linalg.norm(nb,axis=1)[:,None]; nb*=np.sign(-(nb@fr))[:,None]
    f=hgt/top; w=np.interp(f,[0,.15,.55,.68,.72,.76,.95,1],[.13,.12,.115,.06,.035,.045,.03,.005]); cur=np.interp(f,[0,.6,.7,.76,1],[.05,.045,.03,.042,.02])
    for t in np.linspace(-1,1,41): 
        x=t*w; dp=cur*(1-np.sqrt(1-(t*.92)**2)); bp.append(q+lat*x[:,None]+fr*dp[:,None]); sl=cur/w*(t*.92)*.92/np.sqrt(1-(t*.92)**2); v=nb+lat*sl[:,None]; bn.append(v/np.linalg.norm(v,axis=1)[:,None])
print('높이',top.round(3)); B=np.concatenate(bp)[::2]; Bn=np.concatenate(bn)[::2]
k=np.ones(len(B),bool)
from scipy.spatial import cKDTree
X=np.concatenate(PT); d,_=cKDTree(X).query(B); k&=d>.012
for j in range(N):
    a,b,z=proj(B,j); ok=(a>2)&(b>2)&(a<s-3)&(b<s-3); a,b=a.clip(0,s-1).astype(int),b.clip(0,s-1).astype(int); k&=~(ok&im[j][b,a]&~Mk[j][b,a]); k&=~(ok&me[j][b,a]&(z<D[j][b,a]*1.01))
print('등 점',k.sum()); PT.append(B[k]); NM.append(Bn[k]); X=np.concatenate(PT); Nn=np.concatenate(NM)
R=np.stack([lat if (lat@E[0,0,:3])>0 else -lat,-fr,up]); Y=(X-c0)@R.T; Nn=Nn@R.T; Y[:,0]-=((C-c0)@R.T)[0]          # x: 보는 사람 오른쪽, y: 뒤, z: 위
np.savez('cloud2.npz',X=Y,N=Nn,view=np.concatenate(VW+[np.full(k.sum(),9)]),R=R,c0=c0,x0=((C-c0)@R.T)[0]); print('폭·깊이·높이',np.percentile(Y[Y[:,2]>.01],[.3,99.7],0).round(3))

import pymeshlab as ml, scipy.sparse as sp
def poisson(X,Nn,d,spn,pw):
    ms=ml.MeshSet(verbose=False); ms.add_mesh(ml.Mesh(vertex_matrix=X,v_normals_matrix=Nn)); ms.generate_surface_reconstruction_screened_poisson(depth=d,samplespernode=spn,pointweight=pw,scale=1.25,preclean=True); m=ms.current_mesh(); t=trimesh.Trimesh(m.vertex_matrix(),m.face_matrix(),process=False); return max(t.split(only_watertight=False),key=lambda x:len(x.faces))

from skimage import measure
VW=np.concatenate(VW+[np.full(k.sum(),9)]); nm=np.array(list('abcefgh')+['?','?','z'])[VW]
XM=-.0105                                     # 머리 좌우 대칭면
# 얼굴 중심선(사진의 대칭축)이 실제 공간에서 지나는 자리로 머리의 돌아간 각도를 구한다
uc=int(round((1323+6.5)*s/2550)); vs=np.array([int(round((60+q)*s/2550)) for q in (190,230,300,330,420,470,520)]); mlp=WC[0][vs,uc]; mlp=mlp[me[0][vs,uc]] if me[0][vs,uc].sum()>2 else mlp; fx,fy=np.median(mlp[:,0]),np.median(mlp[:,1]); YAW=np.arctan2(fx-XM,.309-fy); print('얼굴 중심',fx.round(4),fy.round(4),'머리 회전각 %.1f도'%np.degrees(YAW)); cy_,sy_=np.cos(YAW),np.sin(YAW); RY=np.array([[cy_,sy_,0],[-sy_,cy_,0],[0,0,1]]); PV=np.array([XM,.309,0])
toC=lambda p:(p-PV)@RY.T+PV
frC=lambda p:(p-PV)@RY+PV
def cap(p):                                   # 두상 + 육계 (부드러운 합집합 거리)
    a=(np.linalg.norm((p-[XM,.309,.440])/[.0560,.0525,.0500],axis=-1)-1)*.052; b=(np.linalg.norm((p-[XM,.312,.481])/[.0310,.0310,.0260],axis=-1)-1)*.029; h=np.clip(.5+.5*(a-b)/.010,0,1); return a*(1-h)+b*h-.010*h*(1-h)
def hairz(p):                                 # 머리선 높이: 이마는 곧고, 귀 앞으로 내려갔다가 목덜미로
    x=np.abs(p[...,0]-XM); y=p[...,1]; ang=np.degrees(np.arctan2(x,-(y-.309))); return np.interp(ang,[0,40,55,70,82,95,115,150,180],[.4585,.4580,.452,.436,.424,.424,.402,.380,.378])
Yw,Nw=Y,Nn; Y=toC(Y); Nn=Nn@RY.T; hd=(Y[:,2]>.352); A_=(nm=='a')&(Y[:,1]<.302)&(Y[:,2]<hairz(Y)+.004)&(np.abs(Y[:,0]-XM)<.041); S_=(nm=='h')&(Y[:,0]>XM+.037)&(Y[:,1]>.268)&(Y[:,1]<.346)&(Y[:,2]>.362)&(Y[:,2]<hairz(Y)+.004)
A_&=Y[:,0]>XM-.0004; my_,mn_=Y[A_].copy(),Nn[A_].copy(); my_[:,0]=2*XM-my_[:,0]; mn_[:,0]*=-1; hd=hd&(Y[:,2]>.356)
keep=~hd|A_|S_|((nm=='z')&(Y[:,2]<.374)); keep&=~((nm=='g')&(Y[:,2]>.335)); sy,sn=Y[S_].copy(),Nn[S_].copy(); sy[:,0]=2*XM-sy[:,0]; sn[:,0]*=-1; sy=np.concatenate([sy,my_[my_[:,2]>.356]]); sn=np.concatenate([sn,mn_[my_[:,2]>.356]])
g_=np.stack(np.meshgrid(np.arange(-.08,.06,.0014),np.arange(.24,.38,.0014),np.arange(.36,.52,.0014),indexing='ij'),-1); cv=cap(g_); q=np.abs(cv)<.0008; cp=g_[q]; e=1e-4; cn=np.stack([cap(cp+np.eye(3)[a]*e)-cap(cp-np.eye(3)[a]*e) for a in range(3)],1); cn/=np.linalg.norm(cn,axis=1)[:,None]; cp=cp-cn*cap(cp)[:,None]; m_=cp[:,2]>hairz(cp); 
ft,_=cKDTree(np.concatenate([Y[S_],sy])).query(cp); m_&=ft>.004
Y=np.concatenate([Y[keep],sy,cp[m_]]); Nn=np.concatenate([Nn[keep],sn,cn[m_]]); hv=np.r_[np.zeros(keep.sum()+len(sy),bool),np.ones(m_.sum(),bool)]
Y=frC(Y); Nn=Nn@RY
T=cKDTree(Y); _,q=T.query(Y,k=24); mp=Y[q].mean(1); mn=Nn[q].mean(1); mn/=np.linalg.norm(mn,axis=1)[:,None]; good=((Nn*mn).sum(1)>.5)&(np.abs(((Y-mp)*mn).sum(1))<.0045)|hv; print('정리',(~good).sum())
t=poisson(Y[good],Nn[good],9,4.,1.2); Vb,Nb=t.vertices.copy(),t.vertex_normals.copy(); kt=cKDTree(Vb)
def sdf(lo,hi,h):
    ax=[np.arange(l,u,h) for l,u in zip(lo,hi)]; G_=np.stack(np.meshgrid(*ax,indexing='ij'),-1).reshape(-1,3); d,j=kt.query(G_,workers=4,distance_upper_bound=.03); f=np.full(len(G_),np.nan); o=np.isfinite(d); f[o]=np.clip(((G_[o]-Vb[j[o]])*Nb[j[o]]).sum(1)*3,-d[o],d[o]); f=f.reshape([len(a) for a in ax])
    bad=np.isnan(f); lab,c=nd.label(bad); f[bad]=.03
    for l in range(1,c+1):                       # 먼 곳: 바깥/속을 이웃 부호로
        r=lab==l
        if r.sum()<50: continue
        w=nd.binary_dilation(r,iterations=2)&~bad; f[r]=.03 if np.nanmean(f[w])>0 else -.03
    return f,np.array(lo)
def mc(f,lo,h): v,q,_,_=measure.marching_cubes(f,0,spacing=(h,)*3); t=trimesh.Trimesh(v+lo,q,process=False); return max(t.split(only_watertight=False),key=lambda x:len(x.faces))
h=.0016; f,lo=sdf((-.235,-.04,-.012),(.215,.40,.3615),h); 
G3=np.stack(np.meshgrid(*[np.arange(l,u,h) for l,u in zip((-.235,-.04,-.012),(.215,.40,.3615))],indexing='ij'),-1)
for c_,r_ in (((.150,.092,.034),(.044,.066,.037)),((-.166,.100,.034),(.040,.062,.035))): f=np.minimum(f,(np.linalg.norm((G3-c_)/r_,axis=-1)-1)*min(r_))   # 무릎 속 빈틈 메우기
del G3; ins=f<0
def ed(m): return (nd.distance_transform_edt(~m)-nd.distance_transform_edt(m))*h
r1,r2=.0058,.0044; c=ed(ed(ins)<r1)+r1; o=ed(c<-r2)-0; op=o-r2; body=np.where(np.abs(op-f)<.0028,f,op); body=nd.gaussian_filter(body,.9); body[:,:,0]=.01; tb=mc(body,lo,h)
f2,l2=sdf((-.085,.225,.3455),(.065,.40,.515),.00068); th=mc(nd.gaussian_filter(f2,1.0),l2,.00068)
def lap(t):
    e=t.edges_unique; m=len(t.vertices); A=sp.coo_matrix((np.ones(len(e)*2),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),shape=(m,m)).tocsr(); return sp.diags(1/np.maximum(np.asarray(A.sum(1)).ravel(),1))@A
x0c=float(np.load('cloud2.npz')['x0'])
def detail(t,pre,B_,head):
    if pre: t=t.subdivide()
    L=lap(t); V=t.vertices.copy()
    for _ in range(4): V=.4*V+.6*(L@V)
    t=trimesh.Trimesh(V,t.faces,process=False); Vc=toC(V); nv=t.vertex_normals.copy(); Xw=(V+np.array([x0c,0,0]))@R+c0; nw=nv@R; ds,ws=[],[]
    for i in range(N):
        a,b,z=proj(Xw,i); ok=(a>2)&(b>2)&(a<s-3)&(b<s-3)&(z>.05); ui,vi=a.clip(0,s-1).astype(int),b.clip(0,s-1).astype(int); o=-E[i,:3,:3].T@E[i,:3,3]; ry=Xw-o; ry/=np.linalg.norm(ry,axis=1)[:,None]; co=-(ry*nw).sum(1); dz=nd.map_coordinates(D[i],[b.clip(0,s-1),a.clip(0,s-1)],order=1)/z-1; g=ok&me[i][vi,ui]&(co>.25)&(np.abs(dz)<.02)
        if head: g&=(n[i][0]=='a')|((n[i][0]=='h')&(Vc[:,0]>XM+.036)&(Vc[:,1]>.27)); g&=Vc[:,2]<hairz(Vc)
        ds.append(np.where(g,-dz*z*np.maximum(co,.3),0)); ws.append(np.where(g,W[i]*np.clip(co,0,1)**1.2*np.clip((.02-np.abs(dz))/.008,0,1),0))
    ds,ws=np.array(ds),np.array(ws)
    def sm(x,k):
        for _ in range(k): x=.35*x+.65*(L@x)
        return x
    wl=np.array([sm(w,10) for w in ws])**1.5; wh=np.array([sm(w,6)*(w>0) for w in ws])**6; wh/=np.maximum(wh.sum(0),1e-12); ld=np.array([sm(d*(w>0),B_)/np.maximum(sm((w>0).astype(float),B_),.05) for d,w in zip(ds,ws)]); low=(ld*wl).sum(0)/np.maximum(wl.sum(0),1e-3); hi=((ds-ld)*wh*(ws>0)).sum(0); cf=np.clip(sm((ws.max(0)>0).astype(float),12)*1.6-.5,0,1); disp=sm(low,8)*cf+hi*cf*(.75 if head else 1.1+1.3*np.clip((V[:,2]-.105)/.03,0,1))
    if head:                                         # 눈매·입술선: 원본 해상도 얼굴 깊이에서 직접 새긴다
        fd=np.load('face_d.npy').astype(np.float64); a,b,z=proj(Xw,0); X_=(a*2550/s-6.5-993)*2; Y_=(b*2550/s-60)*2; hgt=fd.shape[0]
        fc=toC(WC[0]); mk_=(fc[...,2]>.372)&(fc[...,2]<.452)&(np.abs(fc[...,0]-XM)<.036)&me[0]; vv,uu=np.nonzero(mk_); ff=nd.map_coordinates(fd,[(vv*2550/s-60)*2,(uu*2550/s-999.5)*2],order=1,mode='nearest'); kz=np.polyfit(ff,np.log(D0a[vv,uu]),1)[0]; print('기울기',kz)
        g1,g2,g3=nd.gaussian_filter(fd,1.6),nd.gaussian_filter(fd,9),nd.gaussian_filter(fd,34); Hf=1.45*(g1-g2)+.60*(g2-g3); yy_,xx_=np.mgrid[:fd.shape[0],:fd.shape[1]]; Hf*=1-np.exp(-(((xx_-660)/34)**2+((yy_-682)/34)**2)**2); hv_=nd.map_coordinates(Hf,[Y_,X_],order=1,mode='nearest'); o=-E[0,:3,:3].T@E[0,:3,3]; ry=Xw-o; ry/=np.linalg.norm(ry,axis=1)[:,None]; c_=-(ry*nw).sum(1)
        wf=np.clip((c_-.30)/.25,0,1)*np.clip((V[:,2]-.362)/.008,0,1)*np.clip((hairz(Vc)-Vc[:,2]+.001)/.003,0,1)*np.clip((.0445-np.abs(Vc[:,0]-XM))/.007,0,1); wf=sm(wf,6); disp=sm(low,8)*cf*(1-.5*wf)+hi*cf*(1-wf)-kz*hv_*z*c_*wf
    if not head:                                     # 가슴·배의 옷주름과 옷깃: 원본 해상도에서 새긴다
        fd=np.load('bud_d.npy').astype(np.float64); r_=2100/2537; a,b,z=proj(Xw,0); X_=(a*2550/s-6.5)*r_; Y_=b*2550/s*r_; q=WC[0]; mk_=me[0]&(q[...,2]>.14)&(q[...,2]<.32)&(np.abs(q[...,0])<.09); vv,uu=np.nonzero(mk_); ff=nd.map_coordinates(fd,[vv*2550/s*r_,(uu*2550/s-6.5)*r_],order=1,mode='nearest'); kz=np.polyfit(ff,np.log(D[0][vv,uu]),1)[0]; print('몸 기울기',kz); kz=-abs(kz) if abs(kz)>.01 else -.03
        im_=np.asarray(Image.open('../ref/ref_full.png').convert('L').resize((2100,2111)),np.float64)/255; Hf=nd.gaussian_filter(fd,2)-nd.gaussian_filter(fd,14); lg=np.log(im_+.05); Hl=np.clip(nd.gaussian_filter(lg,2.2)-nd.gaussian_filter(lg,13),-.35,.35)
        h1=nd.map_coordinates(Hf,[Y_,X_],order=1,mode='nearest'); h2=nd.map_coordinates(Hl,[Y_,X_],order=1,mode='nearest'); o=-E[0,:3,:3].T@E[0,:3,3]; ry=Xw-o; ry/=np.linalg.norm(ry,axis=1)[:,None]; c_=-(ry*nw).sum(1); wf=np.clip((c_-.45)/.25,0,1)*np.clip((V[:,2]-.125)/.015,0,1)*np.clip((.325-V[:,2])/.012,0,1)*np.clip((V[:,1]+.0-.10)/.02,0,1)*np.clip((.135-np.abs(V[:,0]+.008))/.02,0,1)*(ws[0]>0); wf=sm(wf,8)
        disp=disp+wf*(-kz*z*2.0*h1+.0042*h2)
        disp*=np.clip((.356-V[:,2])/.006,0,1)
    if head: disp*=np.clip((V[:,2]-.356)/.006,0,1)     # 목 이음매: 두 메시가 같은 바탕면을 쓰게
    if head:                                         # 왼쪽 절반의 세부도 오른쪽에서 옮겨 온다
        r_=Vc[:,0]>=XM; kr=cKDTree(Vc[r_]); l_=np.nonzero(~r_)[0]; mq=Vc[l_].copy(); mq[:,0]=2*XM-mq[:,0]; dd_,jj=kr.query(mq); z_=np.clip((V[l_,2]-.350)/.010,0,1); disp[l_]=disp[l_]*(1-z_)+disp[np.nonzero(r_)[0][jj]]*z_
    V=V+nv*np.clip(disp,-.012,.012)[:,None]
    if not head:                                     # 사진에 찍히지 않은 곳은 매끈하게
        q=np.clip(1-sm((ws.max(0)>0).astype(float),30)*1.5,0,1)[:,None]; U=V.copy()
        for _ in range(260): U=U+q*.65*((L@U)-U)
        V=U
    if head:                                         # 콧구멍 아래 그늘에서 생긴 잔 요철을 고른다
        q=.65*np.clip(1.6*np.exp(-((Vc[:,0]-XM)/.011)**2-((V[:,2]-.4030)/.0042)**2),0,1)[:,None]*(Vc[:,1]<.268)[:,None]; U=V.copy()
        for _ in range(120): U=U+q*((L@U)-U)
        V=U
    else: V[:,2]=np.maximum(V[:,2],.001)               # 바닥은 좌대에 평평하게 앉힌다
    return V,t.faces,nv
VB,FB,_=detail(tb,True,40,False); VH,FH,nH=detail(th,True,60,True); print(len(VB),len(VH))

# ---- 나발: 머리선 줄 + 정수리까지 고리 모양으로 채운 소라 머리카락
ctr=np.array([XM,.309,.440]); pit=.0070
def hit(d):
    lo_,hi_=np.full(len(d),.01),np.full(len(d),.09)
    for _ in range(40): mi=(lo_+hi_)/2; v=cap(ctr+d*mi[:,None])>0; hi_=np.where(v,mi,hi_); lo_=np.where(v,lo_,mi)
    return ctr+d*lo_[:,None]
az=np.radians(np.linspace(-180,180,1441)); rim=[]
for a in az:                                         # 머리선 바로 위 한 줄
    t=np.linspace(0,np.pi*.8,300); d=np.stack([np.sin(t)*np.sin(a),-np.sin(t)*np.cos(a),np.cos(t)],1); q=hit(d); j=np.nonzero(q[:,2]>hairz(q)+.0030)[0]; rim.append(q[j[-1]])
rim=np.array(rim); L_=np.r_[0,np.cumsum(np.linalg.norm(np.diff(rim,axis=0),axis=1))]; m_=int(L_[-1]/pit); C_=[rim[np.searchsorted(L_,np.arange(m_)*L_[-1]/m_).clip(0,1440)]]
t=.0; k_=0; R3=[]
while t<np.pi*.8:
    d0=np.array([[0,-np.sin(t),np.cos(t)]]); r=np.linalg.norm(hit(d0)[0]-ctr); m_=max(1,int(round(2*np.pi*np.sin(t)*.052/pit))); a=2*np.pi*(np.arange(m_)+.5*(k_%2))/m_; q=hit(np.stack([np.sin(t)*np.sin(a),-np.sin(t)*np.cos(a),np.full(m_,np.cos(t))],1)); R3.append(q[q[:,2]>hairz(q)+.004]); t+=pit*.90/r; k_+=1
R3=np.concatenate(R3); dd_,_=cKDTree(C_[0]).query(R3); C_=np.concatenate([C_[0],R3[dd_>pit*.80]]); VHc=toC(VH); hs=cKDTree(VHc); dv,jv=hs.query(C_); C_=C_[dv<.004]; jv=jv[dv<.004]
cn=np.stack([cap(C_+np.eye(3)[a]*1e-4)-cap(C_-np.eye(3)[a]*1e-4) for a in range(3)],1); cn/=np.linalg.norm(cn,axis=1)[:,None]; print('나발',len(C_))
zu=float(WC[0][int(round(401*s/2550)),uc][2]); fz=VHc[(np.abs(VHc[:,0]-XM)<.0015)&(VHc[:,1]<.30)&(np.abs(VHc[:,2]-zu)<.0012)]; uz=np.array([XM,fz[:,1].min()+.0004,zu]); np.savez('curls.npz',C=frC(C_),N=cn@RY,urna=frC(uz[None])[0],yaw=YAW); print('백호',uz.round(4)); np.savez('final2.npz',VB=VB,FB=FB,VH=VH,FH=FH)
q=trimesh.util.concatenate(trimesh.Trimesh(VB,FB,process=False),trimesh.Trimesh(VH,FH,process=False)); v=q.vertices; q.vertices=np.stack([v[:,0],-v[:,2],v[:,1]],1); q.export('p4v.ply')
