import numpy as np,glob,sys; from PIL import Image; from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator as PI
A=sys.argv[1]; out={}
def rs(a,w,h): return np.asarray(Image.fromarray(a.astype(np.float32)).resize((w,h),Image.LANCZOS))
def prep(n,H=640):
    r=np.load(f'rel/{n}.npy'); g=np.asarray(Image.open(f'rel/{n}_g.png'),np.float32)/255; h,w=r.shape
    ar=None
    if n in ('n3','n4'):                                   # 감실 상: 거신광 모양으로 오려낸다
        Y,X=np.mgrid[0:h,0:w]; Y=Y/h; X=(X/w-{'n3':.47,'n4':.50}[n])/.40; ar=(np.abs(X)<np.sqrt(np.clip(1-np.clip((.42-Y)/.38,0,1)**2,0,1))*(.80+.20*np.clip((Y-.4)/.25,0,1)))&(Y<.975)
        r=r-np.percentile(r[ar],8)
    r=np.clip(r/np.percentile(r if ar is None else r[ar],99.3),-.05,1.15).astype(np.float64); r=np.where(r>0,np.abs(r)**.85,r)
    l=np.log(g+.08); r=r+.022*np.clip(nd.gaussian_filter(l,1.3)-nd.gaussian_filter(l,7),-.5,.5)       # 잔주름·장식선
    W=int(round(H*w/h)) if n[0]=='n' and n[1].isdigit() else 290
    r=rs(r,W,H)
    if ar is not None: return np.where(rs(ar*1.,W,H)>.5,np.maximum(r,-.1),-.2)
    e=np.minimum(np.minimum(np.arange(H),H-1-np.arange(H))[:,None],np.minimum(np.arange(W),W-1-np.arange(W))[None])
    return r*np.clip(e/10,0,1)
for f in sorted(glob.glob('rel/*.npy')): n=f[4:-4]; out[n]=prep(n)
d8,d7=out['disciple8'],out['disciple7']; k=int(640*.80); up=rs(d8,290,k); t=np.clip((np.arange(640)-k+60)/50,0,1)[:,None]   # 제자8: 사진이 잘린 발 부분은 제자7에서
full=np.zeros((640,290),np.float32); full[:k]=up; full[k:]=up[-12:-11]; out['disciple8']=full*(1-t)+d7*t
np.savez_compressed(A+'/reliefs.npz',**{n:np.round((v+.2)/1.6*65535).clip(0,65535).astype(np.uint16) for n,v in out.items()})
