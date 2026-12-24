import numpy as np,sys; from scipy import ndimage as nd; import pymeshlab as ml
src=open('fuse2.py').read(); a=src.index("if box: lo"); sys.argv=['x','.002','zz']; exec(src[:a])      # 정합까지 재사용
np.savez('al2.npz',depth=D.astype(np.float32),mask=Mk,ext=E,K=K,names=Z['names'])
# 좌대 윗면 평면 → 위쪽 방향
P=np.concatenate([pts(i,me[i]&(co[i]>.15),41) for i in range(N) if n[i][0] in 'bc']); low=P[P[:,1]>np.percentile(P[:,1],70)]; rng=np.random.default_rng(1); best=(0,)
for _ in range(4000):
    q=low[rng.choice(len(low),3,False)]; nn=np.cross(q[1]-q[0],q[2]-q[0]); l=np.linalg.norm(nn)
    if l<1e-6: continue
    nn/=l; nn*=np.sign(-nn[1]); 
    if nn[1]>-.8: continue
    e=np.abs((low-q[0])@nn)<.004; c=e.sum()
    if c>best[0]: best=(c,nn,q[0],e)
q=low[best[3]]; c0=q.mean(0); up=np.linalg.svd(q-c0,full_matrices=False)[2][2]; up*=np.sign(-up[1]); print('plane inliers',best[0],len(low),'up',up.round(3),'tilt deg',np.degrees(np.arccos(-up[1])).round(1))
PT,NM=[],[]
G=[nd.gaussian_filter(d,1.2) for d in D]
sc=[W[i]*co[i]**1.2 for i in range(N)]
for i in range(N):
    m=nd.binary_erosion(Mk[i],iterations=9)&(co[i]>.27); x0,x1=0,0
    z=G[i]; jump=nd.maximum_filter(z,9)-nd.minimum_filter(z,9); m&=jump<.028
    v,u=np.nonzero(m); st=2 if n[i][0] in 'ab' else 3; k=(v%st==0)&(u%st==0); v,u=v[k],u[k]; zz=D[i][v,u]; c=np.stack([(u-s/2)/K[i,0,0]*zz,(v-s/2)/K[i,1,1]*zz,zz],1); X=(c-E[i,:3,3])@E[i,:3,:3]
    f=K[i,0,0]; gx=nd.sobel(z,1)/8; gy=nd.sobel(z,0)/8; zg=z[v,u]; nn=np.stack([gx[v,u]*f/zg,gy[v,u]*f/zg,-(1+((u-s/2)*gx[v,u]+(v-s/2)*gy[v,u])/zg)],1); nn/=np.linalg.norm(nn,axis=1)[:,None]; nn=nn@E[i,:3,:3]
    keep=np.ones(len(X),bool); my=sc[i][v,u]
    for j in range(N):
        if j==i: continue
        uu,vv,zz=proj(X,j); ok=(uu>2)&(vv>2)&(uu<s-3)&(vv<s-3)&(zz>.05); ui,vi=uu.clip(0,s-1).astype(int),vv.clip(0,s-1).astype(int)
        out=ok&~nd.binary_dilation(Mk[j],iterations=9)[vi,ui]
        if n[j][0] in 'abfgh':                       # 윤곽 밖으로 삐져나간 점 제거
            im=nd.binary_erosion(np.asarray(__import__('PIL.Image',fromlist=['x']).open(f'mv/{n[j]}.png').convert('L').resize((s,s)))>0,iterations=12) if (j,'im') not in globals().setdefault('_c',{}) else _c[j,'im']; _c[j,'im']=nd.binary_closing(im,iterations=6); keep&=~(out&_c[j,'im'][vi,ui])
        r=zz/D[j][vi,ui]-1; good=ok&me[j][vi,ui]; same=good&(np.abs(r)<.035); o=sc[j][vi,ui]
        keep&=~(same&((o>my*1.0)|((o==my)&(j<i))))                          # 더 잘 본 사진에 양보
        keep&=~(good&(r<-.035)&(o>.45))                                       # 다른 사진의 표면 앞에 떠 있는 점
    PT.append(X[keep]); NM.append(nn[keep]); print(n[i],len(X),'→',keep.sum())
X=np.concatenate(PT); Nn=np.concatenate(NM); np.savez('cloud.npz',X=X,N=Nn,view=np.concatenate([[i]*len(p) for i,p in enumerate(PT)]),up=up,c0=c0)
ms=ml.MeshSet(verbose=False); ms.add_mesh(ml.Mesh(vertex_matrix=X,v_normals_matrix=Nn)); ms.generate_surface_reconstruction_screened_poisson(depth=9,samplespernode=3.,pointweight=2.,preclean=True); m=ms.current_mesh(); import trimesh; t=trimesh.Trimesh(m.vertex_matrix(),m.face_matrix(),process=False); print(len(t.vertices),t.bounds.round(2)); t.export('p1.ply')
