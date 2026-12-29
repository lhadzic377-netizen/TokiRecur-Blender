import bpy, json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wood import *
from mathutils import Vector, Matrix

assert bpy.app.background and not bpy.data.filepath
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
bpy.ops.rigidbody.world_add()
world=sc.rigidbody_world
world.point_cache.frame_end=360
world.substeps_per_frame=14
world.solver_iterations=35
bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,-.101),scale=(16,16,.2))
bpy.ops.rigidbody.object_add(type='PASSIVE')
bpy.context.object.rigid_body.friction=1
bpy.ops.object.select_all(action='DESELECT')
rng=np.random.default_rng(3409)
items=[]

def timber(base,end,r,split=True,fixed=False):
    a,b=map(Vector,(base,end))
    log=[(a-b).length,r,int(rng.integers(1,1<<29)),split]
    n,m=15,15
    v=surface(log,n,m).reshape(-1,3)
    me=bpy.data.meshes.new('wood')
    me.from_pydata(v.tolist(),[],sides(n,m).tolist()+[list(range(m))[::-1],list(range((n-1)*m,n*m))])
    ob=bpy.data.objects.new(f'log{len(items)}',me)
    sc.collection.objects.link(ob)
    ob.matrix_world=Matrix.Translation((a+b)*.5)@(b-a).to_track_quat('Z','Y').to_matrix().to_4x4()@Matrix.Rotation(rng.uniform(0,TAU),4,'Z')
    bpy.context.view_layer.objects.active=ob
    bpy.ops.rigidbody.object_add(type='PASSIVE' if fixed else 'ACTIVE')
    rb=ob.rigid_body
    rb.collision_shape='CONVEX_HULL'
    rb.use_margin=True
    rb.collision_margin=.0007
    rb.mass=np.pi*r*r*log[0]*380
    rb.friction=1
    rb.angular_damping=.83
    rb.linear_damping=.72
    rb.restitution=0
    items.append((log,ob))

for k,x in enumerate((-.51,-.16,.19,.48)):
    timber((x,-.54+.07*k,.105),(x+.06,.52,.10),.105,k!=2,True)
for i in range(5):
    angle=.22+i*1.49
    axis=Vector((np.cos(angle),np.sin(angle),0))
    offset=Vector((-axis.y,axis.x,0))
    for j in (-1,1):
        c=Vector((.02,-.02,.346+i*.215))+j*(.298-.033*i)*offset
        timber(c-axis*(.68-.05*i),c+axis*(.66-.075*i)+Vector((0,0,rng.uniform(-.04,.04))),rng.uniform(.084,.105),i!=2)
for sign in [-1,1]:
    timber((sign*.93,-.38,.04),(sign*.06,-.26,.93+.07*sign),.078,True,True)
    timber((sign*.91,.21,.05),(-sign*.18,.09+sign*.09,1.17),.080,False,True)
    timber((sign*.32,-.74,.035),(-sign*.13,-.5+sign*.075,.69+sign*.11),.062,True,True)
    timber((sign*.97,-.56,.085),(sign*.45,-.57,.27),.05,False)
    timber((sign*1.26,.31,.13),(sign*.8,.31,.32),.071,True)
    timber((sign*.27,.72,.14),(sign*.02,.44,1.41),.072,True)
timber((.56,-.38,1.65),(-.61,.09,1.87),.067,True)
timber((-.36,-.18,2.15),(.48,.24,2.02),.087,True)
timber((.62,-.69,.03),(.91,-.39,.66),.033,False,True)
timber((-.73,-.68,.23),(-.02,-.72,.52),.03,False)
for f in range(1,321):
    sc.frame_set(f)
    if f in (284,320):
        dg=bpy.context.evaluated_depsgraph_get()
        mats=np.array([np.array(o.evaluated_get(dg).matrix_world) for spec,o in items])
        if f==284: prev=mats
print('settling: largest remaining translation',np.linalg.norm(mats[:,:3,3]-prev[:,:3,3],axis=1).max())
pile=[]
for (log,ob),T in zip(items,mats):
    w=surface(log,32,30)@T[:3,:3].T+T[:3,3]
    print(len(pile),np.round(T[:3,3],2),np.round(w[:,:,2].max(),3))
    if np.linalg.norm(T[:2,3])<1.54 and w[:,:,2].min()>-.065: pile.append([log,T.tolist()])
assert len(pile)>19
(ROOT/'maps').mkdir(exist_ok=True)
(ROOT/'preview').mkdir(exist_ok=True)
(ROOT/'maps'/'stack.json').write_text(json.dumps(pile))
