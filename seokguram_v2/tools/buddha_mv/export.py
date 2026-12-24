import numpy as np,fast_simplification as fs,sys,trimesh
Z=np.load('final2.npz'); C=np.load('curls.npz'); S=6.8; o={}
def curl(n=30,m=9):
    r=np.linspace(0,1,m+1)[1:]; t=np.linspace(0,2*np.pi,n,endpoint=False); R,T=np.meshgrid(r,t,indexing='ij'); h=.95*(1-R**2.4)**.6+.10*np.cos(T+2*np.pi*2.1*R)*np.clip(R*4,0,1)*np.clip((1-R)*5,0,1)-.25*(R>.99); V=np.concatenate([np.stack([R*np.cos(T),R*np.sin(T),h],-1).reshape(-1,3),[[0,0,1.0]]]); F=[]
    for i in range(m-1):
        for j in range(n): a,b,c,d=i*n+j,(i+1)*n+j,(i+1)*n+(j+1)%n,i*n+(j+1)%n; F+=[(a,b,c),(a,c,d)]
    F+=[(m*n,j,(j+1)%n) for j in range(n)]; return V,np.array(F)
cv,cf=curl(); r=.0042; V=[];F=[]; rng=np.random.default_rng(3)
for k,(c,n) in enumerate(zip(C['C'],C['N'])):
    a=np.cross([0,0,1.],n); a=a/np.linalg.norm(a) if np.linalg.norm(a)>1e-3 else np.array([1.,0,0]); b=np.cross(n,a); q=rng.uniform(0,6.28); ca,sa=np.cos(q),np.sin(q); a2=a*ca+b*sa; b2=b*ca-a*sa; V.append(c-n*.0006+(cv[:,:1]*a2+cv[:,1:2]*b2)*r+cv[:,2:]*n*.0037); F.append(cf+k*len(cv))
H=(np.concatenate(V),np.concatenate(F))
lo,hi=np.array([-.25,-.06,-.03]),np.array([.25,.44,.53]); out={}
for nme,(v,f,t) in dict(body=(Z['VB'],Z['FB'],950000),head=(Z['VH'],Z['FH'],760000),hair=(*H,0)).items():
    if t and len(f)>t: v,f=fs.simplify(v.astype(np.float32),f.astype(np.int32),target_count=t)
    out[nme+'_v']=np.round((v-lo)/(hi-lo)*65535).clip(0,65535).astype(np.uint16); out[nme+'_f']=f.astype(np.int32); print(nme,len(v),len(f))
np.savez_compressed(sys.argv[1],lo=lo,hi=hi,scale=S,urna=C['urna'],yaw=C['yaw'],**out)
