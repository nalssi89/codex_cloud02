import numpy as np; from scipy import ndimage as nd
import os,shutil
if not os.path.exists('al3_orig.npz'): shutil.copy('al3.npz','al3_orig.npz')
Z=dict(np.load('al3_orig.npz')); A=np.load('al.npz')['depth'][0].astype(float); D=Z['depth'].astype(float); m=Z['mask'][0]; w=m.astype(float); g=lambda x,s:nd.gaussian_filter(x*w,s)/np.maximum(nd.gaussian_filter(w,s),1e-3); A=np.where(np.isfinite(A)&(A>.2)&(A<2),A,D[0]); c=np.exp(g(np.log(D[0]/A),14)); s=A.shape[0]; v,u=np.mgrid[:s,:s]; box=nd.gaussian_filter(((v>30*s/2550)&(v<560*s/2550)&(u>1010*s/2550)&(u<1650*s/2550)).astype(float),6); D[0]=D[0]*(1-box)+A*c*box; Z['depth']=D.astype(np.float32); np.savez('al3.npz',**Z)
