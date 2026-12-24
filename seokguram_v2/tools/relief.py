import numpy as np,onnxruntime as ort,sys,os
from PIL import Image,ImageFile; ImageFile.LOAD_TRUNCATED_IMAGES=True; Image.MAX_IMAGE_PIXELS=None
from scipy import ndimage as nd
D='../refs_new/'
B=dict(guanyin=('guanyin_1',.26,.80,.02,.985),brahma=('brahma_1',.25,.76,.01,.985),indra=('indra_1',.22,.77,.01,.985),
 manjusri=('bodhisattva_1',.24,.77,.01,.98),samantabhadra=('bodhisattva_2',.21,.75,.01,.98),
 disciple1=('disciple_1',.24,.78,.01,.98),disciple2=('disciple_2',.30,.80,.02,.98),disciple3=('disciple_3',.24,.76,.01,.98),
 disciple4=('disciple_4',.20,.75,.02,.98),disciple5=('disciple_5',.23,.74,.02,.98),disciple6=('disciple_6',.17,.72,.02,.97),
 disciple7=('disciple_7',.27,.79,.02,.98),disciple8=('disciple_8_upper_cropped',.24,.78,.03,.985),disciple9=('../nr/29',.2,.8,.02,.915),vajra1=('v1',0,1,0,1),n1=('n1',0,1,0,1),n2=('n2',0,1,0,1),n3=('n3',0,1,0,1),n4=('n4',0,1,0,1),disciple10=('disciple_10',.19,.74,.03,.98),
 guardian2=('guardian_2',.26,.75,.05,.92),guardian3=('guardian_3',.25,.75,.04,.90),guardian4=('guardian_4',.25,.64,.03,.93),
 guardian7=('guardian_7',.20,.76,.04,.97),guardian6=('guardian_6_upper_cropped',.24,.74,.04,.98),vajra2=('inwang_right_1',.27,.71,.07,.96),
 king1=('kings_jeungjang_gwangmok',.09,.505,.115,.86),king2=('kings_jeungjang_gwangmok',.53,.89,.115,.86))
o=ort.SessionOptions(); o.intra_op_num_threads=2
ses=ort.InferenceSession('da2/onnx/model.onnx',o)
def infer(g):
    x=np.repeat(g[...,None],3,2); x=(x-[.485,.456,.406])/[.229,.224,.225]
    return ses.run(None,{ses.get_inputs()[0].name:x.transpose(2,0,1)[None].astype(np.float32)})[0][0]
def multi(g,base,levels):
    '''전체 추정 뒤 겹치는 조각별 고해상 추정을 맞춰 넣어 세부를 살린다'''
    H,W=g.shape; k=base/max(H,W); hh,ww=[max(14,int(round(v*k/14))*14) for v in (H,W)]
    q=np.asarray(Image.fromarray(g).resize((ww,hh),Image.LANCZOS)); d=rs((infer(q)+infer(q[:,::-1])[:,::-1])/2,W,H)
    for t in levels:                       # t: 원본 픽셀 단위 조각 크기
        acc=np.zeros_like(g); wt=np.zeros_like(g)+1e-6
        ys=np.unique(np.linspace(0,max(0,H-t),max(1,int(np.ceil((H-t)/(t*.55)))+1)).astype(int)); xs=np.unique(np.linspace(0,max(0,W-t),max(1,int(np.ceil((W-t)/(t*.55)))+1)).astype(int))
        for y in ys:
            for x in xs:
                c=g[y:y+t,x:x+t]; a,b=c.shape; e=d[y:y+t,x:x+t]
                hh,ww=[max(14,int(round(v*770/t/14))*14) for v in (a,b)]
                p=rs(infer(np.asarray(Image.fromarray(c).resize((ww,hh),Image.LANCZOS))),b,a)
                m,n=np.polyfit(p[::8,::8].ravel(),e[::8,::8].ravel(),1); p=max(m,0)*p+n
                s=t/9; p=e+(p-nd.gaussian_filter(p,s))-(e-nd.gaussian_filter(e,s))   # 고주파만 교체
                w=np.outer(np.hanning(a+2)[1:-1],np.hanning(b+2)[1:-1])+1e-4; acc[y:y+t,x:x+t]+=p*w; wt[y:y+t,x:x+t]+=w
        d=acc/wt
    return d.astype(np.float32)
def rs(a,w,h): return np.asarray(Image.fromarray(a.astype(np.float32)).resize((w,h),Image.BICUBIC))
os.makedirs('rel',exist_ok=True)
if __name__=='__main__':
  for n in sys.argv[1:]:
      f,x0,x1,y0,y1=B[n]; im=Image.open(D+f+'.jpg').convert('L'); W,H=im.size
      im=im.crop((int(x0*W),int(y0*H),int(x1*W),int(y1*H))); w,h=im.size
      hh=1680; ww=int(round(hh*w/h/14))*14
      g=np.asarray(im.resize((ww,hh),Image.LANCZOS),np.float32)/255
      lo=nd.gaussian_filter(g,60); g2=np.clip(g/(lo+.12)*.45,0,1)          # 조명 고르게
      g2=g2**.8
      d=multi(g2.astype(np.float32),1120,[ww])
      # 배경면 제거: 아래쪽 분위수에 평면을 맞춘다
      yy,xx=np.mgrid[0:hh,0:ww]; yy=yy/hh-.5; xx=xx/ww-.5; A=np.stack([np.ones_like(xx),xx,yy,xx*xx,yy*yy],-1).reshape(-1,5); v=d.ravel(); m=np.ones(v.size,bool)
      for _ in range(12):
          c=np.linalg.lstsq(A[m][::7],v[m][::7],rcond=None)[0]; r=v-A@c; s=np.median(np.abs(r[m]))*1.5; m=(r<s*.9)&(r>-s*3)
      r=r.reshape(hh,ww); np.save(f'rel/{n}.npy',r.astype(np.float32)); Image.fromarray((g*255).astype('uint8')).save(f'rel/{n}_g.png'); print(n,ww,hh,flush=True)
