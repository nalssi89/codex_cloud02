import numpy as np,sys; from scipy import ndimage as nd; from PIL import Image; import trimesh
np.seterr(all='ignore'); Z=np.load('al3.npz'); n=str(Z['names']).split(','); D,Mk,E,K,me=Z['depth'].astype(np.float64),Z['mask'],Z['ext'],Z['K'],Z['me']; N=len(n); s=D.shape[1]; W=np.array([dict(a=1,b=.95,c=.62,e=.4,f=.5,g=.72,h=.72)[a[0]] for a in n]); cl=np.load('cloud.npz'); up=cl['up']; c0=cl['c0']
def proj(X,j): c=X@E[j,:3,:3].T+E[j,:3,3]; return c[:,0]/c[:,2]*K[j,0,0]+s/2,c[:,1]/c[:,2]*K[j,1,1]+s/2,c[:,2]
def back(i,v,u,z): c=np.stack([(u-s/2)/K[i,0,0]*z,(v-s/2)/K[i,1,1]*z,z],1); return (c-E[i,:3,3])@E[i,:3,:3]
_c=np.load('cloud2.npz'); R_,x0_=_c['R'],float(_c['x0']); ss=lambda a,b,t: (lambda q:q*q*(3-2*q))(np.clip((t-a)/(b-a),0,1))
WC=[]
for i in range(N):
    v,u=np.mgrid[:s,:s]; f=K[i,0,0]; ray=np.stack([(u-s/2)/f,(v-s/2)/f,np.ones((s,s))],-1)@E[i,:3,:3]; o=-E[i,:3,:3].T@E[i,:3,3]; P3=((o+ray*D[i][...,None])-c0)@R_.T; P3[...,0]-=x0_; rx=(ray@R_.T)[...,0]
    if n[i][0]=='h': dx=.032*ss(.25,.11,P3[...,1])*ss(.115,.06,P3[...,2]); D[i]=D[i]+np.where(np.abs(rx)>.25,dx/np.where(np.abs(rx)>.25,rx,1),0); P3=((o+ray*D[i][...,None])-c0)@R_.T; P3[...,0]-=x0_
    WC.append(P3.astype(np.float32))
SM=[np.asarray(Image.open(f'sm_{a}.png').resize((s,s),Image.LANCZOS))>128 for a in n]
me=[nd.binary_erosion(SM[i],iterations=11)&me[i] for i in range(N)]
for i in range(N):
    q=WC[i]
    if n[i][0]=='h': me[i]&=~((q[...,1]<.045)&(q[...,2]<.09))
    if n[i][0]=='e': me[i]&=q[...,2]>.12
    if n[i][0] in 'ghef': me[i]&=~((q[...,2]>.335)&(q[...,1]<.302)&(np.abs(q[...,0]+.016)<.043))      # 얼굴 앞면은 정면 사진으로
    if n[i][0] in 'bc': me[i]&=~((q[...,2]>.335)&(q[...,2]<.455)&(q[...,1]<.302)&(np.abs(q[...,0]+.016)<.045))
G=[nd.gaussian_filter(d,1.) for d in D]; NN=[]; sc=[]
for i in range(N):
    z=G[i]; f=K[i,0,0]; gx=nd.sobel(z,1)/8; gy=nd.sobel(z,0)/8; v,u=np.mgrid[:s,:s]; nn=np.stack([gx*f/z,gy*f/z,-(1+((u-s/2)*gx+(v-s/2)*gy)/z)],-1); nn/=np.linalg.norm(nn,axis=-1)[...,None]; NN.append(nn)
    r=np.stack([(u-s/2)/f,(v-s/2)/f,np.ones_like(z)],-1); r/=np.linalg.norm(r,axis=-1)[...,None]; c=-(nn*r).sum(-1); q=W[i]*np.clip(c,0,1)**1.2; sc.append(nd.gaussian_filter(np.where(me[i],q,0),9)/np.maximum(nd.gaussian_filter(me[i].astype(float),9),.2)*(c>.22))
PT,NM,VW=[],[],[]; im=[nd.binary_erosion(nd.binary_closing(np.asarray(Image.open(f'mv/{a}.png').convert('L').resize((s,s)))>0,iterations=8),iterations=12) for a in n]
for i in range(N):
    m=me[i]&(sc[i]>.17*W[i]); v,u=np.nonzero(m); st=2; k=(v%st==0)&(u%st==0); v,u=v[k],u[k]; X=back(i,v,u,D[i][v,u]); nn=NN[i][v,u]@E[i,:3,:3]; keep=np.ones(len(X),bool); my=sc[i][v,u]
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
top_=Y[:,2].max(); 
# 이웃과 방향·위치가 어긋나는 점 제거
T=cKDTree(Y); _,q=T.query(Y,k=24); mp=Y[q].mean(1); mn=Nn[q].mean(1); mn/=np.linalg.norm(mn,axis=1)[:,None]; good=((Nn*mn).sum(1)>.55)&(np.abs(((Y-mp)*mn).sum(1))<.0045); print('이상점 제거',(~good).sum(),'/',len(Y))
t=poisson(Y[good],Nn[good],8,6.,.8)
v=t.vertices; f=t.faces; k=v[f][:,:,2].max(1)>-.02; t.update_faces(k); t.remove_unreferenced_vertices(); t=t.subdivide(); 
def lap(t):
    e=t.edges_unique; m=len(t.vertices); A=sp.coo_matrix((np.ones(len(e)*2),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),shape=(m,m)).tocsr(); return sp.diags(1/np.maximum(np.asarray(A.sum(1)).ravel(),1))@A
L=lap(t); V=t.vertices.copy()
for _ in range(6): V=.4*V+.6*(L@V)
t=trimesh.Trimesh(V,t.faces,process=False)
if len(V)<900000: t=t.subdivide(); 
L=lap(t); V=t.vertices.copy(); nv=t.vertex_normals.copy(); print('정점',len(V)); np.savez('base.npz',V=V,F=t.faces)
Xw=(V+np.array([np.load('cloud2.npz')['x0'],0,0]))@R+c0; nw=nv@R; ds,ws=[],[]
for i in range(N):
    a,b,z=proj(Xw,i); ok=(a>2)&(b>2)&(a<s-3)&(b<s-3)&(z>.05); ui,vi=a.clip(0,s-1).astype(int),b.clip(0,s-1).astype(int); o=-E[i,:3,:3].T@E[i,:3,3]; ry=Xw-o; ry/=np.linalg.norm(ry,axis=1)[:,None]; co=-(ry*nw).sum(1); dz=nd.map_coordinates(D[i],[b.clip(0,s-1),a.clip(0,s-1)],order=1)/z-1; g=ok&me[i][vi,ui]&(co>.25)&(np.abs(dz)<.022)
    d=np.where(g,-dz*z*np.maximum(co,.3)*1.0,0); w=np.where(g,W[i]*np.clip(co,0,1)**1.2*np.clip((.022-np.abs(dz))/.008,0,1),0); ds.append(d); ws.append(w)
ds,ws=np.array(ds),np.array(ws)
def sm(x,k):
    for _ in range(k): x=.35*x+.65*(L@x)
    return x
w1=np.array([sm(w,10) for w in ws]); wl=w1**1.5; low=np.zeros(len(V)); hi=np.zeros(len(V)); wh=np.array([sm(w,6)*(w>0) for w in ws])**6; wh/=np.maximum(wh.sum(0),1e-12); 
B_=40; ld=[]
for d,w in zip(ds,ws): q=(w>0).astype(float); ld.append(sm(d*q,B_)/np.maximum(sm(q,B_),.05))
ld=np.array(ld); low=(ld*wl).sum(0)/np.maximum(wl.sum(0),1e-3); hi=((ds-ld)*wh*(ws>0)).sum(0); cf=np.clip(sm((ws.max(0)>0).astype(float),12)*1.6-.5,0,1); disp=sm(low,8)*cf+hi*cf
V2=V+nv*np.clip(disp,-.02,.02)[:,None]; np.savez('final.npz',V=V2,F=t.faces); t=trimesh.Trimesh(V2,t.faces,process=False)
q=t.copy(); v=q.vertices; q.vertices=np.stack([v[:,0],-v[:,2],v[:,1]],1); q.export('p3v.ply')
