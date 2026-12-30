"""기관별·평균 예보의 다음 달 기온 성적을 ECMWF와 견준다."""
import sys;from pathlib import Path;sys.path.insert(0,str(Path(__file__).parent.parent))
import temp as T,fetch_seas as F,numpy as np,pandas as pd,itertools
nat=T.monthly().mean(axis=1);have=[c for c in F.MODELS if (F.OUT/f'{c}.csv').exists()]
D={c:T.table([c]) for c in have};print({c:(d.init.min().year,d.init.max(),d.groupby(d.target.dt.year).size().min()) for c,d in D.items()})
def run(ms,mode='both'):
    d=pd.concat([D[m] for m in ms]);r=[]
    for y in range(2011,2027):
        s=T.anomalies(d,'t',y)[2]
        for m in range(1,13):
            t=pd.Timestamp(y,m,1)
            if t in nat.index and not np.isnan(nat[t]) and t in s.index: r.append((y,m,T.crps(*T.predict(nat,s,y,m,mode),nat[t])))
    return pd.DataFrame(r,columns=['y','m','e']).set_index(['y','m']).e
tr=run(have[:1],'trend');E={c:run([c]) for c in have};E['all']=run(have)
b=E['ecmwf'];g=np.random.default_rng(0)
for k,e in E.items():
    z=pd.concat([e,tr,b],axis=1,keys=list('etb')).dropna().groupby('y').sum();B=[z.iloc[g.integers(0,len(z),len(z))].sum() for _ in range(1000)]
    print(k,len(e),'vs trend',round(1-z.e.sum()/z.t.sum(),3),'vs ecmwf',round(1-z.e.sum()/z.b.sum(),3),np.percentile([1-q.e/q.b for q in B],[2.5,97.5]).round(3))
