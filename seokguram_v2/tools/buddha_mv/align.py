import numpy as np; from cons import load; from scipy import ndimage as nd; from PIL import Image; from relief import rs
n,D,E,K,M,C=load('mv5.npz'); s=D.shape[1]; Q=1344; k=Q/s; use=[i for i,a in enumerate(n) if a[0] in 'abcefgh']
bf=lambda x,r: nd.uniform_filter(x,2*r+1,mode='constant')
out=[]; mk=[]
for i in use:
    a=n[i]; m=np.asarray(Image.open(f'mk/{a}.png').convert('L').resize((Q,Q),Image.LANCZOS))>128
    if a[0]=='a':
        d=np.load('bud_d.npy'); fd=np.load('face_d.npy'); H,W=d.shape; q=W/2537; u=W/900; fw,fh=int(660*q),int(780*q); x0,y0=int(round(993*q)),int(round(60*q)); f=rs(fd,fw,fh); Y=np.arange(y0,y0+fh)/u; sl=(slice(y0,y0+fh),slice(x0,x0+fw))
        mm=nd.binary_erosion(np.asarray(Image.open('m_bi.png').resize((W,H)))>128,iterations=12)[sl]; sel=mm&(Y[:,None]<250); p=np.polyfit(f[sel],d[sl][sel],1); w=nd.gaussian_filter(mm.astype(np.float32),5)*np.clip((272-Y)/22,0,1)[:,None]*np.minimum(1,np.minimum(np.arange(fw),fw-1-np.arange(fw))/20)[None]; d[sl]=d[sl]*(1-w)+np.polyval(p,f)*w
        W0,H0=2537,2550; sc=2016/2550; X=int(round((2550-2537)//2*sc)); o=np.full((2016,2016),d.min(),np.float32); t=rs(d,int(round(2537*sc)),2016); o[:,X:X+t.shape[1]]=t; I=rs(o,Q,Q)
    else:
        o=np.load(f'hi_{a}.npy'); I=np.where(np.isfinite(o),o,np.nanmin(o)); I=rs(I,Q,Q)
    z=D[i].copy(); mi=M[i]; ii=nd.distance_transform_edt(~mi,return_indices=True)[1]; z=z[ii[0],ii[1]]; p=1/rs(z,Q,Q).astype(np.float64); me=nd.binary_erosion(m,iterations=5); ii=nd.distance_transform_edt(~me,return_indices=True)[1]; I=I[ii[0],ii[1]].astype(np.float64); w=me.astype(np.float64)
    A=np.zeros_like(p); B=np.zeros_like(p); gI=I[me].std()
    r=int(.05*Q); N=np.maximum(bf(w,r),1e-6); mI,mp=bf(I*w,r)/N,bf(p*w,r)/N; vI=bf(I*I*w,r)/N-mI**2; c=bf(I*p*w,r)/N-mI*mp; ga=np.cov(I[me],p[me]); ga=ga[0,1]/ga[0,0]; eps=(.12*gI)**2; al=(c+eps*ga)/(vI+eps); al=np.clip(al,.35*ga,2.5*ga); be=mp-al*mI; al,be=bf(al*w,r)/N,bf(be*w,r)/N
    zz=1/(al*I+be); out.append(zz.astype(np.float32)); mk.append(m); e=np.abs(zz*p-1)[me]; print(a,'detail-vs-base median %.2f%% p95 %.2f%%'%(100*np.median(e),100*np.percentile(e,95)))
K2=K[use].copy(); K2[:,:2]*=k; np.savez('al.npz',depth=np.array(out),mask=np.array(mk),ext=E[use],K=K2,names=','.join(n[i] for i in use))
