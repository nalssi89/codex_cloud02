import sys,numpy as np,onnxruntime as ort
from PIL import Image
src,out,model=sys.argv[1:4]
im=Image.open(src).convert('RGB'); a=np.asarray(im.resize((1024,1024),Image.LANCZOS),np.float32)/255
if 'isnet' in model: a=(a-0.5)/1.0
else: a=(a-[0.485,0.456,0.406])/[0.229,0.224,0.225]
s=ort.InferenceSession(model); y=s.run(None,{s.get_inputs()[0].name:a.transpose(2,0,1)[None].astype(np.float32)})[0][0,0]
if 'isnet' not in model: y=1/(1+np.exp(-y))
y=(y-y.min())/(y.max()-y.min())
Image.fromarray((y*255).astype('uint8')).resize(im.size,Image.LANCZOS).save(out)
