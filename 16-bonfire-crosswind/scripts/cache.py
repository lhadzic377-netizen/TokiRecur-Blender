import sys, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wood import *
import openvdb as vdb

data=TMP/'bake'
dest=TMP/'volumes'
dest.mkdir(exist_ok=True)
take=np.load(data/'take.npz')
offset=take['origin']
dx=float(take['dx'])
start=time.monotonic()
def volume(raw,scale,name):
    pitch=dx*scale
    grid=vdb.FloatGrid()
    grid.name=name
    matrix=np.eye(4)
    matrix[:3,:3]*=pitch
    matrix[3,:3]=dx/2-offset
    grid.transform=vdb.createLinearTransform(matrix.tolist())
    grid.saveFloatAsHalf=True
    grid.copyFromArray(np.ascontiguousarray(raw.T,dtype='f')/255)
    grid.prune()
    return grid

def pack(i):
    data_in=np.load(data/f'{i:04d}.npz')
    e,sm=data_in['e'],data_in['sm']
    e[e<7]=0
    sm[sm<5]=0
    f=volume(e,1,'incandescence')
    s=volume(sm,3,'soot')
    filename=dest/f'crosswind_{i:04d}.vdb'
    vdb.write(str(filename),grids=[f,s])
    return filename.stat().st_size

amount=0
for i in range(1,int(sys.argv[-1])+1):
    amount+=pack(i)
    if i%20==0 or i==1: print('VDB',i,amount,time.monotonic()-start,flush=True)
print('bytes',amount,'estimated loop MB',amount*240/i/1e6)
