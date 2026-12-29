from pathlib import Path
import bpy,json,numpy as np
from mathutils import Matrix
P=Path(__file__).parent
cache=P/'cache'
S=bpy.context.scene
assert not bpy.data.is_dirty and bpy.data.filepath==str(P.parent/'Skyline.blend')
assert S.name=='SKYLINE | Aerial stage' and not (P/'Arena.blend').exists()
bpy.ops.wm.save_as_mainfile(filepath=str(P/'Arena.blend'),compress=True)
S.name='ARENA | 25 aircraft'
bpy.data.scenes.remove(bpy.data.scenes['SKYLINE | Final cut'])
guide=next(c for c in S.collection.children if c.name.startswith('21   /'))
bpy.data.batch_remove(list(guide.objects))
guide.name='21   /   Show smoke'
S.timeline_markers.clear()
cuts=[]
for row in (cache/'acts.txt').read_text().splitlines():
    n,title=row.split(' ',1);cuts.append(int(n)-1);S.timeline_markers.new(title,frame=int(n))
planes=np.load(cache/'planes.npy')
N=len(planes);cuts.append(N)
S.render.fps=48;S.frame_start=1;S.frame_end=N
S.render.filepath='//cache/stage_'
def animate(o,values,start=0):
    o.animation_data_clear()
    o.rotation_mode='QUATERNION'
    old=None
    for n,m in enumerate(values,start+1):
        a=Matrix(m)
        q=a.to_quaternion()
        if old:q.make_compatible(old)
        old=q.copy()
        o.location=a.translation;o.rotation_quaternion=q
        for k in ['location','rotation_quaternion']:o.keyframe_insert(data_path=k,frame=n)
def gate(o,lo,hi):
    for n,hide in [(1,True),(lo+1,False),(hi+1,True)]:
        o.hide_render=hide;o.hide_viewport=hide
        for k in ['hide_viewport','hide_render']:o.keyframe_insert(data_path=k,frame=n)
names=['F-35','Su-57','J20 | path','Typhoon | path','Rafale | path']
fleet=bpy.data.collections.new('22   /   Guest flights')
S.collection.children.link(fleet)
lo,hi=cuts[9],cuts[13]
for i,key in enumerate(names):
    root=S.objects[key];root['seat']=i
    animate(root,planes[:,i])
    copies=bpy.data.collections.new('Linked • '+key)
    for child in list(root.children):
        duplicate=child.copy();duplicate.parent=None;copies.objects.link(duplicate)
    for row in range(1,5):
        j=row*5+i
        inst=bpy.data.objects.new(f'Flight {row+1} | {key}',None)
        fleet.objects.link(inst);inst.instance_type='COLLECTION';inst.instance_collection=copies
        inst['seat']=j
        inst.empty_display_size=1.
        animate(inst,planes[lo:hi,j],lo);gate(inst,lo,hi)
cam=S.camera
animate(cam,np.linalg.inv(np.load(cache/'views.npy')))
cam.data.animation_data_clear()
for n,f in enumerate(np.load(cache/'lens.npy'),1):
    cam.data.lens=float(36*f)
    cam.data.keyframe_insert(data_path='lens',frame=n)
holds=json.loads((cache/'holds.json').read_text())
paths=np.load(cache/'trails.npz')
for k in paths.files:
    a,i,j=map(int,k.split('_'));p=paths[k]
    t1,t2=p[[0,-1],0]*48
    c=bpy.data.curves.new('Trail '+k,'CURVE')
    c.dimensions='3D';c.bevel_depth=8.32 if a==14 else 2.21 if a==4 else .899
    c.bevel_resolution=1;c.bevel_factor_mapping_start='SEGMENTS';c.bevel_factor_mapping_end='SEGMENTS'
    sp=c.splines.new('POLY');sp.points.add(len(p)-1)
    sp.points.foreach_set('co',np.c_[p[:,1:],np.ones(len(p))].astype('f').ravel())
    color='Saffron' if (a in (7,12) and i==0) else 'Ice' if a in (2,4,6,7,12) and i%5 in (3,4) else 'Cloud white'
    c.materials.append(bpy.data.materials[color])
    o=bpy.data.objects.new(f'{a+1:02d} / {i+1:02d} / plume {j+1}',c)
    guide.objects.link(o)
    gate(o,cuts[a],cuts[a+1])
    for n in range(cuts[a],cuts[a+1]):
        c.bevel_factor_start=float(np.clip((n-holds[a]*48-t1)/(t2-t1),0,1))
        c.bevel_factor_end=float(np.clip((n-t1)/(t2-t1),0,1))
        for k in ['bevel_factor_start','bevel_factor_end']:c.keyframe_insert(data_path=k,frame=n+1)
S.frame_set(101*48+1)
S['Finish']='48 fps performance. Smoke volume and final lighting rendered by Arena/render.py; Blender includes the 3D flight paths and moving smoke guides.'
print('Animated',len(fleet.objects)+5,'planes,',len(guide.objects),'trails',S.frame_end,'frames',len(S.timeline_markers),'acts')
bpy.ops.wm.save_as_mainfile(filepath=str(P/'Arena.blend'),compress=True)
