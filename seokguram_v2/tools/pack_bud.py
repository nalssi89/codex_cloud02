import numpy as np,glob,sys; from PIL import Image; from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator as PI
A=sys.argv[1]; out={}
def rs(a,w,h): return np.asarray(Image.fromarray(a.astype(np.float32)).resize((w,h),Image.LANCZOS))
# ---- 본존
d=np.load('bud_d.npy'); H,W=d.shape; u=W/900
from PIL import ImageDraw
poly=[(90,0),(520,0),(520,535),(492,556),(425,562),(360,577),(250,575),(185,562),(130,556),(100,538)]
p=Image.new('L',(W,H),0); ImageDraw.Draw(p).polygon([(x*W/600,y*W/600) for x,y in poly],fill=255)
m=(np.asarray(Image.open('m_bi.png').resize((W,H),Image.LANCZOS))>128)&(np.asarray(p)>0); m=nd.binary_opening(m,iterations=6)
lb,c=nd.label(m); m=lb==1+np.argmax(np.bincount(lb.ravel())[1:]); m=~nd.binary_opening(~m,iterations=3)|m
g=np.asarray(Image.open('../ref/ref_full.png').convert('L').resize((W,H)),np.float32)/255
# 얼굴: 밝은 쪽 절반으로 다시 추정한 깊이를 맞춰 넣는다
fd=np.load('face_d.npy'); im=np.asarray(Image.open('../ref/ref_full.png').convert('L'),np.float32)/255; q=W/2537
R=im[60:840,1318:1648]; sy=np.concatenate([R[:,::-1],R],1); fw,fh=int(660*q),int(780*q); x0,y0=int(round((1318-330)*q)),int(round(60*q))
fd=rs(fd,fw,fh); sy=rs(sy,fw,fh); sl=(slice(y0,y0+fh),slice(x0,x0+fw)); mm=nd.binary_erosion(m,iterations=12)[sl]; Yk=np.arange(y0,y0+fh)/u
sel=mm&(Yk[:,None]<250); a,b=np.polyfit(fd[sel],d[sl][sel],1); w=nd.gaussian_filter(mm.astype(np.float32),5)*np.clip((272-Yk)/22,0,1)[:,None]*np.minimum(1,np.minimum(np.arange(fw),fw-1-np.arange(fw))/20)[None]
d[sl]=d[sl]*(1-w)+(a*fd+b)*w; g[sl]=g[sl]*(1-w)+sy*w
core=nd.binary_erosion(m,iterations=11); ii=nd.distance_transform_edt(~core,return_indices=True)[1]; b=nd.gaussian_filter(d[ii[0],ii[1]],4); d=np.where(core,d,b)
l=np.log(g+.06)
yy=np.arange(H)/u
rows=[0,45,190,250,300,390,530,630,730,795,900]; s=[.22,.22,.22,.22,.27,.35,.36,.50,.36,.34,.34]
d0=[3.66,3.66,5.04,4.53,3.4,4.08,3.75,4.49,5.19,4.92,4.73]; z0=[.76,.76,1.06,.95,.62,.97,.96,1.60,2.12,2.10,2.12]
s=np.array(s); c=np.array(z0)-s*np.array(d0); S_=nd.gaussian_filter1d(PI(rows,s)(yy),25); C=nd.gaussian_filter1d(PI(rows,c)(yy),25)
hp=d-nd.gaussian_filter(d,14); hp=np.clip(hp,-.12,.12)*nd.gaussian_filter(nd.binary_erosion(m,iterations=14).astype(np.float32),4)
yw=np.clip((yy-262)/25,0,1)[:,None]      # 옷주름은 또렷하게, 얼굴은 그대로
zf=C[:,None]+S_[:,None]*(d+hp*(.10+.65*yw))
det=np.clip(nd.gaussian_filter(l,1.5)-nd.gaussian_filter(l,8),-.4,.4); xx=np.arange(W)/u
hair=np.clip((118-yy)/6,0,1)[:,None]*np.clip((yy-38)/10,0,1)[:,None]; zf+=det*(.008*yw+.045*hair)
# 윤곽: 앞면을 가장자리에서 둥글게 넘기고, 거기서 등 쪽으로 이어 붙인다
Dm=nd.distance_transform_edt(m)/u
turn=PI([0,60,190,262,300,500,640,720,800,900],[.16,.20,.17,.16,.24,.24,.30,.42,.30,.06])(yy)[:,None]; wid=PI([0,190,300,600,720,800,900],[16,13,17,18,26,14,5])(yy)[:,None]
qq=np.clip(Dm/wid,0,1); zf=zf-turn*(1-np.sqrt(1-(1-qq)**2))
ds=4; ms=m[::ds,::ds]; z=zf[::ds,::ds]; edge=ms&~nd.binary_erosion(ms); idx=nd.distance_transform_edt(~edge,return_indices=True)[1]; f=nd.gaussian_filter(z[idx[0],idx[1]],2); f0=f.copy()
for _ in range(700): f=np.where(edge|~ms,f0,nd.uniform_filter(f,5))
f=rs(f,W,H); half=np.array([Dm[r].max() for r in range(H)]); half=np.maximum(nd.gaussian_filter1d(half,30),12)[:,None]
bt=nd.gaussian_filter1d(PI([0,45,120,200,262,300,400,560,700,800,900],[.56,.56,.42,.44,.38,.16,.02,.0,.02,.10,.3])(yy),20)[:,None]
qb=np.clip(Dm/(half*.95),0,1); qb=np.sqrt(1-(1-qb)**2); zb=f+(np.minimum(bt,f-.02)-f)*qb
wt=nd.gaussian_filter(m.astype(np.float32),10); sm=nd.gaussian_filter(np.where(m,zb,0),10)/np.maximum(wt,1e-3); zb=np.where(Dm>5,sm,zb*(1-Dm/5).clip(0,1)+sm*(Dm/5).clip(0,1))
zb=np.where(m,np.minimum(zb,zf-.0015),0)
np.savez_compressed(A+'/buddha.npz',front=np.round(np.clip(zf,-.2,3)*20000+5000).astype(np.uint16),back=np.round(np.clip(zb,-.2,3)*20000+5000).astype(np.uint16),mask=np.packbits(m),shape=np.array(m.shape),px=np.array(.00435/u))
print(m.shape,m.sum())
