import numpy as np,glob,cv2; from scipy.optimize import least_squares; from scipy.sparse import lil_matrix; from cons import load; from scipy import ndimage as nd
n,D,E,K,M,C=load('mv2.npz'); s=D.shape[1]; k=2016/s; N=len(n); ix={a:i for i,a in enumerate(n)}; rng=np.random.default_rng(0)
A,B,PA,PB=[],[],[],[]
for f in glob.glob('mt_*.npz'):
    a,b=f[3:-4].split('__'); z=np.load(f); p,q=z['p'],z['q']
    if len(p)<13: continue
    if len(p)>160: i=rng.choice(len(p),160,False); p,q=p[i],q[i]
    A+=[ix[a]]*len(p); B+=[ix[b]]*len(p); PA.append(p/k); PB.append(q/k)
A,B=np.array(A),np.array(B); PA,PB=np.concatenate(PA),np.concatenate(PB)
Df=[]
for i in range(N):
    ii=nd.distance_transform_edt(~M[i],return_indices=True)[1]; Df.append(D[i][ii[0],ii[1]])
sm=lambda V,p: np.array([nd.map_coordinates(Df[v],[[y],[x]],order=1,mode='nearest')[0] for v,(x,y) in zip(V,p)])
dA,dB=sm(A,PA),sm(B,PB); size=.64
def bp(V,p,d):
    f=K[V,0,0]; c=np.stack([(p[:,0]-K[V,0,2])/f*d,(p[:,1]-K[V,1,2])/f*d,d],1); return np.einsum('nji,nj->ni',E[V,:3,:3],c-E[V,:3,3])
X0=(bp(A,PA,dA)+bp(B,PB,dB))/2; c0=np.zeros((N,8))
for i in range(N): c0[i,:3]=cv2.Rodrigues(E[i,:3,:3])[0].ravel(); c0[i,3:6]=E[i,:3,3]; c0[i,6]=np.log(K[i,0,0]); c0[i,7]=0
def rot(r):
    t=np.linalg.norm(r,axis=1)[:,None]+1e-12; u=r/t; ct,st=np.cos(t),np.sin(t); O=np.zeros(len(r)); Q=np.stack([O,-u[:,2],u[:,1],u[:,2],O,-u[:,0],-u[:,1],u[:,0],O],1).reshape(-1,3,3); return ct[...,None]*np.eye(3)+st[...,None]*Q+(1-ct)[...,None]*u[:,:,None]*u[:,None]
m=len(A); 
def res(x):
    c=x[:N*8].reshape(N,8); X=x[N*8:].reshape(-1,3); R=rot(c[:,:3]); o=[]
    for V,p,d in ((A,PA,dA),(B,PB,dB)):
        q=np.einsum('nij,nj->ni',R[V],X)+c[V,3:6]; z=np.maximum(q[:,2],1e-3); f=np.exp(c[V,6]); o+=[(q[:,0]/z*f+s/2-p[:,0])/1.2,(q[:,1]/z*f+s/2-p[:,1])/1.2,(q[:,2]-d*np.exp(c[V,7]))/(size*.03)*.35]
    w=np.array([.10,.10,.10,.12,.12,.12,.15,.15]); pr=((c-c0)/w*.6); pr[0]*=[200]*6+[1,60]; return np.concatenate(o+[pr.ravel()])
J=lil_matrix((6*m+8*N,8*N+3*m),dtype=np.uint8); r=np.arange(m)
for h,V in ((0,A),(3,B)):
    for a in range(3):
        for b in range(8): J[(h+a)*m+r,V*8+b]=1
        for b in range(3): J[(h+a)*m+r,8*N+r*3+b]=1
for i in range(8*N): J[6*m+i,i]=1
x0=np.concatenate([c0.ravel(),X0.ravel()]); o=least_squares(res,x0,jac_sparsity=J,loss='soft_l1',x_scale='jac',max_nfev=60,verbose=0)
c=o.x[:8*N].reshape(N,8); e=res(o.x); re=np.hypot(e[:m],e[m:2*m])*1.2*k; rb=np.hypot(e[3*m:4*m],e[4*m:5*m])*1.2*k; e0=res(x0); r0=np.hypot(e0[:m],e0[m:2*m])*1.2*k
print('matches',m,'reproj px(2016) before',np.median(r0).round(1),'after',np.median(np.r_[re,rb]).round(2)); R=rot(c[:,:3]); E2=np.concatenate([R,c[:,3:6,None]],2); K2=K.copy()
for i in range(N):
    f=np.exp(c[i,6]); K2[i]=[[f,0,s/2],[0,f,s/2],[0,0,1]]; v=(A==i)|(B==i); dd=D[i]*np.exp(c[i,7]); print(n[i],'n',v.sum(),'pos',np.round(-R[i].T@c[i,3:6],2),'f',round(f/s,2),'px',np.median(np.r_[re[A==i],rb[B==i]]).round(1)); D[i]=dd
z=np.load('mv2.npz'); np.savez('mv3.npz',depth=D,conf=z['conf'],ext=E2,K=K2,names=z['names'],X=o.x[8*N:].reshape(-1,3),A=A,B=B,PA=PA,PB=PB)
