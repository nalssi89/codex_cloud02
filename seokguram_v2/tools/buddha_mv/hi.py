import sys,numpy as np; from PIL import Image; from scipy import ndimage as nd; from relief import multi,rs
for a in sys.argv[1:]:
    g=np.asarray(Image.open(f'mv/{a}.png').convert('L'),np.float32)/255; m=np.asarray(Image.open(f'mk/{a}.png').convert('L'),np.float32)/255
    y,x=np.nonzero(m>.5); p=40; y0,y1,x0,x1=max(0,y.min()-p),min(2016,y.max()+p),max(0,x.min()-p),min(2016,x.max()+p); c=(slice(y0,y1),slice(x0,x1)); g=g[c]; m=m[c]
    lo=nd.gaussian_filter(g*m,70)/np.maximum(nd.gaussian_filter(m,70),.15); q=np.clip(g/(lo+.09)*.45,0,1)**.75; q=q*(.25+.75*m)
    s=max(q.shape); d=multi(q.astype(np.float32),1036,[int(s*.55),int(s*.30)] if a[0] in 'bgh' else [int(s*.55)]); o=np.full((2016,2016),np.nan,np.float32); o[c]=d; np.save(f'hi_{a}.npy',o); print(a,d.shape,flush=True)
