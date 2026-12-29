import numpy as np
from pathlib import Path
import numba as nb
P=Path(__file__).parent
nb.set_num_threads(20)
@nb.njit(parallel=True,fastmath=True)
def shade(a,emission):
    nx,ny,nz=a.shape
    out=np.zeros((nz,ny,nx,4),np.uint8)
    for i in nb.prange(nx):
        for j in range(ny):
            for k in range(nz):
                rho=a[i,j,k]
                if rho<=0:continue
                shadow=0.;ao=0.
                for d in range(1,95,3):
                    x=i+d;y=j+int(.191*d);z=k+int(.371*d)
                    if x>=nx or y>=ny or z>=nz or shadow>6.:break
                    shadow+=a[x,y,z]*.287
                for d in range(1,63,5):
                    if k+d>=nz or j-d<0:break
                    ao+=.167*(a[i,j-d,k+d]+a[i,j,k+d]+.64*a[i,j-d,k])
                out[k,j,i,0]=min(255,int(rho*230))
                out[k,j,i,1]=min(255,int(255*np.exp(-shadow*.922)))
                out[k,j,i,2]=min(255,int(255*(.142+.858*np.exp(-ao*.37))))
                out[k,j,i,3]=min(255,int(255*emission[i,j,k]))
    return out
a=np.load(P.parent/'GroundCloud.npz')
field=shade(a['density'],a['ember'])
np.save(P/'cache/Steam.npy',field)
b=np.load(P.parent/'Venting.npz')
np.save(P/'cache/Condensation.npy',np.uint8(np.clip(b['density'].transpose(2,1,0)*660,0,255)))
print(field.shape,field.max())
