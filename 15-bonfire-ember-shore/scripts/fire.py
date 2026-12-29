"""Fire solver on the GPU: burning fuel, buoyancy, swirl, cooling and glowing soot, plus sparks in the same air.

blender.sh --python fire.py -- test  : low detail, writes a quick preview movie only
blender.sh --python fire.py -- full  : full detail, writes the looping volume cache

Metres and seconds. The grid covers x, y in [-W/2, W/2] and z from the ground up.
"""
import json
import sys
import time
from pathlib import Path

import gpu
import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'scripts'))
from logshape import centre, radius  # noqa: E402

MODE = sys.argv[sys.argv.index('--') + 1]
FULL = MODE == 'full'
CACHE = Path('/tmp/bonfire')
FPS, LOOP, WARM, BLEND, TAIL = 30, 240, 75, 18, 84
W, HGT = 2.88, 4.32
NX = 256 if FULL else 128
DX = W / NX
N = (NX, NX, int(round(HGT / DX / 8)) * 8)
GROUPS = tuple(n // 8 for n in N)
SUB = 5 if FULL else 3
SWEEPS = 130 if FULL else 110
DT = 1 / FPS / SUB
gpu.init()
rng = np.random.default_rng(90210)


# ---------------------------------------------------------------- wood as obstacle and fuel
def voxelise():
    solid, fuel = np.zeros(N[::-1], np.float32), np.zeros(N[::-1], np.float32)
    ax = [(np.arange(n) + .5) * DX - o for n, o in zip(N, (W / 2, W / 2, 0))]
    for s in json.load(open(root / 'maps' / 'pile.json')):
        m = np.array(s['matrix'])
        u = np.linspace(0, 1, 90)
        c = centre(s, u) @ m[:3, :3].T + m[:3, 3]
        r = np.array([radius(s, np.full(16, x), np.arange(16) * np.pi / 8).mean() for x in u])
        pad = r.max() + 5 * DX
        lo = [int(np.clip(np.searchsorted(ax[k], c[:, k].min() - pad), 0, N[k])) for k in range(3)]
        hi = [int(np.clip(np.searchsorted(ax[k], c[:, k].max() + pad), 0, N[k])) for k in range(3)]
        if any(a >= b for a, b in zip(lo, hi)):
            continue
        Z, Y, X = np.meshgrid(*[ax[k][lo[k]:hi[k]] for k in (2, 1, 0)], indexing='ij')
        d = np.full(X.shape, 9., np.float32)
        for p, q in zip(c, r):
            d = np.minimum(d, np.sqrt((X - p[0]) ** 2 + (Y - p[1]) ** 2 + (Z - p[2]) ** 2) - q)
        sl = np.s_[lo[2]:hi[2], lo[1]:hi[1], lo[0]:hi[0]]
        solid[sl] = np.maximum(solid[sl], d < 0)
        # Wood gives off gas where the heart of the fire has heated it.
        rad = np.hypot(X, Y)
        hot = np.clip(1.15 - (rad / .66) ** 2.4, 0, 1) * np.clip(1.3 - Z / .95, .10, 1)
        fuel[sl] = np.maximum(fuel[sl], np.where((d >= 0) & (d < 2.4 * max(DX, .012)), hot, 0))
    return solid, fuel * (solid == 0)


solid, fuel = voxelise()
print('grid', N, 'cell mm', round(DX * 1000, 1), 'solid cells', int(solid.sum()), 'fuel cells', int((fuel > .05).sum()), flush=True)
lit = np.argwhere(fuel > .45)
pack = np.zeros((*N[::-1], 4), np.float32)
near = solid.copy()
pack[..., 2] = 1
for step in range(6):       # 0 against wood, 1 a few cells away: swirl is only boosted in open air
    grown = near.copy()
    for a in range(3):
        grown = np.maximum(grown, np.maximum(np.roll(near, 1, a), np.roll(near, -1, a)))
    pack[..., 2][(grown > 0) & (near == 0)] = max(0, (step - 1) / 5)
    near = grown
pack[..., 2][solid > 0] = 0
pack[..., 0], pack[..., 1] = solid, fuel


def tex3(fmt, data=None):
    kw = {} if data is None else {'data': gpu.types.Buffer('FLOAT', data.size, data.ravel())}
    if data is None:
        t = gpu.types.GPUTexture(N, format=fmt)
        t.clear(format='FLOAT', value=(0.,) * (4 if fmt.startswith('RGBA') else 1))
    else:
        t = gpu.types.GPUTexture(N, format=fmt, **kw)
    t.filter_mode(True)
    t.extend_mode('EXTEND')
    return t


wood = tex3('RGBA16F', pack)
del pack

HEAD = """
#define ID ivec3 q=ivec3(gl_GlobalInvocationID); ivec3 M=ivec3(size); if(any(greaterThanEqual(q,M))) return; vec3 uv=(vec3(q)+0.5)/size;
// Velocities live on the lower face of each cell; AT reads the full vector at any point.
#define FX (vec3(0.5,0.0,0.0)/size)
#define FY (vec3(0.0,0.5,0.0)/size)
#define FZ (vec3(0.0,0.0,0.5)/size)
#define AT(t,u) vec3(textureLod(t,(u)+FX,0.0).x,textureLod(t,(u)+FY,0.0).y,textureLod(t,(u)+FZ,0.0).z)
"""


def shader(source, samplers=(), images=(), consts=(), group=(8, 8, 8)):
    i = gpu.types.GPUShaderCreateInfo()
    i.local_group_size(*group)
    for k, (name, kind) in enumerate(samplers):
        i.sampler(k, kind, name)
    for k, (name, fmt, kind, q) in enumerate(images):
        i.image(k, fmt, kind, name, qualifiers=q)
    i.push_constant('VEC3', 'size')
    for kind, name in consts:
        i.push_constant(kind, name)
    i.compute_source(HEAD + source)
    sh = gpu.shader.create_from_info(i)

    def run(groups=GROUPS, **kw):
        sh.bind()
        sh.uniform_float('size', N)
        for name, _ in samplers:
            sh.uniform_sampler(name, kw[name])
        for name, *_ in images:
            sh.image(name, kw[name])
        for kind, name in consts:
            (sh.uniform_int if kind == 'INT' else sh.uniform_float)(name, kw[name])
        gpu.compute.dispatch(sh, *groups)
    return run


S3, WR, RW = 'FLOAT_3D', {'WRITE'}, {'READ', 'WRITE'}
advect = shader("""
void main(){ ID
  vec3 k=dt/(dx*size), n; vec3 O[3]=vec3[3](FX,FY,FZ);
  for(int a=0;a<3;a++){
    vec3 f=uv-O[a], p=f-k*AT(vel,f-0.5*k*AT(vel,f));
    n[a]=textureLod(vel,p+O[a],0.0)[a];
  }
  imageStore(vout,q,vec4(n,0.0));
  imageStore(sout,q,textureLod(sca,uv-k*AT(vel,uv-0.5*k*AT(vel,uv)),0.0));
}""", [('vel', S3), ('sca', S3)], [('vout', 'RGBA16F', S3, WR), ('sout', 'RGBA16F', S3, WR)], [('FLOAT', 'dt'), ('FLOAT', 'dx')])

# Second MacCormack pass: undoes most of the blur of the first, limited to nearby values.
correct = shader("""
void main(){ ID
  vec3 k=dt/(dx*size), n; vec3 O[3]=vec3[3](FX,FY,FZ);
  for(int a=0;a<3;a++){
    vec3 f=uv-O[a], w=AT(vel,f-0.5*k*AT(vel,f)), p=f-k*w+O[a];
    float r=texelFetch(vel1,q,0)[a]+0.5*(texelFetch(vel,q,0)[a]-textureLod(vel1,f+k*w+O[a],0.0)[a]);
    ivec3 c=ivec3(floor(p*size-0.5)); float lo=1e9,hi=-1e9;
    for(int i=0;i<8;i++){float e=texelFetch(vel,clamp(c+ivec3(i&1,(i>>1)&1,(i>>2)&1),ivec3(0),M-1),0)[a]; lo=min(lo,e);hi=max(hi,e);}
    n[a]=clamp(r,lo,hi);
  }
  imageStore(vout,q,vec4(n,0.0));
  vec3 w=AT(vel,uv-0.5*k*AT(vel,uv)), p=uv-k*w;
  vec4 r=texelFetch(sca1,q,0)+0.5*(texelFetch(sca,q,0)-textureLod(sca1,uv+k*w,0.0));
  ivec3 c=ivec3(floor(p*size-0.5)); vec4 lo=vec4(1e9),hi=vec4(-1e9);
  for(int i=0;i<8;i++){vec4 e=texelFetch(sca,clamp(c+ivec3(i&1,(i>>1)&1,(i>>2)&1),ivec3(0),M-1),0); lo=min(lo,e);hi=max(hi,e);}
  imageStore(sout,q,clamp(r,lo,hi));
}""", [('vel', S3), ('sca', S3), ('vel1', S3), ('sca1', S3)], [('vout', 'RGBA16F', S3, WR), ('sout', 'RGBA16F', S3, WR)], [('FLOAT', 'dt'), ('FLOAT', 'dx')])

curl = shader("""
vec3 V(ivec3 o){vec3 u=(vec3(o)+0.5)/size; return AT(vel,u);}
void main(){ ID
  ivec3 x=ivec3(1,0,0),y=ivec3(0,1,0),z=ivec3(0,0,1);
  vec3 a=V(q+x)-V(q-x),b=V(q+y)-V(q-y),c=V(q+z)-V(q-z);
  vec3 w=vec3(b.z-c.y,c.x-a.z,a.y-b.x)/(2.0*dx);
  imageStore(wout,q,vec4(w,length(w)));
}""", [('vel', S3)], [('wout', 'RGBA16F', S3, WR)], [('FLOAT', 'dx')])

# Scalars: x unburnt gas, y heat (1 = hottest flame), z glowing soot, w cold smoke.
burn = shader("""
float hash(vec3 p){p=fract(p*0.3183099+vec3(.1,.7,.3));p*=17.0;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
float noise(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);
  return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
             mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z);}
float L(ivec3 o){return texelFetch(wor,clamp(o,ivec3(0),ivec3(size)-1),0).w;}
void main(){ ID
  vec4 v=texelFetch(vel,q,0), s=texelFetch(sca,q,0), w=texelFetch(wor,q,0), d=texelFetch(wood,q,0);
  vec3 P=(vec3(q)+0.5)*dx-vec3(0.5*size.x*dx,0.5*size.y*dx,0.0);
  if(d.x>0.5){imageStore(vout,q,vec4(0));imageStore(sout,q,vec4(0));return;}
  // Gas leaves the wood in breathing patches rather than as an even skin.
  float puff=noise(P*vec3(6.5)+vec3(0.0,0.0,-time*2.3))*0.65+noise(P*15.0+vec3(7.0,time*3.1,3.0))*0.55;
  float feed=d.y*smoothstep(0.42,0.80,puff)*flow;
  s.x=min(1.0,s.x+feed*dt*15.0);
  s.y=max(s.y,min(1.0,feed*1.3)*0.72);
  v.z+=feed*dt*9.0;
  // Burning needs air, so rich pockets keep their gas and carry it upward.
  float air=clamp(1.12-s.x,0.06,1.0);
  float rate=6.6*air*smoothstep(0.10,0.34,s.y);
  float eaten=s.x*(1.0-exp(-rate*dt));
  s.x-=eaten;
  s.y+=eaten*2.35*(1.0-0.55*s.y);
  s.z+=eaten*2.9;
  s.w+=eaten*0.10*smoothstep(0.9,0.35,s.y);
  // Radiation cools the hottest gas fastest; soot burns away once it meets clean hot air.
  s.y-=dt*(1.5*s.y*s.y*s.y*s.y+1.25*s.y);
  s.z*=exp(-dt*(3.6+6.5*smoothstep(0.30,0.02,s.x)*smoothstep(0.2,0.6,s.y)+16.0*smoothstep(0.50,0.24,s.y)));
  s.x*=exp(-dt*0.5);
  s.w*=exp(-dt*0.35);
  s=max(s,vec4(0.0)); s.y=min(s.y,1.25);
  // Lift, breeze and swirl.
  v.z+=dt*17.0*0.5*(s.y+texelFetch(sca,max(q-ivec3(0,0,1),ivec3(0)),0).y);
  vec3 breeze=vec3(0.16+0.22*sin(time*0.7854*1.0),0.10*sin(time*0.7854*2.0+1.0),0.0);
  v.xyz+=dt*0.55*(breeze-v.xyz)*vec3(1.0,1.0,0.12);
  ivec3 x=ivec3(1,0,0),y=ivec3(0,1,0),z=ivec3(0,0,1);
  vec3 g=vec3(L(q+x)-L(q-x),L(q+y)-L(q-y),L(q+z)-L(q-z));
  g/=(length(g)+1e-3);
  float zone=smoothstep(0.02,0.25,s.y);
  v.xyz+=dt*swirl*dx*cross(g,w.xyz)*(0.35+0.65*zone)*d.z;
  // Small eddies that the grid is too coarse to grow by itself.
  vec3 a=P*9.0-vec3(0,0,time*4.4), b=P*21.0-vec3(0,0,time*6.0);
  vec3 kick=vec3(noise(a),noise(a+31.7),noise(a+63.1))-0.5+0.55*(vec3(noise(b+5.0),noise(b+17.0),noise(b+29.0))-0.5);
  v.xyz+=dt*19.0*d.z*kick*zone*smoothstep(0.05,0.5,P.z);
  // Soft edges so nothing bounces off the sides of the box.
  vec3 e=min(uv,1.0-uv); float rim=min(e.x,e.y);
  v.xyz*=1.0-dt*14.0*smoothstep(0.08,0.0,rim);
  // Air drawn in from outside the box is clean and cold.
  s*=1.0-min(1.0,dt*26.0*smoothstep(0.07,0.01,rim));
  v.z+=dt*10.0*max(-v.z,0.0)*smoothstep(0.35,0.85,uv.z);
  float roof=smoothstep(0.90,1.0,uv.z); s*=1.0-dt*8.0*roof;
  for(int a=0;a<3;a++){ivec3 r=q; r[a]-=1; if(a==2&&r.z<0) v.z=0.0; else if(r[a]>=0&&texelFetch(wood,r,0).x>0.5) v[a]=0.0;}
  imageStore(vout,q,v); imageStore(sout,q,s);
}""", [('vel', S3), ('sca', S3), ('wor', S3), ('wood', S3)], [('vout', 'RGBA16F', S3, WR), ('sout', 'RGBA16F', S3, WR)],
              [('FLOAT', 'dt'), ('FLOAT', 'dx'), ('FLOAT', 'time'), ('FLOAT', 'flow'), ('FLOAT', 'swirl')])

diverge = shader("""
void main(){ ID
  ivec3 x=ivec3(1,0,0),y=ivec3(0,1,0),z=ivec3(0,0,1);
  vec3 v=texelFetch(vel,q,0).xyz;
  float d=texelFetch(vel,min(q+x,M-1),0).x-v.x+texelFetch(vel,min(q+y,M-1),0).y-v.y+texelFetch(vel,min(q+z,M-1),0).z-v.z;
  // Burning gas expands.
  vec4 s=texelFetch(sca,q,0);
  float grow=0.15*s.x*smoothstep(0.1,0.4,s.y);
  imageStore(dout,q,vec4(d*dx-grow*dx*dx));
}""", [('vel', S3), ('sca', S3)], [('dout', 'R32F', S3, WR)], [('FLOAT', 'dx')])

relax = shader("""
void main(){ ID
  if(((q.x+q.y+q.z)&1)!=colour) return;
  if(q.x==0||q.y==0||q.x==M.x-1||q.y==M.y-1||q.z==M.z-1) return;   // open sides and top: outside pressure
  if(texelFetch(wood,q,0).x>0.5) return;
  float c=imageLoad(pre,q).x, sum=0.0, n=0.0;
  for(int i=0;i<6;i++){
    ivec3 r=q+ivec3(i/2==0,i/2==1,i/2==2)*((i&1)*2-1);
    if(r.z<0||texelFetch(wood,r,0).x>0.5) continue;
    sum+=imageLoad(pre,r).x; n+=1.0;
  }
  if(n>0.0) imageStore(pre,q,vec4(mix(c,(sum-texelFetch(dive,q,0).x)/n,over)));
}""", [('dive', S3), ('wood', S3)], [('pre', 'R32F', S3, RW)], [('INT', 'colour'), ('FLOAT', 'over')])

project = shader("""
void main(){ ID
  vec3 v=texelFetch(vel,q,0).xyz; float c=texelFetch(pre,q,0).x; bool in_=texelFetch(wood,q,0).x>0.5;
  for(int a=0;a<3;a++){
    ivec3 r=q; r[a]-=1;
    if(r[a]<0){ if(a==2) v[a]=0.0; else {ivec3 e=q; e[a]+=1; v[a]=texelFetch(vel,e,0)[a]-(texelFetch(pre,e,0).x-c)/dx;} }
    else if(in_||texelFetch(wood,r,0).x>0.5) v[a]=0.0;
    else v[a]-=(c-texelFetch(pre,r,0).x)/dx;
  }
  // The roof only lets air out; otherwise cold air falls in and smothers the fire.
  if(q.z>=M.z-4) v.z=max(v.z,0.0);
  float sp=length(v); v*=min(1.0,9.5/max(sp,1e-4));
  imageStore(vout,q,vec4(v,0.0));
}""", [('vel', S3), ('pre', S3), ('wood', S3)], [('vout', 'RGBA16F', S3, WR)], [('FLOAT', 'dx')])

# What the camera records: the field smeared along its own motion while the shutter is open.
expose = shader("""
void main(){ ID
  vec3 v=AT(vel,uv), k=shut/(dx*size); vec2 f=vec2(0); float sm=0.0, n=0.0;
  for(int i=-4;i<=4;i++){
    vec4 s=textureLod(sca,uv-k*v*float(i)/8.0,0.0);
    float glow=pow(s.z,1.5)*smoothstep(0.26,0.52,s.y);
    f+=vec2(glow,glow*s.y); sm+=s.w; n+=1.0;
  }
  imageStore(fout,q,vec4(f.x/n,f.y/max(f.x,1e-5),sm/n,1.0));
}""", [('vel', S3), ('sca', S3)], [('fout', 'RGBA16F', S3, WR)], [('FLOAT', 'dx'), ('FLOAT', 'shut')])

view = shader("""
vec3 body(float t){ // colour of glowing soot, t in 0..1
  return vec3(1.0,0.0,0.0)*0.9*t*t+vec3(1.0,0.36,0.03)*pow(t,3.0)*3.2+vec3(1.0,0.62,0.18)*pow(t,6.0)*5.0;}
void main(){
  ivec2 q=ivec2(gl_GlobalInvocationID.xy); ivec3 M=ivec3(size); if(q.x>=M.x||q.y>=M.z) return;
  vec3 c=vec3(0); float a=1.0;
  for(int i=0;i<M.y;i++){
    ivec3 o=ivec3(q.x,i,q.y);
    if(texelFetch(wood,o,0).x>0.5){a=0.0; break;}
    vec4 s=texelFetch(fld,o,0);
    float k=s.x*dx*gain; c+=a*k*body(s.y); a*=exp(-k*0.35);
  }
  imageStore(img,q,vec4(c,a));
}""", [('fld', S3), ('wood', S3)], [('img', 'RGBA32F', 'FLOAT_2D', WR)], [('FLOAT', 'dx'), ('FLOAT', 'gain')], group=(8, 8, 1))

SPARKS = 2048
spark = shader("""
float hash(float n){return fract(sin(n*12.9898)*43758.5453);}
void main(){
  ivec2 q=ivec2(gl_GlobalInvocationID.xy); if(q.x>=2048) return;
  vec4 p=imageLoad(ppos,q), v=imageLoad(pvel,q); vec4 b=texelFetch(born,q,0);
  float id=float(q.x);
  if(now<b.w) {imageStore(ppos,q,vec4(b.xyz,0)); return;}
  if(p.w==0.0){
    p=vec4(b.xyz,1.0);
    vec3 r=vec3(hash(id+.1),hash(id+.2),hash(id+.3))-0.5;
    float pop=pow(hash(id+.4),3.0);
    v=vec4(r.x*(1.0+3.2*pop),r.y*(1.0+3.2*pop),0.6+1.4*hash(id+.5)+2.6*pop,0.0);
  }
  vec3 ext=size*dx, u=(p.xyz+vec3(0.5*ext.x,0.5*ext.y,0.0))/ext;
  vec3 cu=clamp(u,vec3(0.002),vec3(0.998)); vec3 air=AT(vel,cu);
  float lost=max(max(abs(u.x-0.5),abs(u.y-0.5)),u.z*0.5)*2.0;
  air=mix(air,vec3(0.25,0.05,0.7),smoothstep(0.9,1.15,lost));
  // Each fleck flutters its own way.
  float w1=5.0+7.0*hash(id+.7), w2=4.0+8.0*hash(id+.8), am=0.35+1.3*hash(id+.9);
  air+=am*vec3(sin(now*w1+id),cos(now*w2+id*1.7),0.4*sin(now*w2*0.7+id*2.3));
  float drag=5.0+9.0*hash(id+.6);
  v.xyz+=dt*(drag*(air-v.xyz)-vec3(0,0,2.6));
  p.xyz+=dt*v.xyz;
  if(p.z<0.012){p.z=0.012; v.xyz*=vec3(0.2,0.2,-0.1);}
  imageStore(ppos,q,p); imageStore(pvel,q,v);
}""", [('vel', S3), ('born', 'FLOAT_2D')], [('ppos', 'RGBA32F', 'FLOAT_2D', RW), ('pvel', 'RGBA32F', 'FLOAT_2D', RW)],
               [('FLOAT', 'dt'), ('FLOAT', 'dx'), ('FLOAT', 'now')], group=(8, 1, 1))

pool = shader("""
void main(){ ivec3 q=ivec3(gl_GlobalInvocationID); int c=block; ivec3 M=ivec3(size)/c; if(any(greaterThanEqual(q,M))) return;
  vec4 a=vec4(0); vec3 m=vec3(0);
  for(int k=0;k<c;k++)for(int j=0;j<c;j++)for(int i=0;i<c;i++){
    ivec3 o=q*c+ivec3(i,j,k); vec4 s=texelFetch(fld,o,0); float e=s.x*pow(s.y,4.0); a.w+=e; m+=e*vec3(o);}
  imageStore(cout,q,vec4(m/max(a.w,1e-6),a.w));
}""", [('fld', S3)], [('cout', 'RGBA32F', S3, WR)], [('INT', 'block')])


# ---------------------------------------------------------------- timeline
def flow_at(k):
    """Gas supply over the loop: a log shifts at frame 98 and the fire flares, then settles."""
    j = k - 98
    flare = np.where(j < 0, 0, np.minimum(1, np.maximum(j, 0) / 7) * np.exp(-np.maximum(j - 7, 0) / 26))
    return 1.0 + .10 * np.sin(2 * np.pi * 3 * k / LOOP) + .07 * np.sin(2 * np.pi * 7 * k / LOOP + 1) + .62 * flare


births = np.concatenate([rng.uniform(0, LOOP, 760), 98 + np.abs(rng.normal(0, 9, 520)), 100 + rng.exponential(24, 300)])
births = np.sort(births % LOOP)
where = lit[rng.integers(0, len(lit), SPARKS)]
start = np.stack([(where[:, 2] + .5) * DX - W / 2, (where[:, 1] + .5) * DX - W / 2, (where[:, 0] + .5) * DX, np.full(SPARKS, 1e6)], 1).astype(np.float32)
start[:, :3] += rng.normal(0, .02, (SPARKS, 3))
start[:len(births), 3] = (births + WARM) / FPS
life = np.clip(rng.lognormal(np.log(1.05), .45, SPARKS), .35, (TAIL - 2) / FPS)

tex2 = lambda d: gpu.types.GPUTexture((SPARKS, 1), format='RGBA32F', data=gpu.types.Buffer('FLOAT', d.size, d.astype(np.float32).ravel()))
born = tex2(start)
ppos, pvel = tex2(np.concatenate([start[:, :3], np.zeros((SPARKS, 1))], 1)), tex2(np.zeros((SPARKS, 4)))

vel, vel1, vel2 = (tex3('RGBA16F') for _ in range(3))
sca, sca1, sca2 = (tex3('RGBA16F') for _ in range(3))
wor, dive, pre, shot = tex3('RGBA16F'), tex3('R32F'), tex3('R32F'), tex3('RGBA16F')
picture = gpu.types.GPUTexture((N[0], N[2]), format='RGBA32F')
BLOCK = NX // 24
COARSE = tuple(n // BLOCK for n in N)
coarse = gpu.types.GPUTexture(COARSE, format='RGBA32F')


def read(t):
    return np.array(memoryview(t.read()))


def advance(now, flow):
    global vel, vel1, vel2, sca, sca1, sca2
    advect(vel=vel, sca=sca, vout=vel1, sout=sca1, dt=DT, dx=DX)
    correct(vel=vel, sca=sca, vel1=vel1, sca1=sca1, vout=vel2, sout=sca2, dt=DT, dx=DX)
    curl(vel=vel2, wout=wor, dx=DX)
    burn(vel=vel2, sca=sca2, wor=wor, wood=wood, vout=vel1, sout=sca, dt=DT, dx=DX, time=now, flow=float(flow), swirl=5.0)
    diverge(vel=vel1, sca=sca, dout=dive, dx=DX)
    for k in range(SWEEPS * 2):
        relax(dive=dive, wood=wood, pre=pre, colour=k & 1, over=1.0 if k > SWEEPS * 2 - 5 else 1.94 if FULL else 1.90)
    project(vel=vel1, pre=pre, wood=wood, vout=vel, dx=DX)
    spark(groups=(SPARKS // 8, 1, 1), vel=vel, born=born, ppos=ppos, pvel=pvel, dt=DT, dx=DX, now=now)


def grade(rgb):
    x = np.clip(rgb, 0, None)
    x = x / (1 + x)
    return (np.clip(x, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)


def write_vdb(k, field, openvdb):
    glow, heat = field[..., 0], field[..., 1]
    keep = glow > .004
    zz, yy, xx = [np.where(keep.any(axis=a))[0] for a in ((1, 2), (0, 2), (0, 1))]
    lo, hi = (zz[0], yy[0], xx[0]), (zz[-1] + 1, yy[-1] + 1, xx[-1] + 1)
    sl = np.s_[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
    grids = []
    for name, a in (('flame', np.where(keep, glow, 0)), ('heat', np.where(keep, heat, 0))):
        # Sixty-four levels per unit are invisible once summed along a ray and halve the file.
        a = np.round(np.ascontiguousarray(a[sl].transpose(2, 1, 0), np.float32) * 256) / 256
        g = openvdb.FloatGrid()
        g.copyFromArray(a, ijk=(int(lo[2]), int(lo[1]), int(lo[0])), tolerance=0.0)
        g.prune()
        g.name = name
        g.saveFloatAsHalf = True
        g.transform = openvdb.createLinearTransform([[DX, 0, 0, 0], [0, DX, 0, 0], [0, 0, DX, 0], [-W / 2 + DX / 2, -W / 2 + DX / 2, DX / 2, 1]])
        grids.append(g)
    openvdb.write(str(CACHE / 'vdb' / f'fire_{k + 1:04d}.vdb'), grids=grids)


frames = WARM + LOOP + TAIL
head, sparks, cells, began = {}, [], [], time.time()
if FULL:
    import openvdb
    (CACHE / 'vdb').mkdir(parents=True, exist_ok=True)
preview = CACHE / ('look_full' if FULL else 'look_test')
preview.mkdir(parents=True, exist_ok=True)
movie = []
for f in range(frames):
    k = f - WARM                      # loop frame, negative while warming up
    for sub in range(SUB):
        now = (f + sub / SUB) / FPS
        advance(now, flow_at((k + sub / SUB) % LOOP) if k >= 0 else flow_at((k + sub / SUB) % LOOP if k > -60 else 0))
    sparks.append((read(ppos)[0], read(pvel)[0]))
    if k < -BLEND or k >= LOOP:
        if k >= LOOP and k % 20:
            continue
    expose(vel=vel, sca=sca, fout=shot, dx=DX, shut=.5 / FPS)
    pool(fld=shot, cout=coarse, block=BLOCK)
    if -BLEND <= k < LOOP:
        cells.append(read(coarse))
    if k >= 0 and k < LOOP:
        view(fld=shot, wood=wood, img=picture, dx=DX, gain=5.0, groups=(GROUPS[0], GROUPS[2], 1))
        movie.append(read(picture)[..., :3])
    if FULL and -BLEND <= k < LOOP:
        field = read(shot)[..., :3]
        if k < 0:
            head[k] = field.astype(np.float16)
        else:
            if k >= LOOP - BLEND:
                # The last frames melt into the ones that came just before the first.
                w = (k - (LOOP - BLEND) + 1) / (BLEND + 1)
                w = w * w * (3 - 2 * w)
                b = head[k - LOOP].astype(np.float32)
                glow = field[..., 0] * (1 - w) + b[..., 0] * w
                heat = (field[..., 0] * field[..., 1] * (1 - w) + b[..., 0] * b[..., 1] * w) / np.maximum(glow, 1e-6)
                field = np.stack([glow, heat, field[..., 2]], -1)
            write_vdb(k, field, openvdb)
    if f % 40 == 0:
        t = read(sca)
        vv = read(vel)
        zi, mid = int(.25 / DX), N[1] // 2
        ring = int(.95 / DX)
        draft = (vv[:zi, mid - 6:mid + 6, N[0] // 2 - ring, 0].mean() - vv[:zi, mid - 6:mid + 6, N[0] // 2 + ring, 0].mean()) / 2
        print(f'  inward draft at the base {draft:.2f} m/s')
        hot = np.where(t[..., 2] > .25)[0]
        print(f'frame {k}: {time.time() - began:.0f}s, top of flame {np.percentile(hot, 99.5) * DX if len(hot) else 0:.2f} m, '
              f'peak speed {np.abs(read(vel)[..., :3]).max():.1f} m/s, soot max {t[..., 2].max():.2f}, heat max {t[..., 1].max():.2f}', flush=True)

pos, spd = np.stack([p for p, _ in sparks]), np.stack([v for _, v in sparks])
np.savez_compressed(root / 'maps' / f'sparks_{MODE}.npz', pos=pos[WARM:].astype(np.float32), vel=spd[WARM:, :, :3].astype(np.float32),
                    birth=np.r_[births, np.full(SPARKS - len(births), 1e6)], life=life * FPS, count=len(births))
cells = np.stack(cells)
np.savez_compressed(root / 'maps' / f'light_{MODE}.npz', cells=cells.astype(np.float32), blend=BLEND, block=BLOCK, dx=DX, size=N)
m = np.stack(movie)[:, ::-1]
np.save(preview / 'movie.npy', m.astype(np.float16))
print('done', m.shape, 'brightness', m.mean((1, 2, 3))[::24].round(3), 'seconds', round(time.time() - began), flush=True)
