import bpy, numpy as np
from pathlib import Path
P=Path(__file__).parent
for c in bpy.context.scene.collection.children:
    root=next(o for o in c.objects if o.type=='EMPTY')
    name=c.name.split('|')[-1].strip()
    vertices=[];faces=[];start=0
    dg=bpy.context.evaluated_depsgraph_get()
    for o in c.objects:
        if o==root:continue
        e=o.evaluated_get(dg)
        me=e.to_mesh()
        if not me or not me.polygons:continue
        def array(a,key,k,dtype='f'):
            tmp=np.empty(k*len(a),dtype=dtype)
            a.foreach_get(key,tmp)
            return tmp.reshape(-1,k)
        v=array(me.vertices,'co',3)
        A=np.array(root.matrix_world.inverted()@e.matrix_world)
        v=v@A[:3,:3].T+A[:3,3]
        n=array(me.vertices,'normal',3)@np.linalg.inv(A[:3,:3])
        n/=np.maximum(1e-8,np.linalg.norm(n,axis=1,keepdims=True))
        index=array(me.loop_triangles,'vertices',3,'i')
        ids=array(me.loop_triangles,'material_index',1,'i').ravel()
        for j,mat in enumerate(me.materials):
            f=index[ids==j]
            if not len(f):continue
            points,local=np.unique(f.ravel(),return_inverse=True)
            shader=mat.node_tree.nodes['Principled BSDF']
            r=shader.inputs['Roughness'].default_value
            metal=shader.inputs['Metallic'].default_value
            code=8 if r<.15 else 18
            par=(*mat.diffuse_color[:3],code,metal,r)
            vertices.append(np.column_stack([v[points],n[points],np.zeros((len(points),2)),np.broadcast_to(par,(len(points),6))]).astype('f'))
            faces.append(local.reshape(-1,3)+start);start+=len(points)
        e.to_mesh_clear()
    V=np.concatenate(vertices);I=np.concatenate(faces).astype('i')
    np.savez(P/'cache'/(name+'.npz'),v=V,i=I)
    print(name,'vertices',len(V),'triangles',len(I),'bounds',V[:,:3].min(0),V[:,:3].max(0))
