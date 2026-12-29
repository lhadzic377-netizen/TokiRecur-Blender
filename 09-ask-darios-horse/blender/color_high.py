import sys, numpy as np
from multiprocessing import Pool
import horse_field as H, coat
def job(p):
    g=H.gradient(p); n=g/np.maximum(np.linalg.norm(g,axis=1),1e-6)[:,None]
    c,r,a=coat.coat(p,n)
    return np.concatenate([c,r[:,None],a[:,None]],1)
if __name__=="__main__":
    f=sys.argv[1]; d=np.load(f); V=d["V"].astype(float)
    with Pool(28) as pool: C=np.concatenate(pool.map(job,[V[i:i+12000] for i in range(0,len(V),12000)],1))
    np.savez(f,V=d["V"],F=d["F"],C=C.astype(np.float32)); print(C.min(0),C.max(0))
