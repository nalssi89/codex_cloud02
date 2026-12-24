import numpy as np,sys; from PIL import Image; from scipy import ndimage as nd
def load(f):
    Z=np.load(f); n=str(Z['names']).split(','); s=Z['depth'].shape[1]
    M=[nd.binary_erosion(np.asarray(Image.open(f'mk/{k}.png').convert('L').resize((s,s)))>128,iterations=3) for k in n]
    return n,Z['depth'].astype(np.float64),Z['ext'].astype(np.float64),Z['K'].astype(np.float64),M,Z['conf']
def pts(d,E,K,m,st=1):
    v,u=np.nonzero(m); v,u=v[::st],u[::st]; z=d[v,u]; c=np.stack([(u-K[0,2])/K[0,0]*z,(v-K[1,2])/K[1,1]*z,z],1); return (c-E[:3,3])@E[:3,:3]
if __name__=='__main__':
    n,D,E,K,M,C=load(sys.argv[1]); s=D.shape[1]; size=np.ptp(pts(D[0],E[0],K[0],M[0]),0).max(); print('statue size',size)
    print('median |dz|/size %, inside-mask %'); 
    for i in range(len(n)):
        X=pts(D[i],E[i],K[i],M[i],7); row=[]
        for j in range(len(n)):
            c=X@E[j][:3,:3].T+E[j][:3,3]; u=c[:,0]/c[:,2]*K[j][0,0]+K[j][0,2]; v=c[:,1]/c[:,2]*K[j][1,1]+K[j][1,2]; ok=(c[:,2]>0)&(u>0)&(v>0)&(u<s-1)&(v<s-1); ui,vi=u[ok].astype(int),v[ok].astype(int); mm=nd.binary_dilation(M[j],iterations=4)[vi,ui]; e=c[ok,2]-D[j][vi,ui]; m2=M[j][vi,ui]
            e=e[m2]; e=e[np.abs(e)<.12*size]; row.append(f'{100*np.median(np.abs(e))/size:4.1f}/{100*mm.mean():3.0f}' if len(e) else ' -- ')
        print(f'{n[i]:9s}',' '.join(row))
