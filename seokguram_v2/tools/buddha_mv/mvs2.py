import sys,re; src=open('mvs.py').read(); src=src[:src.index("fs=[f'mv/")]; sys.argv=['x','700','mv4.npz','']+sys.argv[1:]
exec(src.rstrip().rstrip(';'))
z=np.load('mv3.npz'); n=str(z['names']).split(','); s=z['depth'].shape[1]; k=2016/s
E=np.tile(np.eye(4),(len(n),1,1)); E[:,:3]=z['ext']; K=z['K'].copy(); K[:,:2]*=k
from PIL import Image
im=[]
for a in n:
    g=np.asarray(Image.open(f'mv/{a}.png').convert('RGB')); m_=np.asarray(Image.open(f'mk/{a}.png').convert('L'))[...,None]/255.; im.append(Image.fromarray(g))
with torch.inference_mode(): p=m.inference(im,extrinsics=E.astype(np.float32),intrinsics=K.astype(np.float32),process_res=700,ref_view_strategy='first',align_to_input_ext_scale=True)
d=p.depth; print(d.shape, np.abs(p.extrinsics[:,:3]-E[:,:3]).max(), p.intrinsics[0,0,0],z['K'][0,0,0])
np.savez('mv4.npz',depth=d,conf=p.conf,ext=z['ext'],K=z['K'],names=z['names'])
