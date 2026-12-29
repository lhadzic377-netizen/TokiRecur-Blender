# Project typography in the local frame of its matching guard, retaining the curvature at letter edges.
import bmesh
from mathutils.bvhtree import BVHTree
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
for obj in list(model.all_objects):
    if obj.type!='FONT' or 'Cab guard' not in obj.parent.name:continue
    target=next(o for o in obj.parent.children if o.name.startswith('Fender crest'))
    if obj.data.body.startswith('LH'):
        target=next(o for o in obj.parent.children if o.name.startswith('Fastener seat'))
    tree=BVHTree.FromObject(target,dg)
    me=bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
    bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00008)
    for i in range(4):
        edges=[e for e in bm.edges if e.calc_length()>.034]
        if not edges:break
        bmesh.ops.subdivide_edges(bm,edges=edges,cuts=1,use_grid_fill=True)
    to_surface=target.matrix_world.inverted()@obj.matrix_world
    to_text=to_surface.inverted()
    missing=0
    for pt in bm.verts:
        start=to_surface@pt.co
        start.y=-1.4
        hit,normal,index,d=tree.ray_cast(start,V((0,1,0)),3.)
        if hit is not None:
            pt.co=to_text@(hit+front*(.003+pt.co.z))
        else:missing+=1
    print('Badge',obj.data.body,'missed vertices',missing)
    bm.normal_update();bm.to_mesh(me);bm.free()
    tmp=bpy.data.objects.new('Paint mask | '+obj.data.body,me)
    obj.users_collection[0].objects.link(tmp)
    tmp.parent=obj.parent;tmp.matrix_basis=obj.matrix_basis.copy()
    bpy.data.objects.remove(obj,do_unlink=True)
for o in pivots:
    if 'Outrigger boot' in o.name:o.location.z-=.002
select_joint(chest)
for sign in (-1,1):
    for n in range(5):
        x=1.059+.037*n
        box((sign*x,-1.097+.283*(x-1.117),6.431+.006*n),(.023,.081,.023),grey,.002,name='Work light screw')
    for x,z in [(.915,6.8),(1.076,6.856),(1.429,6.877)]:
        socket((sign*x,-1.171+(x-1.12)*.266,z),front,.019,grey)
    for k in range(3):
        hose([(sign*.921,.791,5.88),(sign*1.239,.789,5.351+k*.119),(sign*1.376,.393,5.661+k*.114),(sign*1.691,-.043,6.473)],.026,copper if k==1 else rubber,'Pressure feed')
    for a in [-1,1]:
        p=(sign*1.647,a*.331,7.556)
        rod(p,(sign*1.311,a*.343,7.351),.048,black,24)
select_joint(head)
for sign in (-1,1):
    x=sign*.241;z=8.034
    disc((x,-.829,z),.023,.012,deep,front,38,.002)
    lensface((x,-.837,z),.019,.009,glass)
    disc((x,-.849,z),.006,.004,core,front,32,.001)
    arch((x,-.841,z),front,.020,.002,small,80,8)
    box((sign*.224,-.822,8.084),(.117,.039,.017),iron,.004,(0,-sign*.211,0),'Optic lid')
    for n in range(3):
        socket((sign*(.133+.031*n),-.713,8.24+.017*n),front,.013,grey)
    for j in range(4):
        y=-.301+.113*j
        box((sign*.546,y,8.291),(.051,.073,.143),black,.011,(.37,0,0),'Raised gill')
select_joint(pelvis)
plate([(-.403,4.358),(.403,4.358),(.373,4.236),(-.373,4.236)],-.947,.114,black,.011,name='Serial plaque')
marking((0,-.956,4.309),'K 0 6   /   A 3   •   5 8 0 2',.065,stencil)
for s in [-1,1]:
    socket((s*.351,-.958,4.299),front,.018,nickel)
    def to(j):select_joint(next(o for o in pivots if o.name.startswith(('L' if s<0 else 'R')+'  /  '+j)))
    to('Swing arm')
    y=(.063+(-1.016 if s>0 else -.224))*.5
    box((s*1.123,y-.548,3.589),(.359,.05,.174),black,.011,(-.227,0,0),'Inspection plate')
    for i in range(2):
        marking((s*1.129,y-.586,3.644-.077*i),['LOAD   6.2 T','K06  /  M-28'][i],.04,stencil)
    to('Cab guard')
    for a in (-1,1):
        for k in range(4):
            x=2.344+a*.374
            socket((s*x,-.814+.174*(x-2.284),7.148-.08*k),front,.015,grey)
    to('Outrigger')
    x=s*1.422;y=-.638 if s>0 else .798
    for j in [-1,1]:
        for k in range(3):
            box((x+j*.327,y-1.369,.377+.051*k),(.29,.019,.026),black,.005,name='Tread rib')
    to('Elbow')
    w=V((s*(2.514 if s>0 else 2.654),-.681 if s>0 else -1.519,3.853 if s>0 else 4.124))
    el=V((s*2.417,.026 if s>0 else -.398,5.25 if s>0 else 5.146))
    q=up.rotation_difference((el-w).normalized())
    for j in range(9):
        box(w+q@V((-.151+j*.044,-.625,.553)),(.021,.012,.031),nickel if j%3 else orange,.001,q,'Inspection ticks')
    for j in range(3):
        box(w+q@V((s*.321,-.524,.703+.092*j)),(.058,.076,.043),amber if j==2 else black,.01,q,'Charge bars')
