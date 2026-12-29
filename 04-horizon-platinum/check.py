from staging import *
from scipy.spatial import ConvexHull
M=np.load(cache/'motion.npy')
V=np.load(cache/'views.npy')
L=np.load(cache/'lens.npy')
roles=json.loads((cache/'roles.json').read_text())
indices=list(range(1,11))+[11,14]
assert sorted(roles[i][0] for i in indices[:10])==[0,1,2,3,4,6,8,10,11,12]
radii=[];centres=[];vertices=[]
for i in indices:
    k=roles[i][0]
    file=(P.parents[1]/'Blackout/cache' if k<2 else home/'cache' if k<5 else P.parent/'cache' if k==7 else cache)/(assets[k]+'.npz')
    p=np.load(file)['v'][:,:3]
    h=p[ConvexHull(p).vertices]
    r=np.linalg.norm(h-[centers[k],0,0],axis=1).max()
    radii.append(max(r,12) if k==7 else r)
    centres.append((M[:,i]@[centers[k],0,0,1])[:,:3])
    vertices.append(h)
p=np.stack(centres,axis=1)
j,k=np.triu_indices(len(indices),1)
ab=p[:,j]-p[:,k]
d=np.diff(ab,axis=0)
s=np.clip(-np.sum(d*ab[:-1],axis=2)/np.maximum(np.sum(d*d,axis=2),1e-9),0,1)
gap=np.linalg.norm(ab[:-1]+s[:,:,None]*d,axis=2)-np.array(radii)[j]-np.array(radii)[k]
print('minimum air gap',gap.min())
assert gap.min()>0
for a in [2,3,4,5]:
    frames=np.arange(cuts[a]*fps,cuts[a+1]*fps)
    margins=[]
    for z,i in enumerate(indices):
        if a==3 and i!=10 or a!=4 and i>10:continue
        mat=V[frames]@M[frames,i]
        q=vertices[z]@mat[:,:3,:3].transpose(0,2,1)+mat[:,None,:3,3]
        xy=.5+q[:,:,:2]/q[:,:,2:]*L[frames,None,None]*[-1,16/9]
        margins.append(min(xy.min(),1-xy.max()))
    print(titles[a],np.round(margins,4))
    if a==3 or a==4:assert min(margins)>.0
