import sys,numpy as np,torch,cv2,kornia.feature as KF; from PIL import Image
torch.set_num_threads(4); net=KF.LoFTR(pretrained='outdoor').eval(); R=720
def prep(n):
    a=np.asarray(Image.open(f'mv/{n}.png').convert('L')); m=np.asarray(Image.open(f'mk/{n}.png').convert('L'))>128
    y,x=np.nonzero(m); x0,x1,y0,y1=x.min(),x.max(),y.min(),y.max(); s=max(x1-x0,y1-y0)*1.04; cx,cy=(x0+x1)/2,(y0+y1)/2; A=np.float32([[R/s,0,R/2-cx*R/s],[0,R/s,R/2-cy*R/s]])
    g=cv2.warpAffine(a,A,(R,R),flags=cv2.INTER_AREA); g=cv2.createCLAHE(3,(6,6)).apply(g); mm=cv2.warpAffine(m.astype(np.uint8),A,(R,R)); return torch.from_numpy(g)[None,None].float()/255,mm,s/R,np.array([cx-s/2,cy-s/2])
C={}
for pr in sys.argv[1:]:
    a,b=pr.split(':'); 
    for n in (a,b): C.setdefault(n,prep(n))
    with torch.inference_mode(): o=net({'image0':C[a][0],'image1':C[b][0]})
    p,q,c=o['keypoints0'].numpy(),o['keypoints1'].numpy(),o['confidence'].numpy(); k=(c>.35)&(C[a][1][p[:,1].astype(int).clip(0,R-1),p[:,0].astype(int).clip(0,R-1)]>0)&(C[b][1][q[:,1].astype(int).clip(0,R-1),q[:,0].astype(int).clip(0,R-1)]>0)
    p=p[k]*C[a][2]+C[a][3]; q=q[k]*C[b][2]+C[b][3]; inl=0
    if len(p)>15: F,i=cv2.findFundamentalMat(p,q,cv2.USAC_MAGSAC,8,.999,20000); i=i.ravel()>0 if i is not None else np.zeros(len(p),bool); p,q=p[i],q[i]; inl=len(p)
    np.savez(f'mt_{a}__{b}.npz',p=p,q=q); print(a,b,int(k.sum()),inl,flush=True)
