from flight import *
import os,sys,subprocess,time,math
from PIL import Image,ImageDraw
P=home.parent/'Blackout'
sys.path.insert(0,str(P/'py'))
import moderngl as gl
full='master' in sys.argv or 'sample' in sys.argv
W,H=(3840,2160) if full else (1280,720)
G=gl.create_standalone_context(require=430,backend='egl')
print(G.info['GL_RENDERER'],flush=True)
world=np.load(cache/'planes.npy')
views=np.load(cache/'views.npy')
lenses=np.load(cache/'lens.npy')
trails=np.load(cache/'trails.npz')
plumes=[[] for i in cuts]
for key in trails.files:
    a,i,j=map(int,key.split('_'))
    plumes[a].append((i,trails[key]))
stage=P/'Full3D'
def shader(v,f):
    return G.program(vertex_shader='#version 430\n'+v,fragment_shader='#version 430\n'+f)
quad='''
out vec2 uv;
void main(){
    vec2 a=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    uv=vec2(a.x,1-a.y);
    gl_Position=vec4(2*a-1,0,1);
}'''
exec(compile((home/'sky.py').read_text(),str(home/'sky.py'),'exec'))
from flight import F
depth=shader('''
in vec3 pos;
uniform mat4 shadow;
void main(){gl_Position=shadow*vec4(pos,1.);}
''','void main(){}')
plane=shader('''
in vec3 pos,norm;
in vec2 tex;
in vec4 paint;
in vec2 params;
uniform mat4 model,projection,old,shadow;
out vec3 n,v,st;
out vec2 tc,metal;
out vec4 col,prior,now;
void main(){
    vec4 p=vec4(pos,1.);
    n=mat3(model)*norm;v=(model*p).xyz;
    tc=vec2(tex.x,1.-tex.y);
    st=(shadow*p).xyz*.5+.5;
    col=paint;metal=params;
    prior=projection*old*p;
    gl_Position=now=projection*vec4(v,1.);
}
''','''
in vec3 n,v,st;
in vec2 tc,metal;
in vec4 col,prior,now;
uniform sampler2DArray maps;
uniform sampler2DShadow shade;
uniform sampler2D sky;
uniform vec3 sun;
uniform float warmth,boost,time;
uniform sampler2D cloudView;
uniform int actor;
layout(location=0) out vec4 color;
layout(location=1) out vec4 velocity;
float schlick(float a){return pow(1.-clamp(a,0.,1.),5.);}
void main(){
    vec3 N=normalize(n),V=normalize(-v);
    if(dot(N,V)<0.)N=-N;
    int k=int(col.w+.5);
    float m=metal.x,r=metal.y;
    vec3 base=col.rgb;
    if(k>0 && (k<=7 || k>=13)){
        vec3 channels=texture(maps,vec3(tc,k>=13?k-6:k-1)).rgb;
        if(k>=7){
            base=pow(channels,vec3(2.22))*.82;
        }else{
            base=vec3(.755,.83,.93)*pow(channels.r,2.14);
            r=channels.g;
            vec3 gx=dFdx(v),gy=dFdy(v);
            vec3 t=cross(gy,N),b=cross(N,gx);
            float det=dot(gx,t);
            vec3 grad=t*dFdx(channels.b)+b*dFdy(channels.b);
            N=normalize(N-.0027*grad*sign(det)/max(abs(det),.0000001));
        }
    }
    float nl=max(0.,dot(sun,N)),nv=max(.003,dot(N,V));
    vec3 H=normalize(sun+V);
    float nh=max(0.,dot(H,N));
    float a=max(.0035,r*r*r*r);
    float dd=nh*nh*(a-1.)+1.;
    float spec=a/(3.14159*dd*dd+.000001);
    float vis=0.;
    for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)
        vis+=texture(shade,vec3(st.xy+vec2(i,j)*.00039,st.z-.00041-.00041*(1.-nl)))/9.;
    vec3 f0=mix(vec3(.037),base,m);
    vec3 F=f0+(1.-f0)*schlick(dot(H,V));
    vec3 R=reflect(-V,N);
    vec3 env=mix(vec3(.164,.205,.246),vec3(.315,.49,.726),smoothstep(-.75,.51,N.y));
    vec3 shine=mix(vec3(.116,.179,.27),vec3(.262,.455,.786),smoothstep(-.6,.51,R.y));
    shine+=vec3(1.,.82,.612)*exp(-abs(R.y-.08)*7.)*(.18+max(0.,-R.x)*.69);
    vec3 sunCol=mix(vec3(1.,.863,.68),vec3(1.,.65,.358),warmth);
    vec3 rad=base*(env*.81+sunCol*nl*2.44*vis)*(1.-m*.39);
    rad+=min(vec3(3.),F*spec*nl*vis*sunCol*1.49/(.22+nv*3.));
    rad+=shine*(f0+schlick(nv)*.27)*(.22+.94*(1.-r));
    rad+=sunCol*pow(max(0.,dot(R,normalize(vec3(-.51,.67,-.56)))),23.)*.234;
    rad+=sunCol*pow(1.-nv,4.)*max(0.,N.y)*.236;
    if(k==8 || k==9 || k==12){
        vec2 refl=vec2(.5+atan(R.x,R.z)*.15915,clamp(.515-.51*R.y,0.,1.));
        vec3 view=pow(texture(sky,vec2(refl.x,1.-refl.y)).rgb,vec3(2.1));
        vec3 coat=mix(vec3(.09,.135,.245),vec3(.59,.285,.083),smoothstep(.25,.85,1.-nv));
        rad=vec3(.005,.009,.018)+view*(coat+.13+schlick(nv)*1.7);
        rad+=sunCol*3.5*pow(max(0.,dot(R,sun)),245.);
    }
    if(k==10 || k==11)rad=base*3.;
    rad+=boost*vec3(1.,.311,.059)*(.089+.391*max(0.,dot(N,normalize(vec3(.34,.16,.64)))));
    rad=rad/(1.+rad*.681);
    vec3 c=pow(max(rad,vec3(0.)),vec3(.466));
    float haze=clamp((length(v)-93.)*.000126,.0,.172);
    c=mix(c,vec3(.62,.745,.865),haze);
    color=vec4(c,1.);
    velocity=vec4(clamp((now.xy/now.w-prior.xy/prior.w)*.214,vec2(-.052),vec2(.052)),1.,1.);
}''')
final=shader(quad,'''
in vec2 uv;
out vec4 frag;
uniform sampler2D imageIn,velocity;
uniform float time;
void main(){
    vec2 p=vec2(uv.x,1.-uv.y);
    vec2 move=texture(velocity,p).xy;
    vec3 c=texture(imageIn,p).rgb;
    if(length(move)>.00066){
        for(int i=1;i<=12;i++)c+=texture(imageIn,p+move*((float(i)-6.5)/11.)).rgb;
        c/=13.;
    }
    vec2 q=uv-.5;
    float grain=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))+time*.34529));
    c=mix(vec3(dot(c,vec3(.2126,.7152,.0722))),c,1.086);
    c=clamp((c-.41)*1.073+.415,0.,1.);
    c=c*(1.-.31*dot(q,q))+vec3(.006,.011,.021)+(grain-.5)*.009;
    frag=vec4(c*smoothstep(0.,1.15,time),1.);
}''')
plume=shader('''
in vec2 corner;
in vec4 origin;
in vec4 paint;
in vec4 wind;
out vec2 uv;
flat out vec4 color;
flat out vec4 flow;
uniform mat4 proj;
void main(){
    vec4 pt=proj*vec4(origin.xyz,1.);
    pt.xy+=corner*origin.w*vec2(proj[0][0],proj[1][1]);
    gl_Position=pt;
    uv=corner;color=paint;flow=wind;
}''','''
in vec2 uv;
flat in vec4 color;
flat in vec4 flow;
uniform sampler3D volume;
layout(location=0) out vec4 C;
layout(location=1) out vec4 V;
void main(){
    float r=dot(uv,uv);
    if(r>1.)discard;
    vec3 p=vec3(uv*.031+flow.xy,flow.z);
    float noise=texture(volume,p).r*.51+texture(volume,p*2.19).r*.267+texture(volume,p*4.24).r*.153+texture(volume,p*9.21).r*.07;
    float cloud=(1.-r)+.81*(noise-.5);
    float falloff=smoothstep(.071,1.,cloud);
    float coverage=falloff*falloff*color.a*(.61+.79*noise);
    float light=.731+.221*uv.y-.122*uv.x+.464*noise;
    vec3 tint=color.rgb*light+vec3(.149,.127,.113)*max(0.,uv.y-.154);
    C=vec4(tint,clamp(coverage,0.,1.));
    V=vec4(0.);
}''')
paint=G.texture_array((4096,4096,10),3)
for i,name in enumerate(['01_Spine','02_Fairings','03_Wings','03_Wings_clear','04_Stabilizers','05_Fins','Frost','J20','Typhoon','Rafale']):
    im=Image.open((P.parent/'maps' if i<6 else P/'assets' if i==6 else home/'maps')/(name+'.png')).convert('RGB')
    paint.write(im.tobytes(),viewport=(0,0,i,4096,4096,1),alignment=1)
paint.build_mipmaps();paint.anisotropy=4
paint.repeat_x=paint.repeat_y=False
meshes=[]
for idx,name in enumerate(names):
    a=np.load((P if idx<2 else home)/'cache'/(name+'.npz'))
    verts=a['v']
    if idx>=2:verts[verts[:,11]==7,11]=idx+11
    v=G.buffer(verts.tobytes());i=G.buffer(a['i'].tobytes())
    meshes.append((G.vertex_array(plane,[(v,'3f 3f 2f 4f 2f','pos','norm','tex','paint','params')],i),G.vertex_array(depth,[(v,'3f 44x','pos')],i)))
ms=G.framebuffer([G.renderbuffer((W,H),4,samples=4),G.renderbuffer((W,H),4,samples=4,dtype='f2')],G.depth_renderbuffer((W,H),samples=4))
texA=G.texture((W,H),4);texB=G.texture((W,H),4,dtype='f2')
for t in [texA,texB]:t.repeat_x=t.repeat_y=False
fb=G.framebuffer([texA,texB])
shadow=G.depth_texture((2048,2048));shadow.compare_func='<='
shadow.repeat_x=shadow.repeat_y=False
sf=G.framebuffer(depth_attachment=shadow)
output=G.framebuffer([G.texture((W,H),4)])
finish=G.vertex_array(final,[])
def assign(s,**kw):
    for key,val in kw.items():
        if key not in s:continue
        if isinstance(val,np.ndarray) and val.ndim==2:s[key].write(val.T.copy().astype('f').tobytes())
        else:s[key].value=val
assign(plane,maps=2,shade=3,sky=4)
assign(final,imageIn=6,velocity=7)
assign(plume,volume=9)
batch=G.buffer(reserve=48*32000)
quadbuf=G.buffer(np.array([[-1,-1],[1,-1],[1,1],[-1,-1],[1,1],[-1,1]],'f').tobytes())
smoke=G.vertex_array(plume,[(quadbuf,'2f','corner'),(batch,'4f 4f 4f /i','origin','paint','wind')])
rng=np.random.default_rng(355)
domeQuad=G.vertex_array(dome,[])
mistQuad=G.vertex_array(clouds,[])
composeQuad=G.vertex_array(backdrop,[])
worldtex=G.texture((W,H),4,dtype='f2')
atmo=G.texture((W//2,H//2),4,dtype='f2')
worldtex.repeat_x=worldtex.repeat_y=atmo.repeat_x=atmo.repeat_y=False
landfb=G.framebuffer([worldtex],G.depth_renderbuffer((W,H)))
mistfb=G.framebuffer([atmo])
volume=G.texture3d((96,96,96),1,rng.integers(0,256,(96,96,96),dtype=np.uint8).tobytes())
volume.filter=(gl.LINEAR,gl.LINEAR)
assign(dome,volume=9)
assign(terrain,volume=9)
assign(clouds,volume=9,ground=4)
assign(backdrop,ground=4,mist=10)
def landscape():
    grid=relief['height']
    count=len(grid)
    dz,dx=np.gradient(grid,48/(count-1))
    norm=np.stack([-dx,np.ones_like(grid),dz],axis=2)
    norm/=np.linalg.norm(norm,axis=2,keepdims=True)
    x,z=np.meshgrid(np.linspace(-24,24,count,dtype='f'),np.linspace(14,-34,count,dtype='f'))
    vertices=np.concatenate([np.stack((x,grid,z),axis=2),norm,relief['shadow'][:,:,None],relief['ao'][:,:,None]],axis=2)
    v=G.buffer(vertices.astype('f').tobytes())
    step=128
    j=np.arange(step,dtype='i')[None,:]+np.arange(step,dtype='i')[:,None]*count
    offsets=np.stack((j,j+1,j+count,j+1,j+count+1,j+count),axis=2).reshape(-1)
    lod=[]
    for row in range(0,count-1,step):
        for col in range(0,count-1,step):
            lod.append((row*count+col,x[row,col]+1.5,14-row*48/(count-1)-1.5))
    index=np.array([i[0] for i in lod],dtype='i')[:,None]+offsets
    idx=G.buffer(index.tobytes())
    vao=G.vertex_array(terrain,[(v,'3f 3f 2f','vertex','normal','exposure')],idx)
    return vao,np.array([[x,2.5,z,1] for _,x,z in lod]).T,len(offsets)
groundMesh,tiles,block=landscape()
def environment(n,prior,projection):
    A=views[n].copy();A[:3,3]/=1000
    old=views[prior].copy();old[:3,3]/=1000
    eye=-A[:3,:3].T@A[:3,3]
    sun=unit(np.array([-.663,.551,-.457]))
    env=dict(eye=tuple(eye),skyRot=A[:3,:3].T,time=n/fps,daylight=tuple(sun),lens=lenses[n])
    G.disable(gl.DEPTH_TEST);landfb.use();landfb.clear(depth=1.)
    volume.use(9);assign(dome,**env);domeQuad.render(vertices=3)
    G.enable(gl.DEPTH_TEST)
    vp=projection.copy();vp[2,2]=-1.0006;vp[2,3]=-.06
    assign(terrain,vp=vp@A,**env)
    for extension in [0.,1.]:
        tilepos=tiles.copy()
        if extension:tilepos[2]=28.-tilepos[2]
        assign(terrain,extension=extension)
        gridpos=A@tilepos
        z=-gridpos[2]
        mask=(z>-4)&(z<38)&(abs(gridpos[0])<z*.5/lenses[n]+4.41)&(abs(gridpos[1])<z*.5/(aspect*lenses[n])+4.37)
        breaks=np.where(np.diff(np.r_[False,mask,False]))[0]
        for start,stop in breaks.reshape(-1,2):
            groundMesh.render(first=int(start*block),vertices=int((stop-start)*block))
    G.disable(gl.DEPTH_TEST);mistfb.use();worldtex.use(4)
    assign(clouds,cap=.099,**env);mistQuad.render(vertices=3)
    atmo.use(10);ms.use()
    vp[:2]*=lenses[prior]/lenses[n]
    assign(backdrop,previous=vp@old,**env);composeQuad.render(vertices=3)
def vapour(n,a,projection):
    t=n/fps;view=views[n]
    hold=holds[a]
    particles=[]
    for i,p in plumes[a]:
        end=np.searchsorted(p[:,0],t,side='right')
        begin=np.searchsorted(p[:,0],t-hold)
        if end<=begin:continue
        dt=t-p[begin:end,0];x=p[begin:end,1:].copy()
        f=p[begin:end,0]*8.7+19.1*i
        if a==14:
            radius=7.43+np.minimum(6.25,dt*.411)
            density=.209*np.ones_like(dt)
            tint=(1.04,1.045,1.068)
            x[:,0]+=.12*dt+.36*np.sin(f*.44)*np.minimum(dt,3)
            x[:,1]+=.201*dt+.37*np.sin(f*.82)*np.minimum(dt,3.5)+.31*np.sin(f*4.31)*np.minimum(2.,dt)
        else:
            radius=(.635+1.4*dt**.716)*(1.51 if a==4 else 1.2 if a in (7,12) else 1.)
            density=.441/(1+.49*dt)**.81
            tint=(1.028,1.017,.998)
            if a in (2,4,6,7,12) and i%5 in (3,4):tint=(.56,.794,1.014)
            if a in (7,12) and i==0:tint=(1.09,.818,.448)
            x[:,0]+=(.618+.086*np.sin(f*.47))*dt
            x[:,1]+=(.272+.144*np.sin(f*.853))*dt
        r=radius*(1+.068*np.cos(f*2.41)+.054*np.sin(f*.772))
        y=x@view[:3,:3].T+view[:3,3]
        alpha=density*(1-smooth((dt/hold-.68)/.32))
        if a==1:alpha*=.61
        if a==14:alpha*=.84+.19*np.sin(4.21*f)+.124*np.sin(f*1.78)
        mask=(y[:,2]<-2)&(np.abs(y[:,0])<-.5*y[:,2]/lenses[n]+r)&(np.abs(y[:,1])<-.5*y[:,2]/(aspect*lenses[n])+r)
        arr=np.column_stack((y,r,np.broadcast_to(tint,(len(dt),3)),alpha,f*.0061+dt*.018,.032*np.cos(f*.28),f*.0128+dt*.043,dt))
        particles.append(arr[mask])
        if a==14:
            drift=arr[mask][::2].copy()
            phase=drift[:,8]*261
            drift[:,1]+=drift[:,3]*(.617+.21*np.sin(phase))
            drift[:,0]+=.22*drift[:,3]*np.cos(phase*1.34)
            drift[:,3]*=1.18
            drift[:,4:7]=[.958,.981,1.068]
            drift[:,7]*=.46
            particles.append(drift)
    if not particles:return
    points=np.concatenate(particles)
    if len(points)==0:return
    points=points[points[:,2].argsort()].astype('f')
    G.enable(gl.BLEND|gl.DEPTH_TEST);ms.depth_mask=False
    G.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
    assign(plume,proj=projection)
    batch.write(points.tobytes())
    smoke.render(vertices=6,instances=len(points))
    ms.depth_mask=True;G.disable(gl.BLEND|gl.DEPTH_TEST)
def render(n):
    a=scene(n);t=n/fps
    last=max(F[a],n-1)
    f=lenses[n]
    proj=np.array([[2*f,0,0,0],[0,2*f*aspect,0,0],[0,0,-1.00001,-.2],[0,0,-1,0]])
    ms.use();ms.clear(depth=1)
    environment(n,last,proj)
    sun=unit(views[n,:3,:3]@np.array([-.663,.551,-.457]))
    side=unit(np.cross([0,1,0],sun))
    light=np.stack([side,np.cross(sun,side),-sun])
    paint.use(2);G.enable(gl.DEPTH_TEST)
    for i in range(size(a)):
        mesh=meshes[i%5]
        m=views[n]@world[n,i]
        sm=np.eye(4);sm[:3,:3]=light@m[:3,:3]/12
        sm[:3,3]=-sm[:3,0]*mid[i%5]
        sf.use();sf.clear(depth=1)
        assign(depth,shadow=sm);mesh[1].render()
        ms.use();shadow.use(3)
        assign(plane,model=m,old=views[last]@world[last,i],sun=tuple(sun),projection=proj,shadow=sm,warmth=.245,boost=0.)
        mesh[0].render()
    G.disable(gl.DEPTH_TEST)
    vapour(n,a,proj)
    G.copy_framebuffer(fb,ms)
    output.use();texA.use(6);texB.use(7)
    assign(final,time=t);finish.render(vertices=3)
    return np.frombuffer(output.read(components=3,alignment=1),np.uint8).reshape(H,W,3)[::-1]
def contact(times,name):
    sheet=Image.new('RGB',(1600,246*math.ceil(len(times)/4)))
    pen=ImageDraw.Draw(sheet)
    for j,t in enumerate(times):
        n=int(t*fps);im=Image.fromarray(render(n))
        x=j%4*400;y=j//4*246
        sheet.paste(im.resize((398,224)),(x,y))
        pen.text((x+7,y+226),f'{t:.2f}  {titles[scene(n)]}')
    sheet.save(cache/name,quality=95)
if __name__=='__main__':
    start=time.perf_counter()
    if 'sheet' in sys.argv:
        contact([1,6,10,14,18,22,25,29,31,35,38,40,43,46,49,50,53,57,60,63,67,69,73,77,79,82,86,88,91,94,97,99,102,105,107,110,112,115,117,120,123,125.9,128,134,137,143,147,151,154,157,160,164],'proof.jpg')
        for t in [5,25,46,93,104,113,124,152,163]:Image.fromarray(render(int(t*fps))).save(cache/f'pic{t}.jpg',quality=97)
    else:
        test='sample' in sys.argv
        frames=range(117*fps,125*fps) if test else range(F[-1])
        dest=cache/'Scale.mp4' if test else out/'Arena.mp4' if full else cache/'Performance.mp4'
        args=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-i',str(out/'Arena.wav'),'-shortest','-c:v','libx264','-threads','18','-preset','fast' if full else 'veryfast','-crf','16' if full else '18','-vf','scale=out_color_matrix=bt709,format=yuv420p','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-c:a','aac','-b:a','320k','-movflags','+faststart',str(dest)]
        proc=subprocess.Popen(args,stdin=subprocess.PIPE)
        for n in frames:
            proc.stdin.write(render(n).tobytes())
            if n%480==0:print(n,round(time.perf_counter()-start,1),flush=True)
        proc.stdin.close()
        assert proc.wait()==0
    print('Elapsed',round(time.perf_counter()-start,2))
