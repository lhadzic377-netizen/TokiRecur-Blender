from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
import gpu
import numpy as np

gpu.init()
count = 1152
info = gpu.types.GPUShaderCreateInfo()
info.local_group_size(64,1)
info.image(0,'RGBA32F','FLOAT_2D','output_pos',qualifiers={'WRITE'})
info.image(1,'RGBA32F','FLOAT_2D','output_vel',qualifiers={'WRITE'})
info.push_constant('VEC3','head')
info.compute_source("""
float rnd(float x){return fract(sin(x*12.859+1.72)*3671.951);}
void main(){
  ivec2 id=ivec2(gl_GlobalInvocationID.xy);
  float i=float(id.x);
  int born=int(rnd(i+19.1)*240.);
  int age=(id.y+240-born)%240;
  float life=13.+30.*rnd(i+2.6);
  vec4 pt=vec4(0.);
  vec3 v=vec3(0.);
  if(float(age)<life){
    float a=6.283185307*float(born)/240.;
    mat2 spin=mat2(cos(a),sin(a),-sin(a),cos(a));
    mat2 tilt=mat2(0.9510565,0.309017,-0.309017,0.9510565);
    float h=rnd(i+.42);
    float side=rnd(i+3.2)<.55?-1.:1.;
    vec3 p=side<0.?vec3(-101.+26.*pow(abs(2.*h-1.),2.),0.,58.-138.*h):
                     vec3(94.,(rnd(i+5.9)-.5)*55.,(h-.5)*64.);
    p.xz=tilt*p.xz;
    p+=head;
    p.xy=spin*p.xy;
    v=vec3(side*(24.+140.*rnd(i+6.2)),150.*(rnd(i+7.9)-.5),180.*(rnd(i+1.3)-.53));
    v.xy=spin*v.xy;
    for(int k=0;k<age;k++){
      vec3 wind=vec3(sin(p.z*.05),sin(p.x*.07),cos(p.y*.05));
      v+=(42.*wind-1.4*v-vec3(0.,0.,118.))/30.;
      p+=v/30.;
    }
    pt=vec4(p,(.14+.46*rnd(i+18.59))*pow(1.-float(age)/life,.76));
  }
  imageStore(output_pos,id,pt);
  imageStore(output_vel,id,vec4(v,0.));
}
""")
shader=gpu.shader.create_from_info(info)
pos,vel=[gpu.types.GPUTexture((count,N),format='RGBA32F') for _ in range(2)]
shader.bind()
shader.image('output_pos',pos)
shader.image('output_vel',vel)
shader.uniform_float('head',HEAD)
gpu.compute.dispatch(shader,count//64,N,1)
p,v=[np.asarray(t.read().to_list(),np.float32).reshape(N,count,4) for t in (pos,vel)]
f,i=np.where(p[:,:,3]>0)
assert np.isfinite(p).all() and np.isfinite(v).all() and len(set(f))==N
np.savez_compressed(ROOT/'ion.npz',p=p[f,i],v=v[f,i,:3],f=f.astype(np.int32))
print(gpu.platform.renderer_get(),len(f),np.bincount(f).min(),np.bincount(f).max())
