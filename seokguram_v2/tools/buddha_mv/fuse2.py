import numpy as np,sys; from scipy import ndimage as nd; from skimage import measure; import trimesh
Z=np.load('al.npz'); n=str(Z['names']).split(','); D,Mk,E,K=Z['depth'].astype(np.float64),Z['mask'],Z['ext'],Z['K']; N=len(n); s=D.shape[1]; h=float(sys.argv[1]); out=sys.argv[2]; box=eval(sys.argv[3]) if len(sys.argv)>3 else None
W=np.array([dict(a=1,b=.95,c=.6,e=.35,f=.35,g=.75,h=.75)[a[0]] for a in n]); T0=[]
def pts(i,m,st): v,u=np.nonzero(m); v,u=v[::st],u[::st]; z=D[i][v,u]; c=np.stack([(u-s/2)/K[i,0,0]*z,(v-s/2)/K[i,1,1]*z,z],1); return (c-E[i,:3,3])@E[i,:3,:3]
def proj(X,j): c=X@E[j,:3,:3].T+E[j,:3,3]; return c[:,0]/c[:,2]*K[j,0,0]+s/2,c[:,1]/c[:,2]*K[j,1,1]+s/2,c[:,2]
me=[nd.binary_erosion(m,iterations=6) for m in Mk]
co=[]
for i in range(N):
    z=nd.gaussian_filter(D[i],2.5); gy,gx=np.gradient(z); q=K[i,0,0]/z; co.append(1/np.sqrt(1+(gx*q)**2+(gy*q)**2))
bas=lambda u,v: np.stack([(u/s-.5)**a*(v/s-.5)**b for a in range(6) for b in range(6-a)],-1)
vv,uu=np.mgrid[:s,:s]; BB=bas(uu+.5,vv+.5)
for it in range(5):                      # 고해상 깊이끼리 완만한 어긋남을 한 번 더 맞춘다
    new=D.copy()
    for i in range(N):
        U,R,w=[],[],[]
        for j in range(N):
            if i==j: continue
            u,v,z=proj(pts(j,me[j]&(co[j]>.35),29),i); ok=(u>1)&(v>1)&(u<s-2)&(v<s-2); u,v,z=u[ok],v[ok],z[ok]; ui,vi=u.astype(int),v.astype(int); r=np.log(z/D[i][vi,ui]); g=me[i][vi,ui]&(co[i][vi,ui]>.35)&(np.abs(r)<(.05,.04,.03,.025,.025)[it]); U.append(bas(u,v)[g]); R.append(r[g]); w.append(np.full(g.sum(),W[j]/max(1,g.sum())**.5))
        A,r,w=np.concatenate(U),np.concatenate(R),np.concatenate(w); c=np.zeros(A.shape[1]); reg=np.eye(len(c)); reg[0,0]=0
        for _ in range(10): e=r-A@c; q=w/(1+(e/.008)**2); c=np.linalg.solve((A*q[:,None]).T@A+2e-4*q.sum()*reg,(A*q[:,None]).T@r)
        new[i]=D[i]*np.exp(np.clip(BB@c,-.08,.08)*(.25 if n[i][0]=='a' else .6)); 
        if it==4: print(n[i],'resid %.2f%%'%(100*np.median(np.abs(r-A@c))))
    D=new
if box: lo,hi=map(np.array,box)
else: P=np.concatenate([pts(i,me[i],37) for i in range(N)]); lo,hi=np.percentile(P,.1,0)-.03,np.percentile(P,99.9,0)+.03; hi[2]=min(hi[2]+.05,1.05)
ax=[np.arange(l,u,h,dtype=np.float32) for l,u in zip(lo,hi)]; sh=tuple(map(len,ax)); print('grid',sh,lo.round(3),hi.round(3)); F=np.empty(sh,np.float32); tr=.010; slack=.004
sd=[(nd.distance_transform_edt(m)-nd.distance_transform_edt(~m)).astype(np.float32) for m in Mk]; fr=[]
from PIL import Image
for i in range(N): im=nd.binary_opening(np.asarray(Image.open(f'mv/{n[i]}.png').convert('L').resize((s,s)))>0,iterations=4); y,x=np.nonzero(im); fr.append((x.min()+5,x.max()-5,y.min()+5,y.max()-5))
XY=np.stack(np.meshgrid(ax[1],ax[2],indexing='ij'),-1).reshape(-1,2)
B=max(1,int(4e6//len(XY)))
for a in range(0,sh[0],B):
    xs=ax[0][a:a+B]; g=np.concatenate([np.repeat(xs,len(XY))[:,None],np.tile(XY,(len(xs),1))],1).astype(np.float64); T=np.zeros(len(g),np.float32); Q=np.zeros(len(g),np.float32); H=np.full(len(g),1.,np.float32)
    for i in range(N):
        u,v,z=proj(g,i); x0,x1,y0,y1=fr[i]; ok=(u>x0)&(u<x1)&(v>y0)&(v<y1)&(z>.05); ui,vi=u.clip(0,s-1).astype(int),v.clip(0,s-1).astype(int)
        if n[i][0]!='c': H=np.where(ok,np.minimum(H,sd[i][vi,ui]/K[i,0,0]*z+slack),H)
        k=ok&me[i][vi,ui]; k[k]&=co[i][vi[k],ui[k]]>.16; x=np.nonzero(k)[0]; dd=nd.map_coordinates(D[i],[v[x]-.0,u[x]-.0],order=1)-z[x]; q=dd>-tr; x,dd=x[q],dd[q]; w=(W[i]*co[i][vi[x],ui[x]]**1.2)**5*np.where(dd<0,1+dd/tr,1); w=np.where(dd>3*tr,w*.15,w); T[x]+=w*np.clip(dd/tr,-1,1); Q[x]+=w
    f=np.where(Q>2e-4,T/np.maximum(Q,1e-9),-1); F[a:a+B]=np.maximum(f,(-H/tr).clip(-1,1)).reshape(len(xs),sh[1],sh[2])
np.savez(out+'_F.npz',F=(F*32000).astype(np.int16),lo=lo,h=h); F=nd.gaussian_filter(F,.7); V,f,_,_=measure.marching_cubes(F,0,spacing=(h,)*3); t=trimesh.Trimesh(V+lo,f,process=False)
import scipy.sparse.csgraph as cg,scipy.sparse as sp
e=t.edges_unique; _,l=cg.connected_components(sp.coo_matrix((np.ones(len(e)),(e[:,0],e[:,1])),shape=(len(V),)*2)); b=np.argmax(np.bincount(l)); t.update_faces(l[t.faces[:,0]]==b); t.remove_unreferenced_vertices(); t.export(out+'.ply'); print(len(t.vertices))
