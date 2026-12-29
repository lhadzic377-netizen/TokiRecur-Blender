from common import *
import bmesh, random
from mathutils import noise

MAT={}
def put(obj,parent=None):
    bpy.context.scene.collection.objects.link(obj)
    if parent: obj.parent=parent
    return obj

def empty(name,parent=None):
    ob=put(bpy.data.objects.new(name,None),parent)
    ob.empty_display_size=5 if parent else .1
    return ob

def mesh(name,verts,faces,materials,parent,ids=None,bevel=0,smooth=False):
    data=bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    for m in materials: data.materials.append(MAT[m])
    if ids: data.polygons.foreach_set('material_index',ids)
    bm=bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(data)
    bm.free()
    if smooth:
        data.shade_smooth()
        data.set_sharp_from_angle(angle=radians(48))
    ob=put(bpy.data.objects.new(name,data),parent)
    if bevel:
        mod=ob.modifiers.new('Light-catching bevel','BEVEL')
        mod.width=bevel
        mod.segments=3
        mod.limit_method='ANGLE'
        mod.angle_limit=radians(23)
        mod.harden_normals=True
        ob.modifiers.new('Panel normals','WEIGHTED_NORMAL')
    return ob

class Graph:
    def __init__(self,t):
        self.t=t
        t.nodes.clear()
    def node(self,typ,args=None,**kw):
        a=self.t.nodes.new(typ)
        for k,v in kw.items(): setattr(a,k,v)
        for k,v in (args or {}).items():
            if isinstance(v,bpy.types.NodeSocket): self.t.links.new(v,a.inputs[k])
            else: a.inputs[k].default_value=v
        return a
    def op(self,kind,x,y=0):
        return self.node('ShaderNodeMath',{0:x,1:y},operation=kind).outputs[0]
    def mul(self,x,y): return self.op('MULTIPLY',x,y)
    def vec(self,x,y,op='MULTIPLY'):
        return self.node('ShaderNodeVectorMath',{0:x,1:y},operation=op).outputs[0]
    def map(self,x,a,b,c,d):
        return self.node('ShaderNodeMapRange',{0:x,1:a,2:b,3:c,4:d},clamp=True).outputs[0]
    def noise(self,p,s,d=4):
        return self.node('ShaderNodeTexNoise',{'Vector':p,'Scale':s,'Detail':d,'Roughness':.61}).outputs[0]
    def ramp(self,x,stops):
        node=self.node('ShaderNodeValToRGB',{0:x})
        r=node.color_ramp
        for i,(t,c) in enumerate(stops):
            e=r.elements[i] if i<2 else r.elements.new(t)
            e.position=t
            e.color=(*c,1)
        r.interpolation='EASE'
        return node.outputs[0]
    def finish(self,out):
        depths={}
        def visit(n,d):
            if depths.get(n,-1)>=d: return
            depths[n]=d
            for i in n.inputs:
                for link in i.links: visit(link.from_node,d+1)
        visit(out,0)
        for depth in set(depths.values()):
            col=[n for n in depths if depths[n]==depth]
            for j,n in enumerate(col): n.location=(-290*depth,490*((len(col)-1)/2-j))

def material(name,swatch):
    m=MAT[name]=bpy.data.materials.new(name)
    m.diffuse_color=(*swatch,1)
    m.use_nodes=True
    g=Graph(m.node_tree)
    return g,g.node('ShaderNodeOutputMaterial')

def surface(g,out,bs,channel='Surface'):
    g.t.links.new(bs.outputs[0],out.inputs[channel])
    g.finish(out)

def materials():
    for name,color,strength in [
        ('Plasma',(.016,.39,1),11),('Ice',(.012,.34,1),9),
        ('Glyph',(.055,.57,1),4),('Flash',(.046,.218,1),24),
        ('Ion',(.17,.58,1),12),('Mote',(.24,.47,.81),.9)]:
        g,out=material(name,color)
        surface(g,out,g.node('ShaderNodeEmission',{0:(*color,1),1:strength}))
        MAT[name].cycles.emission_sampling='NONE'
    for name,tint,rough,metal in [
        ('Moon silver',(.56,.63,.78),.24,.89),('Honed',(.78,.85,.95),.15,.94),
        ('Indigo',(.095,.13,.42),.32,.76),('Gunmetal',(.084,.10,.19),.29,.84),
        ('Etch',(.011,.021,.051),.46,.65),('Pewter',(.37,.44,.59),.31,.88),
        ('Bronze',(.47,.23,.081),.32,.88),('Heartwood',(.23,.087,.033),.58,0),
        ('Root',(.125,.044,.013),.57,0),('Oak',(.32,.159,.069),.54,0),
        ('Flax',(.245,.129,.052),.72,0)]:
        g,out=material(name,tint)
        p=g.node('ShaderNodeTexCoord').outputs['Object']
        cloud=g.noise(p,.046,5)
        stretched=g.vec(p,(.075,1,1) if metal else (1,1,.083 if name!='Flax' else .55))
        grain=g.noise(stretched,2.9 if metal else 1.26,3)
        facets=g.noise(p,.63,3)
        val=g.op('ADD',g.mul(grain,.56),g.mul(cloud,.44))
        color=g.ramp(val,[(.34,tuple(x*(.55 if metal else .12) for x in tint)),(.67,tuple(x*(1.25 if metal else 1.72) for x in tint))])
        r=g.map(val,.32,.68,rough+.155,rough-.071)
        h=g.op('ADD',g.mul(facets,.18 if metal else .3),grain)
        normal=g.node('ShaderNodeBump',{'Height':h,'Strength':.23 if metal else .56,'Distance':.00022 if metal else .0015}).outputs[0]
        bs=g.node('ShaderNodeBsdfPrincipled',{'Base Color':color,'Metallic':metal,'Roughness':r,'Normal':normal})
        if name in ['Indigo','Moon silver','Pewter']:
            q=g.node('ShaderNodeTexNoise',{'Vector':p,'Scale':.13,'Detail':3}).outputs['Color']
            warp=g.vec(p,g.vec(q,(8,8,8)),'ADD')
            fiss=g.node('ShaderNodeTexVoronoi',{'Vector':warp,'Scale':.046},feature='DISTANCE_TO_EDGE').outputs[0]
            bs.inputs['Emission Color'].default_value=(.03,.37,1,1)
            g.t.links.new(g.mul(g.map(fiss,.0,.022,1,0),g.map(cloud,.49,.7,0,6)),bs.inputs['Emission Strength'])
        surface(g,out,bs)

def strokes(name,paths,radius,mat,parent,res=1):
    cu=bpy.data.curves.new(name,'CURVE')
    cu.dimensions='3D'
    cu.bevel_depth=radius
    cu.bevel_resolution=res
    cu.use_fill_caps=True
    cu.materials.append(MAT[mat])
    for path in paths:
        sp=cu.splines.new('POLY')
        sp.points.add(len(path)-1)
        for pt,v in zip(sp.points,path):
            pt.co=(*v[:3],1)
            if len(v)==4: pt.radius=v[3]
    return put(bpy.data.objects.new(name,cu),parent)

def solid(name,loops,bands,cap,parent,bevel=.32):
    n=len(loops[0])
    f=[tuple(range(n)),tuple(range((len(loops)-1)*n,len(loops)*n))]
    ids=[cap,cap]
    for j,band in enumerate(bands):
        for i in range(n):
            a,b=j*n+i,j*n+(i+1)%n
            f.append((a,b,b+n,a+n))
            ids.append(band if isinstance(band,str) else band[i])
    mat=list(dict.fromkeys(ids))
    return mesh(name,sum(loops,[]),f,mat,parent,[mat.index(k) for k in ids],bevel)

def blade(parent):
    # Corresponding cross sections keep the planes distinct through the crescent.
    prof=[(0,15.9,'Gunmetal'),(.28,14.6,'Moon silver'),(.52,11.8,'Pewter'),
          (.565,10.8,'Honed'),(.578,9.15,'Etch'),(.59,9.1,'Ice'),(.606,10.35,'Gunmetal'),
          (.635,10.5,'Honed'),(.85,7.7,'Gunmetal'),(.865,7.6,'Pewter'),(.88,6.8,'Honed'),
          (.959,2.17,'Honed'),(.975,1.62,'Ice'),(1,.31,'Honed')]
    def point(t,v):
        u=(v+1)*.5
        x0=-9-3*v*v
        x1=-101+24*v*v-4*v
        z0=1-17*v
        z1=-11-69*v-4*(1-v*v)
        return x0*(1-t)+x1*t, z0*(1-t)+z1*t+4.7*sin(pi*t)*v
    rings=[]
    for t,depth,_ in prof:
        ring=[]
        for side in [-1,1]:
            for j in (range(49) if side==-1 else range(48,-1,-1)):
                v=j/24-1
                x,z=point(t,v)
                ring.append((x,side*depth*(1-.23*abs(v)),z))
        rings.append(ring)
    solid('A01    •    Crescent',rings,[[mat]*48+['Honed']+[mat]*48+['Honed'] for _,_,mat in prof[1:]],'Honed',parent,.135)
    def face(t,v,s):
        x,z=point(t,v)
        return V((x,s*(10.5-(t-.635)*2.8/.215)*(1-.23*abs(v)),z))
    symbols=['1404 1425 1421','1072 7274 7410','3430 3402 3462','1234 3452 1230 5230','2024 2026 2063 6324 2466','1430 3054 1422 2254','3430 3204 3264','1054 5014','3034 1234 3254','1054 5014','3034 3200 3260']
    for s in [-1,1]:
        glyph=[]
        for j in range(13):
            v=(j-6)*.136
            for seg in symbols[j%len(symbols)].split():
                pts=[]
                for k in [0,2]:
                    a,b=int(seg[k]),int(seg[k+1])
                    pts.append(face(.74+(b-2.5)*.016,v+(a-3)*.012,s))
                glyph.append(pts)
        strokes('A02    •    Recessed script',glyph,.87,'Etch',parent)
        strokes('A03    •    Inlaid script',[[p+V((0,s*.64,0)) for p in path] for path in glyph],.39,'Glyph',parent)
        for t in [.653,.833]:
            strokes('A04    •    Filigree',[[face(t,j/32,s) for j in range(-31,32)]],.28,'Honed',parent)
        for q in [-1,1]:
            poly=[(-8,2),(-22,15),(-54,35 if q==1 else 43),(-60,19),(-60,7),(-42,2)]
            def panel(d,h):
                return [(-40+(x+40)*d,s*(h+.117*(x+40)-z*.078),q*(15+(z-15)*d)) for x,z in poly]
            solid('A05    •    Folded cheek',[panel(1,8.2),panel(1,13.7),panel(.90,15.1),panel(.28,16.2)],['Gunmetal','Honed',['Pewter','Moon silver','Pewter','Moon silver','Honed','Moon silver']],'Moon silver',parent)
    def section(x,y,z):
        return [(x,y*a,z*b) for a,b in [(-1,.58),(-.58,1),(.58,1),(1,.58),(1,-.58),(.58,-1),(-.58,-1),(-1,-.58)]]
    sections=[(-24,17,20),(-18,20,22),(14,20,22),(20,17,19),(25,17,19),(28,19.5,20),(83,29.8,32),(85,30.3,32.6),(87,31.7,34),(94,31.7,34),(100,26.6,28),(100,23,24.5),(98.8,21.8,23),(98.8,19,20),(99.8,17,18)]
    solid('B01    •    Octagonal bell',[section(*p) for p in sections],
          ['Honed','Gunmetal','Honed','Etch','Honed',['Honed','Pewter','Honed','Indigo']*2,'Etch','Ice','Gunmetal','Honed','Pewter','Etch','Indigo','Honed'],'Pewter',parent,.34)
    for j in range(4):
        r=Matrix.Rotation(pi*j/2,3,'X')
        def pos(x,z,d=0):
            y=(19.5+.187*(x-28)) if j%2==0 else (20+.217*(x-28))
            return r @ V((x,-y-d,z))
        for s in [-1,1]:
            outline=[(28,1.9),(35,9.7),(83,16.2),(83,3.0)]
            def side(shrink,h):
                return [pos(57+(x-57)*shrink,s*(7.5+(z-7.5)*shrink),h) for x,z in outline]
            solid('B02    •    Fluted inset',[side(1,-1),side(1,1),side(.922,2.05),side(.875,1.4)],['Gunmetal','Honed','Etch'],'Indigo',parent,.2)
            strokes('B03    •    Channel',[[pos(x,s*(.18*x-1.5),2.22) for x in (34,79)]],.43,'Ice',parent)
        strokes('B04    •    Central brace',[[pos(x,0,1) for x in [19,28,84]]],2.22,'Honed',parent,2)
        strokes('B05    •    Charge',[[pos(x,0,3.15) for x in [24,28,84]]],.56,'Plasma',parent)
    for scale,material,width in [(14,'Etch',1.13),(14,'Ice',.43),(10,'Honed',.56)]:
        pts=[(100.06,scale*cos(pi*i/4),scale*sin(pi*i/4)) for i in range(9)]
        strokes('B06    •    Seal',[pts],width,material,parent)
    for s in [-1,1]:
        for z in [-1,1]:
            points=[(-89,0,3),(-62,0,9),(-21,0,8),(23,0,6),(90,0,4)]
            loops=[]
            for x,_,w in points:
                height=8+(x+89)*.18 if x<-20 else 20.7+max(0,x-20)*.169
                loops.append([(x,s*(height+h),z*w*v) for h,v in [(-4,0),(-4,1),(0,1),(2,.74),(2,.16),(.8,0)]])
            solid('C01    •    Axial ridge',loops,['Honed']*4,'Honed',parent,.29)
        strokes('C02    •    Spine',[[(-88,s*9,0),(-62,s*14,0),(-21,s*21.9,0),(23,s*22.52,0),(88,s*33.6,0)]],.91,'Plasma',parent)

def path(keys,n):
    p=list(map(V,keys))
    p=[2*p[0]-p[1]]+p+[2*p[-1]-p[-2]]
    def at(x):
        i=min(int(x),len(p)-4)
        a,b,c,d=p[i:i+4]
        t=x-i
        return b+.5*t*(c-a+t*(2*a-5*b+4*c-d+t*(-a+3*b-3*c+d)))
    return [at((len(p)-3)*j/n) for j in range(n+1)]

def wood(name,p,radii,material,parent,seed,n=14):
    verts,faces=[],[]
    u=None
    for j,b in enumerate(p):
        tangent=(p[min(len(p)-1,j+1)]-p[max(0,j-1)]).normalized()
        if u is None: u=tangent.orthogonal().normalized()
        u=(u-u.dot(tangent)*tangent).normalized()
        v=tangent.cross(u)
        for i in range(n):
            a=i*2*pi/n
            d=u*cos(a)+v*sin(a)
            radius=radii[j]*(1+.091*sin(4*a+seed+j*.047)+.13*noise.noise(V((2*cos(a),seed+2*sin(a),j*.128))))
            verts.append(b+radius*d)
            if j:
                z=(j-1)*n+i
                w=(j-1)*n+(i+1)%n
                faces.append((z,w,w+n,z+n))
    faces.extend([tuple(range(n)),tuple(range(len(verts)-n,len(verts)))])
    return mesh(name,verts,faces,[material],parent,smooth=True)

def axis(t):
    return V((3.65*sin(6.7*t)-2.2*sin(t*11.5)+1.15*sin(17*t)-6*t*t,1.6*sin(8*t),-28-382*t))
def rad(t):
    return 8.45+.58*sin(t*12)+.42*sin(27*t)+4*max(0,1-8*t)**2+6.4*max(0,(t-.856)/.144)**1.72

def handle(parent):
    steps=[i/180 for i in range(181)]
    core=wood('D01    •    Heartwood',[axis(t) for t in steps],[rad(t)*.83 for t in steps],'Root',parent,14,24)
    rng=random.Random(33)
    grooves=[]
    for j in range(8):
        pts,rs=[],[]
        for t in steps:
            a=j*pi/4+3.5*t+.44*sin(11*t+j*.45)+.19*sin(26*t+j)
            vec=V((cos(a),sin(a),0))
            r=rad(t)
            pts.append(axis(t)+.67*r*vec+V((0,0,max(0,(t-.95)/.05)*sin(j*4)*1.83)))
            rs.append(r*(.388+.062*sin(t*14+j)))
        wood('D02    •    Twined stave',pts,rs,['Root','Heartwood','Root','Oak'][j%4],parent,j)
        for k in range(4):
            theta=rng.uniform(-.34,.34)
            grain=[]
            for idx,t in enumerate(steps):
                a=j*pi/4+3.5*t+.44*sin(11*t+j*.45)+.19*sin(26*t+j)+theta+.12*sin(t*24+k)
                grain.append(pts[idx]+rs[idx]*V((cos(a),sin(a),0)))
            grooves.append(grain)
    strokes('D03    •    Grain',grooves,.187,'Root',parent)
    roots=[]
    for side in (-1,1):
        for j in range(4):
            base=(j-1.5)*6
            pts=path([(base*.4,side*3,-89+j*7),(base*.6,side*8,-52),(base+3,side*13,-28),
                      (base+side*4,side*(24+1.5*sin(j*2)),-9),(base-5,side*25,10),
                      (base-7,side*16,23),(base-1,side*1,29+j*.9),
                      (base+6,-side*15,22),(base+8,-side*23,6),(base+5,-side*20,-16)],125)
            rr=[(3.2+.65*sin(j*5+i*.07))*(.25+.75*min(1,i/23,(125-i)/14)) for i in range(126)]
            roots.append(wood('D04    •    Crown',pts,rr,['Root','Oak','Heartwood','Root'][j],parent,j+30))
            for phi in [.5,2,4]:
                thread=[]
                for i,p in enumerate(pts):
                    a=phi+.105*i
                    thread.append(p+rr[i]*V((cos(a),side*sin(a),.33*cos(2*a))))
                strokes('D05    •    Rootlet',[thread],.47,'Heartwood',parent)
    for j in range(3):
        pts=path([(-11+j*7,-16,-25),(7-j*4,-28,-12+j*5),(17-j*4,-22,8+j*4),
                  (15-j*6,-6,28),(6-j*4,15,28),(-12,25,6+j*6),(-14,21,-13),(-7,11,-39)],100)
        wood('D06    •    Binding',pts,[1.91+.25*sin(i*.19) for i in range(101)],'Oak' if j==1 else 'Heartwood',parent,58+j)
    cords=[]
    for t0,turns in [(.11,6),(.158,2),(.774,3),(.813,7),(.865,2)]:
        p=[]
        for j in range(36*turns+1):
            a=2*pi*j/36
            t=t0+j/36*.0065
            p.append(axis(t)+(rad(t)*1.045+.56+.17*sin(a*3))*V((cos(a),sin(a),0)))
        cords.append(wood('D07    •    Lashing',p,[1.24]*len(p),'Flax',parent,turns,9))
        for offset in [0,pi]:
            strokes('D08    •    Twist',[[q+V((1.12*cos(k*pi/18)*cos(k*1.27+offset),1.12*sin(k*pi/18)*cos(k*1.27+offset),1.09*sin(k*1.27+offset))) for k,q in enumerate(p)]],.275,'Root',parent)
    for j in range(3):
        pts=[]
        for k in range(201):
            t=.156+.646*k/200
            a=14*t+j*.11+.3*sin(17*t)
            pts.append(axis(t)+(rad(t)+.29)*V((cos(a),sin(a),0)))
        strokes('D09    •    Creeper',[pts],.69,'Root' if j!=1 else 'Oak',parent)
    return core,cords
