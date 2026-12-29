from wood import *
import shutil

d=TMP/'bake'
vol=TMP/'volumes'
dst=ROOT/'volumes'
take=np.load(d/'take.npz')
assert len(take['film'])==240
origin=take['origin']
dx=float(take['dx'])
sources=np.array([(x,y,z) for z in (.27,.81,1.46) for y in (-.35,.24) for x in (-.47,0,.47)])
weights=[]
for j in range(1,241):
    E=np.load(d/f'{j:04d}.npz')['e'][::5,::5,::5].astype('f')**2
    volume=np.moveaxis(np.indices(E.shape),0,-1)[...,::-1]*5
    xyz=(volume+.5)*dx-origin
    y=E>60
    delta=xyz[y,None,:]-sources[None]
    dist=np.exp(-np.sum(delta**2,axis=-1)/.128)
    weights.append(E[y]@(dist/np.maximum(1.e-6,dist.sum(1,keepdims=True))))
power=np.array(weights)
power=power/power.sum(1).mean()
print('Lighting range:',np.percentile(power.sum(1),[0,50,100]))
np.savez_compressed(ROOT/'maps/lighting.npz',power=power,lights=sources,sparks=take['sparks'].astype('f'))
files=sorted(vol.glob('crosswind_*.vdb'))
assert len(files)==240 and sum(x.stat().st_size for x in files)<10**9
assert shutil.disk_usage(ROOT).free>2_500_000_000
shutil.copytree(vol,dst)
