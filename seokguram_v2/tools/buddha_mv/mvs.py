import sys,time,types,numpy as np,torch,glob; sys.path.insert(0,'da3/src')
class _M(types.ModuleType):
    def __getattr__(s,k): 
        if k.startswith('__'): raise AttributeError(k)
        return lambda *a,**q: None
for m in ('open3d','pycolmap'): sys.modules[m]=_M(m)          # 내보내기에만 쓰는 부품
torch.jit.script=lambda f=None,*a,**k: f
from depth_anything_3.api import DepthAnything3
m=DepthAnything3.from_pretrained('da3b').eval(); res=int(sys.argv[1]); out=sys.argv[2]; fs=[f'mv/{n}.png' for n in sys.argv[3].split(',')]
t=time.time(); 
with torch.inference_mode(): p=m.inference(fs,process_res=res,ref_view_strategy='first')
print(time.time()-t,p.depth.shape,p.extrinsics.shape); np.savez(out,depth=p.depth,conf=p.conf,ext=p.extrinsics,K=p.intrinsics,img=p.processed_images,names=sys.argv[3])
for n,e,k in zip(fs,p.extrinsics,p.intrinsics): R,T=e[:3,:3],e[:3,3]; print(n,np.round(-R.T@T,2),np.round(R[2],2),np.round(k[0,0]/k[0,2]/2,2))
