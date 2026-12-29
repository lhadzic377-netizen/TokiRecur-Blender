atmosphere=shader(quad,'''
in vec2 uv;
out vec4 skyColor;
uniform sampler3D vapor;
uniform vec3 lightDir;
float cell(vec3 p){return textureLod(vapor,p/96.,0.).r;}
float cloud(vec3 p){
    vec3 q=p*vec3(.715,.715,1.05);
    float body=.58*cell(q)+.259*cell(2.12*q)+.108*cell(4.47*q)+.053*cell(q*9.23);
    float height=smoothstep(.0,.19,p.z)*(1.-smoothstep(.24,1.5,p.z));
    return max(0.,body+.214*height-.817)*height;
}
void main(){
    float phi=(uv.x-.5)*6.283185;
    float h=(1.-uv.y);h=h*h*1.570796;
    vec3 ray=vec3(cos(phi)*cos(h),sin(phi)*cos(h),sin(h));
    float mu=max(0.,dot(ray,lightDir));
    vec3 horizon=mix(vec3(.536,.663,.797),vec3(1.11,.702,.403),pow(mu,4.));
    vec3 blue=mix(horizon,vec3(.039,.165,.39),1.-exp(-ray.z*8.63));
    blue+=vec3(1.,.733,.439)*(.36*pow(mu,16.)+1.31*pow(mu,268.)+8.36*pow(mu,6900.));
    float start=1.11/max(ray.z,.016);
    float ds=min(27.,1.52/max(.016,ray.z))/74.;
    float jitter=fract(dot(gl_FragCoord.xy,vec2(.5417,.3861)));
    vec3 fog=vec3(0.);float pass=1.;
    for(int i=0;i<74;i++){
        vec3 p=ray*(start+ds*(float(i)+jitter))-vec3(0.,0.,1.11);
        float d=cloud(p);
        if(d<.001)continue;
        d=max(.0,d+.057*(cell(p*18.)-.5)+.026*(cell(p*41.)-.5));
        float shade=exp(-6.73*cloud(p+.16*lightDir)-7.1*cloud(p+.435*lightDir)-4.68*cloud(p+.83*lightDir));
        vec3 col=vec3(.283,.384,.513)*(.723+.283*p.z)+vec3(1.21,.973,.681)*shade*(.694+.377*mu);
        float a=1.-exp(-17.51*d*ds);
        fog+=pass*a*col;pass*=1.-a;
        if(pass<.015)break;
    }
    vec3 upper=ray*3.7/max(.02,ray.z);
    float vaporLayer=.53*cell(upper*vec3(.62,3.17,1.))+.34*cell(upper*vec3(1.4,6.46,1.))+.13*cell(upper*11.);
    blue+=vec3(.253,.24,.20)*smoothstep(.46,.764,vaporLayer)*smoothstep(.0,.16,ray.z);
    skyColor=vec4(mix(blue,blue*pass+fog,smoothstep(.014,.18,ray.z)*.89),1.);
}''')
environmentCode='''
uniform sampler2D atmosphereMap;
uniform float clock;
uniform mat3 invView;
vec3 environment(vec3 d,float lod){
    vec2 st=vec2(.5+atan(d.y,d.x)*.15915494+.00005*clock,sqrt(max(0.,asin(clamp(d.z,.0,.999999))*.63661977)));
    vec3 c=textureLod(atmosphereMap,st,max(.611,lod)).rgb;
    return mix(vec3(.017,.069,.113),c,smoothstep(-.136,.022,d.z));
}
'''
water=shader(quad,environmentCode+'''
in vec2 uv;
layout(location=0) out vec4 color;
layout(location=1) out vec4 velocity;
uniform sampler2D noiseMap,reflected;
uniform sampler2DShadow shadowMap;
uniform sampler2DArray spectrum;
uniform mat4 sunMatrix;
uniform float lens,width;
uniform vec3 eye,sun;
float cell(vec2 x){return texture(noiseMap,x/512.).r;}
float noise(vec2 x){
    return .475*cell(x)+.27*cell(2.18*x)+.144*cell(4.32*x)+.073*cell(8.81*x)+.038*cell(18.5*x);
}
vec4 wave(vec2 p,float level,float scale,vec2 drift,float lod){
    return (textureLod(spectrum,vec3((p+clock*drift)/scale,level),max(.0,lod)).rgba-.5)*9.174;
}
void main(){
    vec3 ray=normalize(invView*vec3((uv.x-.5)/lens,(.5-uv.y)/(lens*1.77777778),-1.));
    vec3 c=environment(ray,0.);
    float d=0.;
    if(ray.z<0.){
        float rz=max(-ray.z,.001);
        d=min(80000.,eye.z/rz);
        vec2 adv=vec2((clock-21.)*8.,0.);
        vec2 p=eye.xy+ray.xy*d;
        float footprint=d/(lens*width)*inversesqrt(rz);
        float lod=log2(max(.003,footprint*1024.));
        vec4 A=wave(p+adv,0.,327.,vec2(-4.75,-3.1),lod-8.35);
        vec4 B=wave(p+adv,1.,97.,vec2(-2.96,-1.39),lod-6.59);
        float elevation=.325*A.x+.106*B.x;
        p-=ray.xy*elevation/rz*(1.-smoothstep(450.,1760.,d));
        vec2 st=p+adv;
        vec4 C=wave(st,2.,26.,vec2(-1.3,-.76),lod-4.7);
        vec4 D=wave(st,3.,8.,vec2(-.61,-.321),lod-3.04);
        vec2 grad=.066*A.yz+.067*B.yz+.068*C.yz+.053*D.yz;
        grad+=.051*(textureLod(noiseMap,(st*8.32+clock*1.36)/512.,max(0.,lod-6.95)).gb-.5);
        float px=clamp(1.-smoothstep(.23,3.5,footprint),.0,1.);
        vec3 N=normalize(vec3(-grad,1.));
        vec3 R=reflect(ray,N);
        float nl=max(0.,dot(N,sun)),nv=clamp(dot(N,-ray),0.,1.);
        float F=.018+.325*pow(1.-max(nv,.083),4.6);
        vec3 body=vec3(.004,.038,.079)*(.48+.82*nl);
        body+=vec3(.003,.027,.033)*smoothstep(-.45,2.3,A.x+B.x*.51);
        vec3 refl=environment(R,3.71+(1.-px)*2.);
        refl=mix(vec3(.091,.186,.336),refl, .24+.49*smoothstep(.03,.65,rz));
        c=mix(body,refl,F*.624);
        float r=.043+.067*(1.-px);
        float ds=max(.0,dot(R,sun));
        float lobe=r*r/((1.-ds+r*r)*(1.-ds+r*r));
        c+=vec3(1.,.792,.481)*(.57*lobe*F+.093*pow(ds,26.));
        vec3 shadow=(sunMatrix*vec4(p,0.,1.)).xyz*.5+.5;
        if(all(greaterThan(shadow,vec3(.002))) && all(lessThan(shadow,vec3(.998)))){
            c*=.468+.532*texture(shadowMap,shadow-vec3(0.,0.,.00093));
        }
        vec2 ruv=vec2(uv.x,1.-uv.y)+grad*vec2(.095,.196)*min(1.,419./d);
        vec4 hull=texture(reflected,clamp(ruv,0.,1.));
        c=mix(c,hull.rgb*vec3(.586,.713,.807),hull.a*(.222+.562*F));
        float peak=.546*A.w+.447*B.w+.318*C.w+.183*D.w;
        float wind=smoothstep(1.685,2.66,peak)*px;
        float x=161.-p.x,y=abs(p.y);
        float ahead=smoothstep(-7.,6.,x);
        float foam=noise(p*vec2(.41,.76)+vec2(3.87*clock,0.));
        float fine=noise(st*2.3+clock*.283);
        float turb=(foam-.5)*7.4+(fine-.5)*2.95+elevation*2.52;
        float bow=y-.337*min(x,49.)-.053*x;
        float flare=abs(bow+turb*(.851+.006*max(x,0.)));
        float ridge=exp(-flare/(1.815+.018*max(x,0.)))*exp(-max(x,0.)*.0094);
        float gap=y-19.+.038*max(x-253.,0.);
        float slip=exp(-abs(gap+turb)*.177)*smoothstep(24.,69.,x)*(1.-smoothstep(293.,428.,x));
        float aft=max(0.,x-309.);
        float swirl=exp(-pow(y/(18.2+aft*.117),2.))*exp(-aft*.0041)*smoothstep(301.,332.,x);
        float ribbon=exp(-abs(y-x*.23+turb*1.883)*.082)*exp(-max(x,0.)*.0035);
        float bowWave=exp(-abs(y-.41*x+turb*.51)*.244)*(1.-smoothstep(14.,72.,x));
        float eddies=clamp((.86*slip+ridge*1.36+swirl+.43*ribbon+bowWave)*ahead,0.,1.);
        float detail=.418*foam+.363*fine+.143*noise(st*.274)+.076*cell(st*4.);
        float froth=clamp(eddies*(.32+5.04*(detail-.465))+bowWave*ahead+wind*.41,0.,1.);
        froth*=.769+.227*cos(peak*2.11+foam*5.69);
        c=mix(c,vec3(.019,.234,.301),eddies*.683);
        c=mix(c,vec3(.861,.941,.961)*(.717+.47*nl),froth);
        c=mix(c,vec3(.128,.217,.311),smoothstep(2250.,19500.,d)*.849);
        c=mix(c,environment(ray,2.),smoothstep(20300.,65000.,d));
    }
    vec2 drift=vec2(.0);
    if(ray.z<-.034){
        vec3 local=transpose(invView)*ray;
        vec3 displacement=transpose(invView)*vec3(1.,0.,0.);
        drift=(local.xy/-local.z-(local.xy*d+displacement.xy*.73)/(-local.z*d-displacement.z*.73))*vec2(lens,lens*1.77778);
        drift*=smoothstep(12.98,13.05,clock)*(1.-smoothstep(37.91,38.,clock))*(1.-smoothstep(22.94,23.,clock)+smoothstep(32.,32.06,clock));
    }
    color=vec4(c,1.);velocity=vec4(drift,.0,.0);
}''')
final=shader(quad,'''
in vec2 uv;
out vec4 frag;
uniform sampler2D imageIn,velocity;
uniform float time,focal;
const float tau=6.2831853;
vec3 film(vec3 c){
    c*=1.09;
    return clamp((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14),.0,1.);
}
void main(){
    vec2 p=vec2(uv.x,1.-uv.y);
    vec4 flow=texture(velocity,p);
    vec2 stepUV=1./vec2(textureSize(imageIn,0));
    vec3 c=texture(imageIn,p).rgb;
    float d=flow.z;
    if(d>0.){
        float occ=0.;
        float r=clamp(.95*focal*float(textureSize(imageIn,0).x)/d,3.,44.);
        for(int i=0;i<16;i++){
            float a=float(i)*2.39996;
            vec2 q=vec2(cos(a),sin(a))*stepUV*r*(float(i)+1.)/16.;
            float s=texture(velocity,p+q).z;
            float gap=d-s;
            occ+=smoothstep(.061,.698,gap)*(1.-smoothstep(1.38,6.5,gap));
        }
        c*=max(.45,1.-.044*occ);
    }
    vec2 move=flow.xy;
    if(length(move)>.00049){
        vec3 s=vec3(0.);
        for(int j=0;j<13;j++)s+=texture(imageIn,p+move*(float(j)/12.-.5)).rgb;
        c=mix(c,s/13.,.76);
    }
    vec3 haze=textureLod(imageIn,p,4.).rgb;
    vec3 bloom=max(vec3(0.),haze-.67)*.22+max(vec3(0.),textureLod(imageIn,p,6.).rgb-.637)*.166;
    c=film(c*(1.-.406*dot(uv-.5,uv-.5))+bloom);
    float lum=dot(c,vec3(.2126,.7152,.0722));
    c=mix(vec3(lum),c,1.094);
    c=c*vec3(1.015,1.,.976)+vec3(.003,.009,.019)*(1.-lum);
    c=pow(max(vec3(.0),c),vec3(.45455));
    c+=.012*(fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))+time*.34529))-.5);
    frag=vec4(c*smoothstep(0.,.753,time)*(1.-smoothstep(40.836,42.,time)),1.);
}''')
