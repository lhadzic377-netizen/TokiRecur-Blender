"""Blender compute: staggered face velocities and a transported fuel/heat/soot field."""
from pathlib import Path
import sys,json,time
import gpu
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wood import *

gpu.init()
start=time.monotonic()
arg=sys.argv[sys.argv.index('--')+1:]
fine=arg[0]=='bake'
factor=3 if fine else 1
side=(112*factor,64*factor,104*factor)
dx=3.584/side[0]
groups=tuple(k//8 for k in side)
domain=np.array([1.94,1.024,0.])
sub=5 if fine else 3
dt=1/(30*sub)
pre,over=42,21
outputs=int(arg[1]) if len(arg)>1 else 240
tmp=TMP/arg[0]
tmp.mkdir(exist_ok=True,parents=True)

def sources():
    data=np.zeros((*side[::-1],4),'f')
    for index,(log,mat) in enumerate(json.loads((ROOT/'maps/stack.json').read_text())):
        T=np.array(mat)
        length,r,seed,split=log
        surf=surface(log,101,64)
        pts=surf@T[:3,:3].T+T[:3,3]
        lo=np.maximum(0,((pts.min((0,1))+domain-.078)/dx).astype(int))
        hi=np.minimum(side,((pts.max((0,1))+domain+.078)/dx).astype(int))
        if (hi<=lo).any():continue
        slices=tuple(slice(a,b) for a,b in zip(lo[::-1],hi[::-1]))
        p=(np.moveaxis(np.indices(tuple(hi[::-1]-lo[::-1])),0,-1)[...,::-1]+lo+.5)*dx-domain
        local=(p-T[:3,3])@T[:3,:3]
        u=np.clip(local[...,2]/length+.5,0,1)
        cent=(shape(log,u,0)+shape(log,u,np.pi))*.5
        angle=np.arctan2(local[...,1]-cent[...,1],local[...,0]-cent[...,0])
        sample=shape(log,u,angle)
        delta=local-sample
        depth=np.maximum(np.cos(angle)*delta[...,0]+np.sin(angle)*delta[...,1],abs(local[...,2])-length/2)
        x,y,z=np.moveaxis(p,-1,0)
        rad=(x/.89)**2+(y/.78)**2
        heat=np.clip(1.4-rad,0,1)*np.clip(1.54-z*1.16,0,1)
        feed=heat*np.maximum(0,1-np.abs(depth-.018)/.044)*(.8+.2*np.sin(u*19+index))
        localmap=data[slices]
        localmap[...,0]=np.maximum(localmap[...,0],depth<-.003)
        localmap[...,1]=np.maximum(localmap[...,1],feed)
    data[...,1]*=1-data[...,0]
    x,y=np.meshgrid((np.arange(side[0])+.5)*dx-domain[0],(np.arange(side[1])+.5)*dx-domain[1])
    data[:factor*3,:,:,1]+=np.clip(1.1-(x/.80)**2-(y/.63)**2,0,1)*.6
    data[...,2]=np.exp(-((x-.18)**2+(y+.38)**2)/.11)
    return data

def texture(fmt='RGBA16F',data=None):
    values={} if data is None else {'data':gpu.types.Buffer('FLOAT',data.size,data.ravel())}
    t=gpu.types.GPUTexture(side,format=fmt,**values)
    if data is None:t.clear(format='FLOAT',value=(0.,)*(4 if fmt=='RGBA16F' else 1))
    t.filter_mode(True)
    return t

base=sources()
timber=texture(data=base)
print(gpu.platform.renderer_get(),side,'hot cells',int((base[...,1]>.1).sum()),flush=True)
common="""
const ivec3 dim=ivec3(%d,%d,%d);
const vec3 vox=1./vec3(dim);
const float ds=%f, stepT=%f;
const vec3 origin=vec3(1.94,1.024,0.);
const ivec3 X=ivec3(1,0,0),Y=ivec3(0,1,0),Z=ivec3(0,0,1);
#define ACC(s,p) texelFetch(s,clamp((p),ivec3(0),dim-1),0)
#define LIN(s,u) textureLod(s,clamp((u),vox*.5,1.-vox*.5),0.)
#define INIT ivec3 i=ivec3(gl_GlobalInvocationID.xyz);vec3 uv=(vec3(i)+.5)*vox;vec3 p=uv*vec3(dim)*ds-origin;
#define VEL(u) vec3(LIN(wind,(u)+.5*vox*vec3(X)).x,LIN(wind,(u)+.5*vox*vec3(Y)).y,LIN(wind,(u)+.5*vox*vec3(Z)).z)
"""%(*side,dx,dt)

def kernel(inputs,outputs,src,constants=()):
    info=gpu.types.GPUShaderCreateInfo()
    info.local_group_size(8,8,8)
    for k,name in enumerate(inputs):info.sampler(k,'FLOAT_3D',name)
    for k,(name,fmt) in enumerate(outputs):info.image(k,fmt,'FLOAT_3D',name,qualifiers={'WRITE'})
    for name in constants:info.push_constant('FLOAT',name)
    info.compute_source(common+src)
    shader=gpu.shader.create_from_info(info)
    def run(*values):
        shader.bind()
        for key,value in zip(inputs,values):shader.uniform_sampler(key,value)
        for (key,_),value in zip(outputs,values[len(inputs):]):shader.image(key,value)
        for key,value in zip(constants,values[len(inputs)+len(outputs):]):shader.uniform_float(key,float(value))
        gpu.compute.dispatch(shader,*groups)
    return run
vec='RGBA16F'
travel=kernel(['wind','matter'],[('flow',vec),('carry',vec)],"""
void main(){ INIT
  vec3 k=stepT*vox/ds;
  vec3 v=VEL(uv);
  vec3 back=uv-k*VEL(uv-.5*k*v);
  vec3 nv=LIN(wind,back).xyz;
  vec3 a=ACC(wind,i+X).xyz-ACC(wind,i-X).xyz;
  vec3 b=ACC(wind,i+Y).xyz-ACC(wind,i-Y).xyz;
  vec3 c=ACC(wind,i+Z).xyz-ACC(wind,i-Z).xyz;
  vec3 spin=vec3(b.z-c.y,c.x-a.z,a.y-b.x);
  imageStore(flow,i,vec4(nv,length(spin)));
  imageStore(carry,i,LIN(matter,back));
}""")
react=kernel(['wind','matter','flow','carry','logs'],[('accel',vec),('result',vec)],"""
float hash3(vec3 p){
  p=fract(p*vec3(.11369,.13787,.10919)); p+=dot(p,p.yxz+19.19);
  return fract((p.x+p.y)*p.z);
}
float cloud(vec3 p){
  vec3 h=floor(p),v=fract(p);v*=v*(3.-2.*v);float a[4];
  for(int j=0;j<4;j++){
    vec3 u=h+vec3(0,j&1,j>>1);
    a[j]=mix(hash3(u),hash3(u+vec3(X)),v.x);
  }
  return mix(mix(a[0],a[1],v.y),mix(a[2],a[3],v.y),v.z);
}
void main(){ INIT
  vec3 k=stepT*vox/ds;
  vec3 dir=k*VEL(uv-.5*k*VEL(uv));
  vec4 src=ACC(logs,i);
  if(src.x>.5){imageStore(accel,i,vec4(0));imageStore(result,i,vec4(0));return;}
  vec3 v=ACC(flow,i).xyz;
  vec4 f=ACC(carry,i)+.47*(ACC(matter,i)-LIN(carry,uv+dir));
  ivec3 low=ivec3(floor((uv-dir)/vox-.5));
  vec4 mn=vec4(32),mx=vec4(0);
  for(int j=0;j<8;j++){
    vec4 q=ACC(matter,low+ivec3(j&1,(j>>1)&1,j>>2));
    mn=min(mn,q);mx=max(mx,q);
  }
  f=clamp(f,mn,mx);
  if(src.y>0.){
    float flick=cloud(p*4.3+vec3(clock*1.5,-clock,clock*2.1))+.42*cloud(p*11.-clock*2.8);
    float supply=src.y*(.10+.9*smoothstep(.39,1.02,flick))*(1.+1.8*src.z*flare);
    f.x=min(1.32,f.x+stepT*16.*supply);
    f.y=max(f.y,.62*smoothstep(.01,.55,supply));
    v.z+=stepT*4.*supply;
  }
  float oxygen=1.-.89*smoothstep(.39,1.19,f.x);
  float burnt=f.x*(1.-exp(-stepT*6.6*oxygen*smoothstep(.075,.38,f.y)));
  f.x-=burnt;
  f.y=clamp(f.y+burnt*2.75*(1.-.61*f.y)-stepT*f.y*(1.+1.95*f.y*f.y*f.y+1.3*smoothstep(1.1,2.45,p.z)),0.,1.15);
  f.z=(f.z+burnt*2.2)*exp(-stepT*(3.9+oxygen*4.3));
  f.w=(f.w+burnt*.23*(.23+1.-oxygen))*exp(-stepT*.71);
  float cap=min(min(uv.x,1.-uv.x),min(uv.y,1.-uv.y));
  f*=smoothstep(0.,.045,cap)*(1.-smoothstep(.93,1.,uv.z));
  vec3 aa=ACC(flow,i+X).xyz-ACC(flow,i-X).xyz;
  vec3 bb=ACC(flow,i+Y).xyz-ACC(flow,i-Y).xyz;
  vec3 cc=ACC(flow,i+Z).xyz-ACC(flow,i-Z).xyz;
  vec3 rot=.5*vec3(bb.z-cc.y,cc.x-aa.z,aa.y-bb.x);
  vec3 g=vec3(ACC(flow,i+X).w-ACC(flow,i-X).w,ACC(flow,i+Y).w-ACC(flow,i-Y).w,ACC(flow,i+Z).w-ACC(flow,i-Z).w);
  vec3 lift=vec3(0.,0.,14.8*f.y-.11*v.z*abs(v.z));
  vec3 target=vec3(-.27-1.51*gust,.11*sin(clock*1.57),0.);
  lift.xy+=(target.xy-v.xy)*(.7+1.86*gust)*smoothstep(.22,1.36,p.z);
  if(f.y>.04){
    vec3 j=p*6.8+vec3(.71*clock,0,-6.6*clock);
    vec3 jitter=vec3(cloud(j),cloud(j+5.5),cloud(j+13.5))-.5;
    lift+=f.y*(27.*jitter+12.*cross(g/(.001+length(g)),rot));
  }
  v+=lift*stepT;
  v=mix(target*vec3(1,1,0),v,smoothstep(0.,.045,cap));
  if(ACC(logs,i-X).x>.5)v.x=0.;
  if(ACC(logs,i-Y).x>.5)v.y=0.;
  if(i.z==0||ACC(logs,i-Z).x>.5)v.z=0.;
  imageStore(accel,i,vec4(v,0.));imageStore(result,i,f);
}""",['clock','gust','flare'])
div=kernel(['accel'],[('rhs','R32F')],"""
void main(){ INIT
  vec3 a=ACC(accel,i).xyz;
  float d=ACC(accel,i+X).x-a.x+ACC(accel,i+Y).y-a.y+ACC(accel,i+Z).z-a.z;
  imageStore(rhs,i,vec4(d));
}""")
pressure=kernel(['oldp','rhs','logs'],[('newp','R32F')],"""
void main(){ INIT
  float t=0.;
  if(i.x>0&&i.y>0&&all(lessThan(i,dim-1))&&ACC(logs,i).x<.5){
    float c=ACC(oldp,i).x;
    t=ACC(oldp,i+X).x+ACC(oldp,i-X).x+ACC(oldp,i+Y).x+ACC(oldp,i-Y).x+ACC(oldp,i+Z).x+ACC(oldp,i-Z).x;
    if(p.z<1.53){
      for(int j=0;j<3;j++){
        ivec3 a=i,b=i;a[j]--;b[j]++;
        if(ACC(logs,a).x>.5)t+=c;
        if(ACC(logs,b).x>.5)t+=c;
      }
    }
    t=mix(c,(t-ACC(rhs,i).x)/6.,.86);
  }
  imageStore(newp,i,vec4(t));
}""")
apply=kernel(['accel','press','logs'],[('outv',vec)],"""
void main(){ INIT
  float c=ACC(press,i).x;
  vec3 v=ACC(accel,i).xyz+vec3(ACC(press,i-X).x,ACC(press,i-Y).x,ACC(press,i-Z).x)-c;
  if(ACC(logs,i).x>.5)v=vec3(0.);
  if(ACC(logs,i-X).x>.5)v.x=0.;
  if(ACC(logs,i-Y).x>.5)v.y=0.;
  if(i.z==0||ACC(logs,i-Z).x>.5)v.z=0.;
  if(i.z>=dim.z-2)v.z=max(0.,v.z);
  imageStore(outv,i,vec4(v*min(1.,7./(.0001+length(v))),0.));
}""")
exposure=kernel(['wind','matter'],[('field',vec)],"""
void main(){ INIT
  vec3 v=VEL(uv)*vox/ds;
  vec4 value=vec4(0);
  for(int j=-2;j<=2;j++){
    vec4 a=LIN(matter,uv+v*float(j)*.0027);
    float t=smoothstep(.41,.94,a.y);
    float sheet=exp(-pow(abs(a.x-.153)*5.,1.5));
    float energy=pow(a.z,1.28)*t*t*(.21+3.47*sheet)*(1.-smoothstep(1.52,2.89,p.z+.25*(.8-t)));
    value+=vec4(energy,energy*t,a.w,a.y)*.2;
  }
  imageStore(field,i,value);
}""")
flow,transport,wind,matter,tmpv,field=[texture() for _ in range(6)]
p0,p1,rhs=[texture('R32F') for _ in range(3)]
def read(texture):
    return np.array(memoryview(texture.read()))

seed=np.random.default_rng(155)
spots=np.argwhere((base[...,0]==0)&(base[...,1]>.45))
births=np.r_[seed.uniform(0,240,770),seed.normal(110,6.6,490),seed.normal(121,9,145)]%240
ids=np.arange(len(births))
loc=(spots[seed.integers(0,len(spots),len(ids))][:,::-1]+.5)*dx-domain
loc[births>0,2]+=.024
life=np.clip(seed.gamma(3.4,8.3,len(ids)),7,55)
size=seed.uniform(.0006,.0026,len(ids))
vel=seed.normal(0,.55,(len(ids),3))
vel[:,2]=seed.uniform(.6,3.6,len(ids))
vel[:,0]-=.33
history=[]
def trace(frame):
    active=np.where((births<=frame)&(births+life>frame))[0]
    if len(active)==0:return
    veldata=read(wind)
    for j in range(3):
        ijk=np.clip(((loc[active]+domain)/dx).astype(int),0,np.array(side)-1)
        gust=veldata[tuple(ijk[:,::-1].T)][:,:3]
        drift=seed.normal(0,.61,(len(active),3))
        gust+=drift
        gust[:,2]=np.maximum(.31,gust[:,2]-.24)
        vel[active]+=(gust-vel[active])*.11
        loc[active]+=vel[active]/90
    a=(frame-births[active])/life[active]
    f=np.full(len(a),frame%240)
    history.append(np.column_stack((f,loc[active],vel[active],size[active],a)))

def gust(k):
    return np.exp(-((k-115)/19)**2)

head={}
lights=[]
film=[]
def collect(k,v):
    heat=v[...,0]
    assert np.isfinite(v).all()
    if k<0:
        head[k]=v.astype('f2')
        return
    if k>=240-over:
        b=.5-.5*np.cos((k-240+over+1)*np.pi/(over+1))
        v*=1-b
        v+=head.pop(k-240).astype('f')*b
    pix=np.cumprod(1.-base[...,0],axis=1)
    film.append(np.stack([(pix*v[...,j]).sum(1)*dx for j in [0,1,2]],-1)[::-1])
    xs,ys,zs=[(np.arange(n)+.5)*dx-d for n,d in zip(side,domain)]
    lights.append([heat.sum()*dx**3,((heat.sum((0,1))*xs).sum()/max(.001,heat.sum()))])
    if fine:
        # A perceptual encoding retains dim, thin flame filaments and keeps the cache compact.
        e=np.clip(np.sqrt(heat)*175,0,255).astype('u1')
        sm=np.clip(v[::3,::3,::3,2]*750,0,255).astype('u1')
        np.savez(tmp/f'{k+1:04d}.npz',e=e,sm=sm)
for k in range(-pre,outputs+(56 if outputs==240 else 0)):
    for j in range(sub):
        q=(k+j/sub)%240
        travel(wind,matter,flow,transport)
        react(wind,matter,flow,transport,timber,tmpv,field,q/30 if k>=0 else (k+j/sub)/30,gust(q),np.exp(-((q-103)/9)**2))
        matter,field=field,matter
        div(tmpv,rhs)
        for it in range(12 if fine else 9):
            pressure(p0,rhs,timber,p1)
            pressure(p1,rhs,timber,p0)
        apply(tmpv,p0,timber,wind)
    if k>=0:trace(k)
    if -over<=k<outputs:
        exposure(wind,matter,field)
        collect(k,read(field))
    if k%30==0 and k>=0:
        print('phase',k,'seconds',round(time.monotonic()-start,2),'power, centroid',lights[-1],flush=True)
np.savez(tmp/'take.npz',film=np.array(film),lights=np.array(lights),sparks=np.concatenate(history),dx=dx,origin=domain)
print('finished',time.monotonic()-start,flush=True)
