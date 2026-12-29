from staging import *
import subprocess,sys,time,json
from PIL import Image,ImageDraw
sys.path.insert(0,str(P.parent/'Blackout/py'))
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
    if(paint.w>16.5){float q=clamp((-pos.x-55.)*.2,0.,1.);p.y+=.315*sin(q*7.-clock*5.4)*q;p.z+=.133*cos(q*9.-clock*4.19)*q;}
    localPos=p.xyz;n=mat3(model)*norm;v=(model*p).xyz;
    tc=vec2(tex.x,1.-tex.y);
    st=(shadow*p).xyz*.5+.5;
    col=paint;metal=params;
    prior=projection*old*p;
    gl_Position=now=projection*vec4(v,1.);
}
''','''
in vec3 n,v,st,localPos;
in vec2 tc,metal;
in vec4 col,prior,now;
uniform sampler2DArray maps;
uniform sampler2DShadow shade;
uniform sampler2D deck;
uniform bool ship;
uniform float clock;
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
    if(k==16) {base=pow(texture(deck,vec2(tc.x,1.-tc.y)).rgb,vec3(2.2));r=.78;m=.06;}
    float nl=max(0.,dot(sun,N)),nv=max(.003,dot(N,V));
    vec3 H=normalize(sun+V);
    float nh=max(0.,dot(H,N));
    float a=max(.0035,r*r*r*r);
    float dd=nh*nh*(a-1.)+1.;
    float spec=a/(3.14159*dd*dd+.000001);
    float vis=0.;
    for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)
        vis+=texture(shade,vec3(st.xy+vec2(i,j)*.00039,st.z-.00041-.00041*(1.-nl)))/9.;
    if(any(lessThan(st,vec3(0)))||any(greaterThan(st,vec3(1))))vis=1.;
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
        vec3 view=mix(vec3(.042,.093,.161),vec3(.69,.785,.869),smoothstep(.29,.74,R.y));
        vec3 coat=mix(vec3(.09,.135,.245),vec3(.59,.285,.083),smoothstep(.25,.85,1.-nv));
        rad=vec3(.005,.009,.018)+view*(coat+.13+schlick(nv)*1.7);
        rad+=sunCol*3.5*pow(max(0.,dot(R,sun)),245.);
    }
    if(k==10 || k==11)rad=base*3.;
    rad+=boost*vec3(1.,.311,.059)*(.089+.391*max(0.,dot(N,normalize(vec3(.34,.16,.64)))));
    rad=rad/(1.+rad*.681);
    if(ship){
        float edgeHeight=.266*sin(localPos.x*.424+clock*2.)+.21*sin(localPos.y*1.17-clock*3.5);
        if(localPos.z<edgeHeight)discard;
        float seam=fract(localPos.x*.14);
        float patina=.962+.03*cos(5.*localPos.x)+.035*sin(localPos.x*.57);
        rad*=mix(1.,patina,.72*(1.-smoothstep(15.,19.,localPos.z)));
        float wash=1.-smoothstep(.0,1.01+.31*sin(.861*localPos.x+clock*3.31),localPos.z-edgeHeight);
        rad=mix(rad,vec3(.754,.883,.909),wash*.861);
    }
    vec3 c=pow(max(rad,vec3(0.)),vec3(.466));
    float haze=clamp((length(v)-93.)*.000098,.0,.158);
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
    frag=vec4(c*smoothstep(0.,.73,time)*(1.-smoothstep(40.98,42.,time)),1.);
}''')

water=shader(quad,'''
in vec2 uv;
layout(location=0) out vec4 color;
layout(location=1) out vec4 velocity;
uniform sampler2D noiseMap,reflected;
uniform sampler2DShadow shadowMap;
uniform mat4 sunMatrix,VP;
uniform float clock,lens;
uniform vec3 eye,sun;
uniform mat3 orientation;
float value(vec2 p){return textureLod(noiseMap,p/512.,0.).r;}
float grain(vec2 p){
    return .48*value(p)+.266*value(p*2.11+13.)+.141*value(p*4.26)+.074*value(p*8.75)+.039*value(p*17.7);
}
vec3 sky(vec3 ray){
    float h=max(0.,ray.z);
    vec3 c=mix(vec3(.819,.887,.956),vec3(.203,.462,.743),1.-exp(-h*4.2));
    vec2 st=vec2(atan(ray.y,ray.x)*9.,h*19.)+eye.xy*.00014+vec2(.013*clock,0.);
    vec2 opposite=vec2(atan(-ray.y,-ray.x)*9.,h*19.)+eye.xy*.00014+vec2(.013*clock,0.);
    float split=smoothstep(-.48,.48,ray.x);
    float cumulus=mix(grain(opposite+1.25*grain(opposite*.38)),grain(st+1.25*grain(st*.38)),split);
    float mass=smoothstep(.483,.642,cumulus);
    float n=mix(grain(opposite+sun.xy*.26),grain(st+sun.xy*.26),split);
    float sunward=max(0.,dot(ray,sun));
    vec3 air=mix(vec3(.618,.707,.841),vec3(1.,.982,.946),clamp(.55+(cumulus-n)*5.1+.28*sunward,0.,1.));
    c=mix(c,air,mass*smoothstep(.0,.085,h)*.71);
    c+=vec3(.101,.085,.057)*smoothstep(.46,.67,mix(grain(opposite*vec2(.45,1.58)+6.),grain(st*vec2(.45,1.58)+6.),split));
    c+=vec3(1.,.834,.595)*(.186*pow(sunward,16.)+.614*pow(sunward,132.));
    return c;
}
vec2 slope(vec2 p,float scale){
    vec2 a=p*scale;
    return textureLod(noiseMap,a/512.,0.).gb*2.-1.;
}
void main(){
    vec3 ray=normalize(orientation*vec3((uv.x-.5)/lens,(.5-uv.y)/(lens*1.77777778),-1.));
    vec3 c=sky(ray);
    if(ray.z<0.){
        float d=min(300000.,-eye.z/ray.z);
        vec2 p=eye.xy+ray.xy*d;
        vec2 sea=p+vec2(clock*8.,0.);
        vec2 drift=vec2(-clock*.52,clock*.48);
        float px=d/(lens*float(textureSize(reflected,0).x));
        float weight=1.-smoothstep(.21,2.1,px);
        float s1=sin(dot(sea,vec2(.285,-.471))+clock*1.46+7.3*grain(sea*.088));
        float s2=sin(dot(sea,vec2(.138,.217))-clock*.92+5.*grain(sea*.056));
        vec2 a=sea+drift;
        vec2 norm=slope(a,.21)*.099+slope(a*vec2(.73,1.4),.58)*.107;
        norm+=slope(sea+clock*.27,1.34)*.091+slope(sea-drift*.35,3.6)*.092*weight;
        norm+=slope(sea-drift*.14,8.74)*.061*(1.-smoothstep(.06,.52,px));
        norm+=s1*vec2(.031,-.038)+s2*vec2(.022,.027);
        float near=1.-smoothstep(80.,3230.,d);
        norm*=.54+.46*near;
        vec3 N=normalize(vec3(norm,1.));
        vec3 R=reflect(ray,N);
        float F=pow(1.-clamp(dot(-ray,N),0.,1.),4.3);
        F=mix(F,.324,smoothstep(.18,1.,px/max(-ray.z,.021))*.72);
        float depth=grain(a*.061);
        vec3 blue=mix(vec3(.022,.139,.213),vec3(.052,.317,.403),depth);
        vec3 glint=mix(vec3(.129,.309,.524),vec3(.622,.776,.913),pow(1.-max(R.z,0.),4.1));
        c=mix(blue,glint,.139+.542*F);
        c+=vec3(.066,.105,.137)*max(0.,dot(norm,vec2(.91,-.74)));
        float shine=max(0.,dot(sun,R));
        c+=vec3(1.,.91,.74)*(.16*pow(shine,39.)+1.34*pow(shine,790.));
        float cap=smoothstep(.196,.344,length(norm)+.029*s1+.017*s2);
        c+=vec3(.524,.671,.692)*cap*weight*.39;
        vec3 ds=(sunMatrix*vec4(p,0.,1.)).xyz*.5+.5;
        if(all(greaterThan(ds,vec3(.01))) && all(lessThan(ds,vec3(.99)))){
            float v=texture(shadowMap,ds-vec3(0,0,.001));
            c*=.565+.435*v;
        }
        vec2 refl=vec2(uv.x,1.-uv.y)+norm*vec2(.068,.14)*min(1.,442./d);
        vec4 hull=texture(reflected,clamp(refl,0.,1.));
        c=mix(c,hull.rgb*vec3(.54,.642,.736),hull.a*(.284+.465*F));
        float x=161.-p.x;
        float y=abs(p.y);
        float finite=smoothstep(-7.,4.,x)*(1.-smoothstep(528.,1192.,x));
        float foam=grain(p*vec2(.311,.617)+vec2(clock*2.81,.13*clock));
        float fine=grain(sea*1.874);
        float turb=(foam-.49)*6.9+(fine-.5)*2.3;
        float bow=y-.336*min(x,50.)-.057*x;
        float side=y-(19.-.038*max(0.,x-254.));
        float aft=max(x-312.,0.);
        float crest=abs(bow+turb*(1.+.018*x));
        float crest2=abs(y-x*.275+2.3*turb);
        float peak=exp(-crest/(2.69+.045*max(x,0.)))*exp(-max(x,0.)*.0087);
        float eddy=exp(-abs(side+turb)/(2.86+.023*max(x,0.)))*(1.-smoothstep(280.,438.,x));
        float churn=exp(-y*y/pow(19.+aft*.156,2.))*exp(-aft*.00328)*smoothstep(303.,327.,x);
        float breaker=max(peak,.714*exp(-crest2/2.7)*exp(-max(x,0.)*.004));
        float blend=finite*clamp(.64*eddy*smoothstep(32.,78.,x)+breaker*1.29+churn,0.,1.);
        float ribbon=exp(-abs(y-x*.24+turb*1.6)*.129)*exp(-max(x,0.)*.0042);
        c=mix(c,vec3(.084,.563,.648),clamp((blend+finite*ribbon)*.56,0.,1.));
        float froth=clamp(blend*(.64+1.97*(foam-.39)+1.776*(fine-.51)),0.,1.);
        froth+=.79*exp(-abs(bow+turb)*.487)*finite*exp(-abs(x)*.023);
        froth+=exp(-abs(y-.386*x+turb*.54)*.177)*smoothstep(-8.,7.,x)*(1.-smoothstep(18.,91.,x))*.87;
        c=mix(c,vec3(.928,.982,1.),clamp(froth,0.,1.));
        c=mix(c,vec3(.297,.474,.637),smoothstep(1260.,23100.,d)*.91);
        c=mix(c,sky(ray),smoothstep(46500.,164000.,d));
    }
    color=vec4(c,1.);
    velocity=vec4(0.);
}''')
paint=G.texture_array((4096,4096,10),3)
for i,name in enumerate(['01_Spine','02_Fairings','03_Wings','03_Wings_clear','04_Stabilizers','05_Fins','Frost','J20','Typhoon','Rafale']):
    im=Image.open((P.parent/'maps' if i<6 else P.parent/'Blackout/assets' if i==6 else home/'maps')/(name+'.png')).convert('RGB')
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
    a=np.load((P.parent/'Blackout/cache' if idx<2 else home/'cache' if idx<5 else cache)/(name+'.npz'))
    verts=a['v']
    if 2<=idx<5:verts[verts[:,11]==7,11]=idx+11
    v=G.buffer(verts.tobytes());i=G.buffer(a['i'].tobytes())
    meshes.append((G.vertex_array(plane,[(v,'3f 3f 2f 4f 2f','pos','norm','tex','paint','params')],i),G.vertex_array(depth,[(v,'3f 44x','pos')],i)))
ms=G.framebuffer([G.renderbuffer((W,H),4,samples=4),G.renderbuffer((W,H),4,samples=4,dtype='f2')],G.depth_renderbuffer((W,H),samples=4))
texA=G.texture((W,H),4);texB=G.texture((W,H),4,dtype='f2')
for t in [texA,texB]:t.repeat_x=t.repeat_y=False
fb=G.framebuffer([texA,texB])
shadow=G.depth_texture((4096,4096));shadow.compare_func='<='
shadow.repeat_x=shadow.repeat_y=False
sf=G.framebuffer(depth_attachment=shadow)
output=G.framebuffer([G.texture((W,H),4)])
finish=G.vertex_array(final,[])
def assign(s,**kw):
    for key,val in kw.items():
        if key not in s:continue
        if isinstance(val,np.ndarray) and val.ndim==2:s[key].write(val.T.copy().astype('f').tobytes())
        else:s[key].value=val

assign(plane,maps=2,shade=3,deck=4)
assign(final,imageIn=6,velocity=7)
assign(water,noiseMap=5,reflected=8,shadowMap=3)
sea=G.vertex_array(water,[])
mirrorTex=G.texture((W//2,H//2),4)
mirrorFB=G.framebuffer([mirrorTex],G.depth_renderbuffer((W//2,H//2)))
sun=unit(np.array([.649,.665,.586]))
right=unit(np.cross([0,0,1],sun))
sm=np.eye(4);sm[:3,:3]=np.stack([right,np.cross(sun,right),-sun])/211.
def draw(n,viewmat,proj,mirror=False):
    G.enable(gl.DEPTH_TEST)
    a=shot(n/fps)
    prior=max(n-1,cuts[a]*fps)
    for i,(idx,_) in enumerate(roles):
        if mirror and idx!=5 and i<17:continue
        M=motion[n,i]
        m=viewmat@M
        if idx!=5 and (m[2,3]>12 or abs(m[0,3])>20-.52*m[2,3]/lenses[n] or abs(m[1,3])>20-.306*m[2,3]/lenses[n]):continue
        assign(plane,model=m,old=views[prior]@motion[prior,i],projection=proj,shadow=sm@M,sun=tuple(unit(viewmat[:3,:3]@sun)),warmth=.148,clock=n/fps,ship=idx==5)
        meshes[idx][0].render()
    G.disable(gl.DEPTH_TEST)
def render(n):
    t=n/fps;f=lenses[n];V=views[n]
    proj=np.array([[2*f,0,0,0],[0,2*f*16/9,0,0],[0,0,-1.00001,-.6],[0,0,-1,0]])
    paint.use(2);decktex.use(4);noise.use(5)
    sf.use();sf.clear(depth=1)
    G.enable(gl.DEPTH_TEST)
    for i,(idx,_) in enumerate(roles):
        m=motion[n,i]
        if abs(m[0,3])>213:continue
        assign(depth,shadow=sm@m);meshes[idx][1].render()
    shadow.use(3)
    mirrorFB.use();mirrorFB.clear(0,0,0,0,depth=1.)
    draw(n,V@np.diag([1.,1.,-1.,1.]),proj,True)
    mirrorTex.use(8)
    ms.use();ms.clear(depth=1)
    assign(water,eye=tuple(-V[:3,:3].T@V[:3,3]),orientation=V[:3,:3].T,clock=t,sun=tuple(sun),lens=f,sunMatrix=sm)
    sea.render(vertices=3)
    draw(n,V,proj)
    G.copy_framebuffer(fb,ms)
    output.use();texA.use(6);texB.use(7);assign(final,time=t)
    finish.render(vertices=3)
    return np.frombuffer(output.read(components=3,alignment=1),np.uint8).reshape(H,W,3)[::-1]
if __name__=='__main__':
    start=time.perf_counter()
    if 'sheet' in sys.argv:
        sheet=Image.new('RGB',(1560,7*306))
        pen=ImageDraw.Draw(sheet)
        for i,t in enumerate([.7,4,7.9,8.1,11.5,14.98,15.1,18,21.9,22.05,25,27,29,31,32.98,33.1,36,37.9,38.1,40,41.88]):
            pic=Image.fromarray(render(int(t*fps)))
            x=(i%3)*520;y=(i//3)*306
            sheet.paste(pic.resize((518,291)),(x,y))
            pen.text((x,y+291),str(t))
            if t in (4,11.5,18,29,31,36,40):pic.save(cache/f'{t}.jpg',quality=97)
        sheet.save(cache/'frames.jpg',quality=95)
    else:
        test='sample' in sys.argv
        frames=range(26*fps,32*fps) if test else range(N)
        dest=cache/'Sample.mp4' if test else P/'Horizon.mp4' if full else cache/'Preview.mp4'
        args=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-i',str(P/'Horizon.wav'),'-shortest','-c:v','libx264','-threads','16','-preset','fast' if full else 'veryfast','-crf','16','-vf','scale=out_color_matrix=bt709,format=yuv420p','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-c:a','aac','-b:a','320k','-movflags','+faststart',str(dest)]
        proc=subprocess.Popen(args,stdin=subprocess.PIPE)
        for n in frames:
            proc.stdin.write(render(n).tobytes())
            if n%480==0:print(n,round(time.perf_counter()-start,1),flush=True)
        proc.stdin.close();assert proc.wait()==0
    print('Elapsed',round(time.perf_counter()-start,2))
