import numpy as np; from scipy import ndimage as nd
np.seterr(all='ignore'); Z=np.load('al2.npz'); n=str(Z['names']).split(','); D,Mk,E,K=Z['depth'].astype(np.float64),Z['mask'],Z['ext'],Z['K']; N=len(n); s=D.shape[1]; W=np.array([dict(a=1,b=.95,c=.6,e=.4,f=.5,g=.75,h=.75)[a[0]] for a in n]); vg,ug=np.mgrid[:s,:s]
def nrm(i):
    z=nd.gaussian_filter(D[i],3); f=K[i,0,0]; gx=nd.sobel(z,1)/8; gy=nd.sobel(z,0)/8; q=np.stack([gx*f/z,gy*f/z,-(1+((ug-s/2)*gx+(vg-s/2)*gy)/z)],-1); q/=np.linalg.norm(q,axis=-1)[...,None]; r=np.stack([(ug-s/2)/f,(vg-s/2)/f,np.ones((s,s))],-1); r/=np.linalg.norm(r,axis=-1)[...,None]; return (q@E[i,:3,:3]).astype(np.float32),-(q*r).sum(-1)
me=[]
for i in range(N): z=nd.gaussian_filter(D[i],1); me.append(nd.binary_erosion(Mk[i],iterations=8)&((nd.maximum_filter(z,7)-nd.minimum_filter(z,7))<.03)&(D[i]>.2)&(D[i]<2))
rate=np.array([.3]+[.65]*(N-1)); R0=D.copy()
for it in range(16):
    if it%2==0: nc=[nrm(i) for i in range(N)]
    sg=max(20,110*.86**it); gate=max(.025,.085*.9**it); new=D.copy(); rs_=[]
    for i in range(N):
        A=np.zeros((s,s)); B=np.zeros((s,s))
        for j in range(N):
            if i==j: continue
            v,u=np.nonzero(me[j]&(nc[j][1]>.28)); v,u=v[it%5::6],u[it%5::6]; z=D[j][v,u]; c=np.stack([(u-s/2)/K[j,0,0]*z,(v-s/2)/K[j,1,1]*z,z],1); X=(c-E[j,:3,3])@E[j,:3,:3]; c=X@E[i,:3,:3].T+E[i,:3,3]; a,b,z=c[:,0]/c[:,2]*K[i,0,0]+s/2,c[:,1]/c[:,2]*K[i,1,1]+s/2,c[:,2]; ok=(a>1)&(b>1)&(a<s-2)&(b<s-2); a,b,z,v,u=a[ok].astype(int),b[ok].astype(int),z[ok],v[ok],u[ok]
            r=np.log(z/D[i][b,a]); g=me[i][b,a]&(nc[i][1][b,a]>.28)&(np.abs(r)<gate)&((nc[j][0][v,u]*nc[i][0][b,a]).sum(1)>.72); w=(W[j]*nc[j][1][v,u])[g]**2/(1+(r[g]/(gate*.6))**2); np.add.at(A,(b[g],a[g]),w*r[g]); np.add.at(B,(b[g],a[g]),w); rs_.append(np.abs(r[g]))
        A,B=nd.gaussian_filter(A,sg),nd.gaussian_filter(B,sg); new[i]=D[i]*np.exp(np.clip(A/(B+B.max()*2e-3),-.04,.04)*rate[i])
    D=new
    if it%5==0 or it==15: print(it,'중앙값 %.2f%%  90%% %.2f%%'%(100*np.median(np.concatenate(rs_)),100*np.percentile(np.concatenate(rs_),90)))
np.savez('al3.npz',depth=D.astype(np.float32),mask=Mk,ext=E,K=K,names=Z['names'],me=np.array(me)); print('총 보정 %',[(n[i],round(100*float(np.percentile(np.abs(np.log(D[i]/R0[i]))[me[i]],95)),1)) for i in range(N)])
