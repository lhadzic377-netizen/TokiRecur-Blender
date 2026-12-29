from staging import *
import subprocess,sys,time,json
from PIL import Image,ImageDraw
sys.path.insert(0,str(P.parents[1]/'Blackout/py'))
import moderngl as gl
full='master' in sys.argv or 'sample' in sys.argv
W,H=(3840,2160) if full else (1280,720)
G=gl.create_standalone_context(require=430,backend='egl')
print(G.info['GL_RENDERER'],flush=True)
views=np.load(cache/'views.npy')
lenses=np.load(cache/'lens.npy')
motion=np.load(cache/'motion.npy')
roles=json.loads((cache/'roles.json').read_text())
def shader(v,f):
    return G.program(vertex_shader='#version 430\n'+v,fragment_shader='#version 430\n'+f)
quad='''
out vec2 uv;
void main(){
    vec2 a=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    uv=vec2(a.x,1-a.y);
    gl_Position=vec4(2*a-1,0,1);
}'''

exec(compile((P/'atmosphere.py').read_text(),str(P/'atmosphere.py'),'exec'))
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
uniform float clock;
out vec3 n,v,st,localPos;
out vec2 tc,metal;
out vec4 col,prior,now;
void main(){
    vec4 p=vec4(pos,1.);
    if(abs(paint.w-17.)<.1){float q=clamp((-pos.x-55.)*.2,0.,1.);p.y+=.315*sin(q*7.-clock*5.4)*q;p.z+=.133*cos(q*9.-clock*4.19)*q;}
    localPos=p.xyz;n=mat3(model)*norm;v=(model*p).xyz;
    tc=vec2(tex.x,1.-tex.y);
    st=(shadow*p).xyz*.5+.5;
    col=paint;metal=params;
    prior=projection*old*p;
    gl_Position=now=projection*vec4(v,1.);
}
''',environmentCode+'''
in vec3 n,v,st,localPos;
in vec2 tc,metal;
in vec4 col,prior,now;
uniform sampler2DArray maps;
uniform sampler2DShadow shade;
uniform sampler2D deck;
uniform bool ship;
uniform sampler2D noiseMap;
uniform float shadowWidth;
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
    if(k>0 && (k<=7 || (k>=13 && k<16))){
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

    if(k==18){
        float g=texture(noiseMap,localPos.xy*.342).r;
        float weather=texture(noiseMap,localPos.xy*.0176).r;
        base*=.84+.116*g+.179*weather;
        r=.37+.138*g;
        vec2 panel=vec2(localPos.x-.786*abs(localPos.y),localPos.x+.79*abs(localPos.y));
        vec2 seam=abs(fract((panel+vec2(.14,.377))*vec2(.386,.451))-.5);
        float stroke=min(seam.x,seam.y);
        float thickness=max(fwidth(stroke),.0001);
        base*=1.-.34*(1.-smoothstep(.0007,.0029+thickness,stroke))*(1.-smoothstep(.031,.149,thickness));
        if(actor==6){
            float grain=texture(noiseMap,floor(panel*vec2(.386,.451))/512.).r;
            base*=.927+.114*grain;
            float hatch=length((localPos.xy-vec2(8.86,0.))*vec2(.917,1.));
            base+=vec3(.066,.078,.087)*(1.-smoothstep(.007,.033,abs(hatch-.411)));
            float strips=abs(abs(localPos.y)-1.84);
            if(localPos.x>6.6 && localPos.x<9.81 && strips<.036)base+=vec3(.059,.066,.071);
        }
    }
    if(ship){
        if(k==16){
            vec2 q=vec2(tc.x,1.-tc.y);
            base=pow(texture(deck,q).rgb,vec3(2.2));
            r=.593+.17*texture(noiseMap,localPos.xy*.021).r;m=.093;
            vec3 gain=texture(noiseMap,localPos.xy*.123).rgb-.5;
            N=normalize(N+.071*gain);
        }else if(k!=17){
            vec2 q=vec2(localPos.x+localPos.y,localPos.z);
            float mult=texture(noiseMap,q*vec2(.0027,.00057)).r;
            float grunge=texture(noiseMap,q*vec2(.018,.003)).r;
            float aged=texture(noiseMap,q*vec2(.094,.012)).r;
            float mask=smoothstep(.554,.83,.37*mult+.48*grunge+.15*aged);
            base*=.83+.186*mult+.086*aged;
            base=mix(base,base*vec3(.622,.511,.463),mask*.596);
            r=.457+.25*grunge;
            if(localPos.z<19.){
                vec2 seam=abs(fract(q*vec2(.154,.455))-.5);
                float aa=max(.001,fwidth(seam.y));
                base*=1.-.174*(1.-smoothstep(.0,.01+aa,min(seam.x,seam.y)))*(1.-smoothstep(.04,.11,aa));
                base*=.6+.4*smoothstep(.38,6.,localPos.z);
                base*=1.-.32*smoothstep(12.5,17.8,localPos.z);
            }
        }
    }
    vec3 WN=invView*N;
    vec3 H=normalize(sun+V);
    vec3 R=reflect(-V,N);
    float nl=max(dot(N,sun),0.),nv=max(.015,dot(N,V)),nh=max(.0,dot(N,H));
    float vis=0.;
    for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)
        vis+=texture(shade,vec3(st.xy+vec2(i,j)*shadowWidth,st.z-.00025-.00031*(1.-nl)))/9.;
    if(any(lessThan(st,vec3(0)))||any(greaterThan(st,vec3(1))))vis=1.;
    bool windows=ship && k!=16 && localPos.z>28. && localPos.z<44. && col.b>col.r*3.7;
    bool canopy=(k==8 || k==9 || k==12 || windows);
    if(canopy){r=.094;m=.62;}
    vec3 specular=environment(invView*R,1.5+5.1*r);
    vec3 source=vec3(1.,.761,.51);
    float rough=max(.0031,r*r*r*r);
    float den=max(.001,nh*nh*(rough-1.)+1.);
    vec3 f0=mix(vec3(.041),base,m);
    vec3 fr=f0+(1.-f0)*schlick(dot(H,V));
    float D=rough/(3.14159*den*den);
    float spec=D*nl/(.38+3.62*nv);
    vec3 ambient=mix(vec3(.082,.143,.197),vec3(.388,.525,.743),smoothstep(-.76,.617,WN.z));
    vec3 rad=base*(ambient*.695+source*nl*vis*1.91)*(1.-m*.447);
    if(actor==6)rad+=source*pow(1.-nv,3.)*.117+base*vec3(.12,.133,.16);
    rad+=vis*fr*source*min(8.,spec*2.7);
    rad+=specular*(f0+.43*schlick(nv))*(1.-.76*r);
    if(canopy){
        vec3 coat=mix(vec3(.039,.066,.108),vec3(.633,.341,.087),smoothstep(.174,.762,1.-nv));
        if(windows)coat=vec3(.056,.133,.159);
        rad=vec3(.004,.008,.012)+specular*(coat+.098+schlick(nv)*.93);
        rad+=source*3.4*pow(max(0.,dot(R,sun)),303.);
    }
    if(k==10 || k==11)rad=base*2.03;
    if(ship){
        float waterline=.264*sin(localPos.x*.443+clock*1.8)+.221*sin(localPos.y*1.29-clock*3.3);
        if(localPos.z<waterline)discard;
        float froth=1.-smoothstep(.0,.67+.18*sin(.73*localPos.x+clock*3.),localPos.z-waterline);
        rad=mix(rad,vec3(.711,.852,.893),froth*.73);
    }
    float mist=1.-exp(-max(0.,length(v)-35.)*.000061);
    color=vec4(mix(rad,vec3(.501,.656,.801),mist),1.);
    velocity=vec4(clamp((now.xy/now.w-prior.xy/prior.w)*.208,vec2(-.063),vec2(.063)),length(v),1.);
}''')
paint=G.texture_array((4096,4096,10),3)
for i,name in enumerate(['01_Spine','02_Fairings','03_Wings','03_Wings_clear','04_Stabilizers','05_Fins','Frost','J20','Typhoon','Rafale']):
    im=Image.open((P.parents[1]/'maps' if i<6 else P.parents[1]/'Blackout/assets' if i==6 else home/'maps')/(name+'.png')).convert('RGB')
    paint.write(im.tobytes(),viewport=(0,0,i,4096,4096,1),alignment=1)
paint.build_mipmaps();paint.anisotropy=4
paint.repeat_x=paint.repeat_y=False
def texture(image):
    im=image.convert('RGB')
    g=G.texture(im.size,3,im.tobytes(),alignment=1);g.build_mipmaps();return g
decktex=texture(Image.open(P/'FlightDeck.png'))
decktex.anisotropy=8
rng=np.random.default_rng(851)
noise=texture(Image.fromarray(rng.integers(0,256,(512,512,3),dtype='uint8')))
meshes=[]
for idx,name in enumerate(assets):
    a=np.load((P.parents[1]/'Blackout/cache' if idx<2 else home/'cache' if idx<5 else P.parent/'cache' if idx in (7,9) else cache)/(name+'.npz'))
    verts=a['v']
    if 2<=idx<5:verts[verts[:,11]==7,11]=idx+11
    v=G.buffer(verts.tobytes());i=G.buffer(a['i'].tobytes())
    meshes.append((G.vertex_array(plane,[(v,'3f 3f 2f 4f 2f','pos','norm','tex','paint','params')],i),G.vertex_array(depth,[(v,'3f 44x','pos')],i)))
ms=G.framebuffer([G.renderbuffer((W,H),4,samples=4,dtype='f2'),G.renderbuffer((W,H),4,samples=4,dtype='f2')],G.depth_renderbuffer((W,H),samples=4))
texA=G.texture((W,H),4,dtype='f2');texB=G.texture((W,H),4,dtype='f2')
for t in [texA,texB]:t.repeat_x=t.repeat_y=False
fb=G.framebuffer([texA,texB])
output=G.framebuffer([G.texture((W,H),4)])
finish=G.vertex_array(final,[])
def assign(s,**kw):
    for key,val in kw.items():
        if key not in s:continue
        if isinstance(val,np.ndarray) and val.ndim==2:s[key].write(val.T.copy().astype('f').tobytes())
        else:s[key].value=val


sun=unit(np.array([-.64,.716,.417]))
right=unit(np.cross([0,0,1],sun))
lightMatrix=np.stack([right,np.cross(sun,right),-sun])
sm=np.eye(4);sm[:3,:3]=lightMatrix/211.
assign(plane,maps=2,shade=3,deck=4,noiseMap=5,atmosphereMap=6)
assign(final,imageIn=11,velocity=12)
assign(water,noiseMap=5,reflected=8,shadowMap=3,atmosphereMap=6,spectrum=7)
sea=G.vertex_array(water,[])
mirrorTex=G.texture((W//2,H//2),4,dtype='f2')
mirrorFB=G.framebuffer([mirrorTex],G.depth_renderbuffer((W//2,H//2)))
noise3d=G.texture3d((96,96,96),1,rng.integers(0,256,(96,96,96),dtype=np.uint8).tobytes())
noise3d.use(9)
atmoTex=G.texture((6144,1536),4,dtype='f2')
skyfb=G.framebuffer([atmoTex]);skyfb.use()
assign(atmosphere,vapor=9,lightDir=tuple(sun));G.vertex_array(atmosphere,[]).render(vertices=3)
atmoTex.build_mipmaps();atmoTex.repeat_y=False
waves=G.texture_array((1024,1024,4),4,dtype='f2')
for i in range(4):
    waves.write(np.load(cache/f'Spectrum{i}.npy').tobytes(),viewport=(0,0,i,1024,1024,1))
waves.build_mipmaps()
# The sun and deck share a fixed frame. Reuse the high resolution shadow map while the camera travels.
def shadeMap(shadowM,drawlist,res):
    tex=G.depth_texture((res,res));tex.compare_func='<=';tex.repeat_x=tex.repeat_y=False
    frame=G.framebuffer(depth_attachment=tex)
    frame.use();frame.clear(depth=1)
    G.enable(gl.DEPTH_TEST)
    for idx,M in drawlist:
        assign(depth,shadow=shadowM@M);meshes[idx][1].render()
    G.disable(gl.DEPTH_TEST)
    return tex
deckshade=shadeMap(sm,[(idx,motion[0,i]) for i,(idx,label) in enumerate(roles) if idx==5 or label.startswith('Parked')],8192)
localshadow={}
for idx in range(len(assets)):
    if idx in (5,9):continue
    origin=np.eye(4)
    r=[11,13,13,10,10,1,29,12,20,10,12,10,13][idx]
    origin[:3,:3]=lightMatrix@(rotation(pi)[:3,:3] if idx!=7 else np.eye(3))/r
    origin[:3,3]=-origin[:3,0]*centers[idx]
    localshadow[idx]=(origin,shadeMap(origin,[(idx,np.eye(4))],2048))
def draw(n,V,proj,mirror=False):
    G.enable(gl.DEPTH_TEST)
    prior=max(n-1,cuts[shot(n/fps)]*fps)
    assign(plane,projection=proj,sun=tuple(unit(V[:3,:3]@sun)),clock=n/fps,invView=V[:3,:3].T)
    for i,(idx,label) in enumerate(roles):
        M=motion[n,i];m=V@M
        if mirror and idx!=5:continue
        pad=35 if idx==6 else 24
        if idx!=5 and (m[2,3]>pad or abs(m[0,3])>pad-.52*m[2,3]/lenses[n] or abs(m[1,3])>pad-.306*m[2,3]/lenses[n]):continue
        if idx in localshadow and not label.startswith('Parked'):
            mat,shad=localshadow[idx];shad.use(3)
            step=.00051
        else:
            deckshade.use(3);mat=sm@M;step=.000194
        assign(plane,model=m,old=views[prior]@motion[prior,i],shadow=mat,shadowWidth=step,ship=idx==5,actor=idx)
        meshes[idx][0].render()
    G.disable(gl.DEPTH_TEST)
def render(n):
    t=n/fps;f=lenses[n];V=views[n]
    proj=np.array([[2*f,0,0,0],[0,2*f*16/9,0,0],[0,0,-1.00001,-.6],[0,0,-1,0]])
    paint.use(2);decktex.use(4);noise.use(5);atmoTex.use(6);waves.use(7)
    mirrorFB.use();mirrorFB.clear(0,0,0,0,depth=1.)
    draw(n,V@np.diag([1.,1.,-1.,1.]),proj,True)
    mirrorTex.use(8);deckshade.use(3)
    ms.use();ms.clear(depth=1)
    assign(water,eye=tuple(-V[:3,:3].T@V[:3,3]),invView=V[:3,:3].T,clock=t,sun=tuple(sun),lens=f,sunMatrix=sm,width=float(W))
    sea.render(vertices=3)
    draw(n,V,proj)
    G.copy_framebuffer(fb,ms)
    texA.build_mipmaps()
    output.use();texA.use(11);texB.use(12);assign(final,time=t,focal=f)
    finish.render(vertices=3)
    return np.frombuffer(output.read(components=3,alignment=1),np.uint8).reshape(H,W,3)[::-1]
if __name__=='__main__':
    start=time.perf_counter()
    if 'sheet' in sys.argv:
        sheet=Image.new('RGB',(1560,7*306))
        pen=ImageDraw.Draw(sheet)
        for i,t in enumerate([.9,3,6.9,7.1,10.5,12.9,13.1,15.5,17.9,18.1,20,22.9,23.1,26,29,30,31,31.9,33,36,39]):
            pic=Image.fromarray(render(int(t*fps)))
            x=(i%3)*520;y=(i//3)*306
            sheet.paste(pic.resize((518,291)),(x,y))
            pen.text((x,y+291),str(t))
            if t in (3,10.5,15.5,18.1,20,22.9,26,29,31,33,36,39):pic.save(cache/f'{t}.jpg',quality=97)
        sheet.save(cache/'frames.jpg',quality=95)
    else:
        test='sample' in sys.argv
        frames=range(17*fps,25*fps) if test else range(N)
        dest=cache/'Sample.mp4' if test else P/'Platinum.mp4' if full else cache/'Preview.mp4'
        args=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-i',str(P.parent/'Horizon.wav'),'-shortest','-c:v','libx264','-threads','16','-preset','fast' if full else 'veryfast','-crf','15','-vf','scale=out_color_matrix=bt709,format=yuv420p','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-c:a','aac','-b:a','320k','-movflags','+faststart',str(dest)]
        proc=subprocess.Popen(args,stdin=subprocess.PIPE)
        for n in frames:
            proc.stdin.write(render(n).tobytes())
            if n%480==0:print(n,round(time.perf_counter()-start,1),flush=True)
        proc.stdin.close();assert proc.wait()==0
    print('Elapsed',round(time.perf_counter()-start,2))
