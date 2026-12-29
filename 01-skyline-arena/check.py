from flight import *
from scipy.ndimage import map_coordinates
from scipy.spatial import ConvexHull
hulls=[];radius=[]
for i,name in enumerate(names):
    cloud=np.load((home.parent/'Blackout/cache' if i<2 else home/'cache')/(name+'.npz'))['v'][:,:3]
    h=cloud[ConvexHull(cloud).vertices]
    radius.append(np.max(np.linalg.norm(h-[mid[i],0,0],axis=1)))
    hulls.append(h)
H=np.load(home.parent/'Blackout/Full3D/cache/Relief.npz')['height']
world=np.load(cache/'planes.npy');views=np.load(cache/'views.npy');lens=np.load(cache/'lens.npy')
assert np.isfinite(world).all() and np.isfinite(views).all()
stats={}
for a,(lo,hi) in enumerate(zip(F,F[1:])):
    I=np.arange(lo,hi);N=size(a)
    types=np.arange(N)%5
    times=np.arange(lo,hi,.5)/fps
    m=np.stack([matrices(a,times,i) for i in range(N)],axis=1)
    assert np.allclose(m[::2],world[I,:N])
    centers=m[:,:,:3,3]+m[:,:,:3,0]*mid[types][None,:,None]
    r=np.array(radius)[types]
    if N==25:assert np.array_equal(np.bincount(types),np.full(5,5))
    j,k=np.triu_indices(N,1)
    v=centers[:,j]-centers[:,k]
    step=np.diff(v,axis=0)
    u=v[:-1]
    f=np.clip(-(step*u).sum(axis=2)/np.maximum((step*step).sum(axis=2),1.e-14),0,1)
    nearest=(np.linalg.norm(u+f[:,:,None]*step,axis=2)-r[j]-r[k]).min()
    height=map_coordinates(H,[(14000-centers[:,:,2])/48000*2048,(centers[:,:,0]+24000)/48000*2048],order=1)
    ground=(centers[:,:,1]-1000*height-r).min()
    turn=np.degrees(np.arccos(np.clip(((m[1:,:,:3,:3]*m[:-1,:,:3,:3]).sum((2,3))-1)/2,-1,1)))
    minedge=1
    for i in range(N):
        A=views[I]@world[I,i]
        label=types[i]
        if a==14:
            live=np.zeros(len(I),bool)
            for l,h in strokes[i]:live|=(I/fps>=l)&(I/fps<=h)
        else:live=np.full(len(I),True)
        B=A[live]
        h=hulls[label]
        q=h@B[:,:3,:3].transpose(0,2,1)+B[:,None,:3,3]
        assert q[:,:,2].max()<0
        xy=.5+q[:,:,:2]/q[:,:,2:]*lens[I[live],None,None]*[-1,aspect]
        minedge=min(minedge,xy.min(),1-xy.max())
    slip=0.
    if a!=14:
        vv=unit(centers[2:]-centers[:-2])
        slip=np.degrees(np.arccos(np.clip((-m[1:-1,:,:3,0]*vv).sum(axis=-1),-1,1))).max()
    stats[titles[a]]=[round(float(x),5) for x in (nearest,ground,minedge,turn.max(),slip)]
    print(titles[a],stats[titles[a]],flush=True)
for t in [14.15,19.75,43.46,112.16]:
    a=world[round(t*fps),:size(scene(t*fps)),1,2]
    print('vertical axes',t,np.min(a),np.max(a))
    assert np.all(a<-.95) if t<15 or 43<t<44 else np.all(a>.96)
assert all(near>0 and g>0 and e>0 and slip<.12 for near,g,e,ang,slip in stats.values())
(cache/'validation.json').write_text(json.dumps(stats,indent=2))
