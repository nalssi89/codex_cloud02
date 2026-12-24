import numpy as np; from PIL import Image; from relief import multi,rs; from scipy import ndimage as nd
im=np.asarray(Image.open('../ref/ref_full.png').convert('L'),np.float32)/255
from scipy.ndimage import affine_transform as _A
th=np.radians(1.2); _c=np.array([420.,1323.]); _R=np.array([[np.cos(th),-np.sin(th)],[np.sin(th),np.cos(th)]]); rotim=lambda a:_A(a,_R,offset=_c-_R@_c,order=1,mode='nearest')
im=rotim(im); cx=1323; hw=330; y0,y1=60,840
R=im[y0:y1,cx:cx+hw]; sym=np.concatenate([R[:,::-1],R],1)
m=np.asarray(Image.open('m_bi.png').resize(im.shape[::-1],Image.LANCZOS),np.float32); m=rotim(m)[y0:y1,cx:cx+hw]/255; m=np.concatenate([m[:,::-1],m],1)
sym=sym*m+.08*(1-m); lo=nd.gaussian_filter(sym,70)/np.maximum(nd.gaussian_filter(m,70),.2); g=np.clip(sym/(lo+.1)*.45,0,1)**.8
g=rs(g,1320,1560).clip(0,1)
d=multi(g,1036,[900,520]); d=(d+d[:,::-1])/2; np.save('face_d.npy',d)
mm=rs(m,1320,1560)>.5; x=np.where(mm,d,d[mm].min()); gy,gx=np.gradient(nd.gaussian_filter(x,1.5)*330); z=1/np.sqrt(gx**2+gy**2+1); s=np.clip((gx*.6+gy*.3+.7)*z,0,1)
w=Image.new('L',(1520,600)); w.paste(Image.fromarray((g*255).astype('uint8')).resize((507,600)),(0,0)); w.paste(Image.fromarray(((x-x.min())/np.ptp(x)*255).astype('uint8')).resize((507,600)),(507,0)); w.paste(Image.fromarray((s*255).astype('uint8')).resize((507,600)),(1013,0)); w.save('vf.png')
