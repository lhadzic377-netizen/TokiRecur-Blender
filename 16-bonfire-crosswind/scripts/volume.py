"""March rays through the Blender volume sequence up to the first Cycles surface."""
from pathlib import Path
import sys,time,openvdb,gpu
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wood import *
gpu.init()
W,H=1920,1080
dst=TMP/'flames'
dst.mkdir(exist_ok=True)
def upload(a):
    v=np.ascontiguousarray(a,'f')
    t=gpu.types.GPUTexture(v.shape[::-1],format='R32F',data=gpu.types.Buffer('FLOAT',v.size,v.ravel()))
    t.filter_mode(True)
    return t

z=upload(np.load(TMP/'basis/depth.npy'))
image=gpu.types.GPUTexture((W,H),format='RGBA32F')
info=gpu.types.GPUShaderCreateInfo()
info.local_group_size(16,8)
info.sampler(0,'FLOAT_2D','depth')
info.sampler(1,'FLOAT_3D','glow')
info.sampler(2,'FLOAT_3D','smoke')
info.sampler(3,'FLOAT_3D','detail')
info.image(0,'RGBA32F','FLOAT_2D','rays',qualifiers={'WRITE'})
info.push_constant('FLOAT','phase')
info.compute_source("""
float turb(vec3 p){
  return textureLod(detail,(fract(p/64.)*64.+1.)/66.,0.).r-.5;
}
void main(){
  ivec2 q=ivec2(gl_GlobalInvocationID.xy);
  vec2 slope=(vec2(q)+.5-vec2(960,540))*vec2(1.,-1.)/2400.+vec2(0.,.104);
  float endY=min(texelFetch(depth,q,0).x,8.974);
  vec3 eye=vec3(-.084,-7.95,.38);
  vec3 ray=vec3(slope.x,1.,slope.y);
  if(endY<=6.926||abs(slope.x)>.299||slope.y<-.072){
    imageStore(rays,q,vec4(0,0,0,1));
    return;
  }
  vec3 offset=vec3(1.94,1.024,0.);
  vec3 size=vec3(3.584,2.048,3.328);
  vec3 sum=vec3(0);
  float tau=1.;
  const float ds=.0061;
  for(float y=6.926+ds*.5;y<endY;y+=ds){
    vec3 p=eye+y*ray;
    vec3 uv=(p+offset)/size;
    if(uv.x<=.002||uv.x>=.998||uv.z<.002||uv.z>=.992) continue;
    float a=textureLod(glow,uv,0.).x;
    float s=textureLod(smoke,uv+vec3(.010666667)/size,0.).x;
    if(a<.009&&s<.018) continue;
    vec3 p1=p*vec3(21,22,14);
    p1+=vec3(64.,0.,-64.*5.)*phase;
    float eddy=turb(p1)+.47*turb(p1*2.+vec3(12.,0.,0.));
    if(a>.012){
      float b=textureLod(glow,uv+vec3(eddy,-.4*eddy,turb(p1+19.))*.032/size,0.).x;
      a=mix(a,b,.93)*max(.04,1.+eddy*.68+.29*turb(p1*4.+10.));
      float heat=smoothstep(.05,.83,a);
      vec3 color=mix(vec3(1.,.028,.001),vec3(1.,.38,.048),heat);
      color+=smoothstep(.76,1.07,a)*vec3(0.,.143,.21);
      float flick=pow(a,5.15)*73.*(1.-.83*smoothstep(1.60,2.47,p.z));
      sum+=tau*ds*color*flick;
    }
    float shade=smoothstep(.9,1.6,p.z)*(1.-smoothstep(2.0,3.2,p.z));
    sum+=tau*vec3(.117,.056,.028)*ds*s*shade*(1.+.64*eddy);
    tau*=exp(-ds*(s*.56+a*.37));
  }
  imageStore(rays,q,vec4(sum,tau));
}
""")
compute=gpu.shader.create_from_info(info)
# The border keeps trilinear sampling continuous across the 3D noise tiles.
noise=upload(np.pad(np.random.default_rng(735).random((64,64,64),dtype='f'),1,mode='wrap'))
def grid(g,shape):
    arr=np.zeros(shape,'f')
    g.copyToArray(arr)
    return upload(arr.T)
def render(f):
    tic=time.monotonic()
    path=ROOT/'volumes'/f'crosswind_{f:04d}.vdb'
    v={g.name:g for g in openvdb.readAll(str(path))[0]}
    a=grid(v['incandescence'],(336,192,312))
    b=grid(v['soot'],(112,64,104))
    compute.bind()
    for key,value in [('depth',z),('glow',a),('smoke',b),('detail',noise)]:compute.uniform_sampler(key,value)
    compute.uniform_float('phase',(f-1)/240)
    compute.image('rays',image)
    gpu.compute.dispatch(compute,W//16,H//8,1)
    out=np.array(memoryview(image.read()))
    assert np.isfinite(out).all() and out[:,:,0].max()>1
    np.save(dst/f'{f:03d}.npy',out.astype('f2'))
    print(f'Atmosphere {f} peak {out[:,:,0].max():.2f}, {time.monotonic()-tic:.3f}s',flush=True)
args=sys.argv[sys.argv.index('--')+1:]
for f in (range(1,241) if args[0]=='all' else map(int,args)):render(f)
