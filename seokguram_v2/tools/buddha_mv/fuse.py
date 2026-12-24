import numpy as np; from cons import load,pts; from scipy import ndimage as nd; from PIL import Image; from skimage import measure; import trimesh
n,D,E,K,M,C=load('mv4.npz'); N=len(n); s=D.shape[1]; W=dict(a=1,b=1,c=.8,d=.35,e=.7,f=1,g=.6,h=.6,i=.3,j=.9); W=np.array([W[a[0]] for a in n]); size=.63
def proj(X,j): c=X@E[j,:3,:3].T+E[j,:3,3]; return c[:,0]/c[:,2]*K[j,0,0]+s/2,c[:,1]/c[:,2]*K[j,1,1]+s/2,c[:,2]
# 1) 사진별 깊이의 완만한 뒤틀림을 다른 사진들과 맞춘다
def basis(u,v): u,v=u/s-.5,v/s-.5; return np.stack([u**a*v**b for a in range(4) for b in range(4-a)],-1)
for it in range(6):
    new=D.copy()
    for i in range(N):
        U,R,w=[],[],[]
        for j in range(N):
            if j==i: continue
            u,v,z=proj(pts(D[j],E[j],K[j],M[j],11),i); ok=(u>1)&(v>1)&(u<s-2)&(v<s-2); u,v,z=u[ok],v[ok],z[ok]; ui,vi=u.astype(int),v.astype(int); r=np.log(z/D[i][vi,ui]); g=M[i][vi,ui]&(np.abs(r)<(.10 if it<2 else .05)); U.append(basis(u,v)[g]); R.append(r[g]); w.append(np.full(g.sum(),W[j]/max(1,g.sum())**.5))
        A,r,w=np.concatenate(U),np.concatenate(R),np.concatenate(w); c=np.zeros(A.shape[1])
        for _ in range(12): e=r-A@c; q=w/(1+(e/.012)**2); c=np.linalg.solve((A*q[:,None]).T@A+1e-3*q.sum()*np.eye(len(c))*np.r_[0,np.ones(len(c)-1)]*.05,(A*q[:,None]).T@r)
        v,u=np.mgrid[:s,:s]; new[i]=D[i]*np.exp(np.clip(basis(u+.5,v+.5)@c,-.15,.15)*(.35+.3*(1-W[i])))
    D=new
np.savez('mv5.npz',depth=D,conf=C,ext=E,K=K,names=','.join(n))
# 2) 융합
P=np.concatenate([pts(D[i],E[i],K[i],M[i],9) for i in range(N) if W[i]>.5]); lo,hi=np.percentile(P,.2,0)-.05,np.percentile(P,99.8,0)+.05; hi[2]+=.12; h=.0026; ax=[np.arange(l,u,h,dtype=np.float32) for l,u in zip(lo,hi)]; sh=tuple(map(len,ax)); print('grid',sh)
G=np.stack(np.meshgrid(*ax,indexing='ij'),-1).reshape(-1,3); T=np.zeros(len(G),np.float32); Q=np.zeros(len(G),np.float32); H=np.full(len(G),1e3,np.float32); tr=.011
for i in range(N):
    m=np.asarray(Image.open(f'mk/{n[i]}.png').convert('L').resize((s,s)))>128; sd=(nd.distance_transform_edt(m)-nd.distance_transform_edt(~m)).astype(np.float32); im=np.asarray(Image.open(f'mv/{n[i]}.png').convert('L').resize((s,s))); fr=np.asarray(im)>0; ys,xs=np.nonzero(nd.binary_opening(fr,iterations=3)); y0,y1,x0,x1=ys.min(),ys.max(),xs.min(),xs.max()
    dz=np.gradient(nd.gaussian_filter(D[i],1.5)); nx=K[i,0,0]/D[i]; co=1/np.sqrt(1+(dz[0]*nx)**2+(dz[1]*nx)**2)
    for a in range(0,len(G),4000000):
        g=G[a:a+4000000]; u,v,z=proj(g,i); ok=(u>x0+3)&(u<x1-3)&(v>y0+3)&(v<y1-3)&(z>0); ui,vi=u.clip(0,s-1).astype(int),v.clip(0,s-1).astype(int)
        if n[i][0] in 'abcefgh': H[a:a+4000000]=np.where(ok,np.minimum(H[a:a+4000000],sd[vi,ui]/K[i,0,0]*z),H[a:a+4000000])
        d=D[i][vi,ui]-z; k=ok&M[i][vi,ui]&(d>-tr); w=W[i]*co[vi,ui]**1.5*k*np.where(d<0,1+d/tr,1); T[a:a+4000000]+=w*np.clip(d/tr,-1,1); Q[a:a+4000000]+=w
F=np.where(Q>.02,T/np.maximum(Q,1e-6),-1).reshape(sh); H=(-H/tr).clip(-3,3).reshape(sh); F=np.maximum(F,H); F=nd.gaussian_filter(F,.8)
V,f,_,_=measure.marching_cubes(F,0,spacing=(h,)*3); V+=lo; t=trimesh.Trimesh(V,f,process=False); c=t.split(only_watertight=False); t=max(c,key=lambda x:len(x.faces)); t.export('fused.ply'); print(len(t.vertices),t.bounds)
