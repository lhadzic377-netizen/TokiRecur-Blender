from prop import *
import numpy as np

def modifier(ob,label):
    t=bpy.data.node_groups.new(label,'GeometryNodeTree')
    t.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    t.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    ob.modifiers.new(label,'NODES').node_group=t
    g=Graph(t)
    return g,g.node('NodeGroupInput').outputs[0]

def end(g,result):
    g.finish(g.node('NodeGroupOutput',{0:result}))

def attr(g,key,kind='FLOAT'):
    return g.node('GeometryNodeInputNamedAttribute',{'Name':key},data_type=kind).outputs['Attribute']

def geometry(name,parent,points,edges=(),**values):
    data=bpy.data.meshes.new(name)
    data.from_pydata(points,edges,[])
    for key,(kind,v) in values.items():
        data.attributes.new(key,kind,'POINT').data.foreach_set('vector' if kind=='FLOAT_VECTOR' else 'value',v)
    return put(bpy.data.objects.new(name,data),parent)

def current(g,geo):
    f=g.node('GeometryNodeInputSceneTime').outputs['Frame']
    frame=g.op('MODULO',g.op('SUBTRACT',f,1),N)
    delta=g.op('ABSOLUTE',g.op('SUBTRACT',frame,attr(g,'tick','INT')))
    return g.node('GeometryNodeDeleteGeometry',{0:geo,'Selection':g.op('GREATER_THAN',delta,.49)},domain='POINT').outputs[0]

def inst(g,pts,color,scale,rotation=None):
    shape=g.node('GeometryNodeMeshIcoSphere',{'Radius':1,'Subdivisions':1}).outputs[0]
    sphere=g.node('GeometryNodeSetMaterial',{'Geometry':shape,'Material':MAT[color]}).outputs[0]
    args={'Points':pts,'Instance':sphere,'Scale':scale}
    if rotation: args['Rotation']=rotation
    return g.node('GeometryNodeInstanceOnPoints',args).outputs[0]

def detail(core,cords):
    for k,ob in enumerate([core]+cords):
        g,geo=modifier(ob,'Loose flax' if k else 'Bark splinters')
        pts=g.node('GeometryNodeDistributePointsOnFaces',{'Mesh':geo,'Density':.14 if k else .042,'Seed':27+k}).outputs['Points']
        rand=g.node('FunctionNodeRandomValue',{'Min':.35,'Max':1.3},data_type='FLOAT').outputs[0]
        scale=g.vec(rand,(.078,.084,.98) if k else (.31,.32,4.5))
        euler=g.node('FunctionNodeRandomValue',{'Min':(-1.7,-1.7,0) if k else (-.23,-.23,0),'Max':(1.7,1.7,6) if k else (.23,.23,6)},data_type='FLOAT_VECTOR').outputs[0]
        rot=g.node('FunctionNodeEulerToRotation',{0:euler}).outputs[0]
        bits=inst(g,pts,'Oak' if k else 'Heartwood',scale,rot)
        join=g.node('GeometryNodeJoinGeometry',{0:geo})
        g.t.links.new(bits,join.inputs[0])
        end(g,join.outputs[0])

def particles(stage):
    d=np.load(ROOT/'ion.npz')
    sparks=geometry('E01    •    GPU cinders',stage,d['p'][:,:3].tolist(),tick=('INT',d['f']),radius=('FLOAT',d['p'][:,3].copy()),drift=('FLOAT_VECTOR',d['v'].ravel()))
    g,geo=modifier(sparks,'Ion cache   /   Radeon')
    v=attr(g,'drift','FLOAT_VECTOR')
    r=attr(g,'radius')
    speed=g.node('ShaderNodeVectorMath',{0:v},operation='LENGTH').outputs['Value']
    scale=g.node('ShaderNodeCombineXYZ',{0:r,1:r,2:g.mul(r,g.map(speed,0,165,1.4,9))}).outputs[0]
    rot=g.node('FunctionNodeAlignRotationToVector',{'Vector':v},axis='Z').outputs[0]
    end(g,inst(g,current(g,geo),'Ion',scale,rot))
    rng=random.Random(114)
    dust=geometry('E02    •    Floating ash',stage,[(rng.uniform(-580,580),rng.uniform(-270,400),rng.uniform(3,540)) for _ in range(560)])
    g,geo=modifier(dust,'Air currents')
    a=g.op('ADD',g.mul(g.node('GeometryNodeInputSceneTime').outputs['Frame'],2*pi/N),g.mul(g.node('GeometryNodeInputIndex').outputs[0],.742))
    delta=g.node('ShaderNodeCombineXYZ',{0:g.mul(g.op('COSINE',a),9),2:g.mul(g.op('SINE',a),22)}).outputs[0]
    pts=g.node('GeometryNodeSetPosition',{0:geo,'Offset':delta}).outputs[0]
    r=g.node('FunctionNodeRandomValue',{'Min':.052,'Max':.53},data_type='FLOAT').outputs[0]
    end(g,inst(g,pts,'Mote',r))

def lightning(stage):
    points,edges,radii,ids=[],[],[],[]
    def add(t,p,width,fade=1):
        idx=len(points)
        points.extend(p)
        ids.extend([t]*len(p))
        edges.extend((idx+i,idx+i+1) for i in range(len(p)-1))
        radii.extend(width*(1-fade*(j/(len(p)-1))**2.6) for j in range(len(p)))
    def bolt(t,a,b,w,seed,depth,fork=False):
        rng=random.Random(seed)
        p=[a,b]
        for level in range(depth):
            q=[a]
            for u,v in zip(p,p[1:]):
                length=(v-u).length
                amp=length*(.137 if level<4 else .235)
                m=(u+v)*.5
                osc=sin(2*pi*t*(level+1)*2/N+rng.random()*6)
                m+=V((rng.uniform(-.51,.51),rng.uniform(-.64,.64),rng.uniform(-1.18,1.18)+.46*osc))*amp
                q.extend([m,v])
            p=q
        add(t,p,w)
        if fork:
            for j in range(7):
                k=rng.randint(5,len(p)-8)
                start=p[k]
                length=rng.uniform(25,124)
                goal=start+V((length*(1 if b.x>a.x else -1),rng.uniform(-20,20),rng.uniform(-length,length)))
                branch=bolt(t,start,goal,w*rng.uniform(.18,.48),seed+800+j,5)
                if j%2:
                    bolt(t,branch[13],goal+V((8,12,35)),w*.14,seed+900+j,4)
        return p
    for t in range(N):
        anchors=[(-100,0,-12),(-73,0,-78),(-81,0,57),(98,0,16),(96,0,-22),(0,-23,19),(0,22,19)]
        ends=[at(p,t) for p in anchors]
        for s in (-1,1):
            # Overlapping discharges decay before the next path takes over.
            for i in range(10):
                age=(t-24*i-(9 if s==1 else -5))%N
                if age>=31: continue
                amp=sin(pi*age/31)**1.85*(.71+.29*cos(2*pi*age/6))
                if amp<.009: continue
                # Keep an arc on the same facet throughout a discharge.
                peak=[at(p,t-age+15) for p in anchors]
                source=ends[max(range(len(peak)),key=lambda j:s*peak[j].x-.26*peak[j].y)]
                finish=V((s*(412+36*sin(i*5.4+s)),70,139+194*(.5+.5*cos(i*3.8+s))))
                bolt(t,source,finish,.97*amp,1700+i*43+s*61,7,True)
        for i in range(5):
            age=(t+3*i)%12
            sector=((t+i*3)//12)%20
            seed=13051+sector*17+i
            rng=random.Random(seed)
            p=ends[(sector+i)%len(ends)]
            q=p+V((rng.uniform(-55,55),rng.uniform(-28,12),rng.uniform(-54,40)))
            bolt(t,p,q,.52*sin(pi*age/12),seed,5)
        if (t+8)%40<24:
            age=(t+8)%40
            a=(t+8)//40%6
            p=[at(axis(.05+j*.006+a*.048)+V((13*cos(j*.23+a),13*sin(j*.23+a),2*sin(4*j+t*14*pi/N))),t) for j in range(68)]
            add(t,p,.46*sin(pi*age/24),.9)
    for p in points:
        if p.z>451: p.z=451+32*(p.z-451)/(p.z-419)
        if abs(p.x)>405: p.x=(1 if p.x>0 else -1)*(405+68*(abs(p.x)-405)/(abs(p.x)-337))
    ob=geometry('E03    •    Stormfront',stage,points,edges,tick=('INT',ids),width=('FLOAT',radii))
    g,geo=modifier(ob,'Arc filaments   /   240 phases')
    path=g.node('GeometryNodeMeshToCurve',{'Mesh':current(g,geo)}).outputs[0]
    profile=g.node('GeometryNodeCurvePrimitiveCircle',{'Resolution':5,'Radius':1}).outputs[0]
    wire=g.node('GeometryNodeCurveToMesh',{'Curve':path,'Profile Curve':profile,'Scale':attr(g,'width')}).outputs[0]
    end(g,g.node('GeometryNodeSetMaterial',{'Geometry':wire,'Material':MAT['Flash']}).outputs[0])
    ob.visible_shadow=False
    print('Lightning cache',len(points),flush=True)
