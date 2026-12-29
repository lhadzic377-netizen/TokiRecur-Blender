common='''
uniform float time,bottom,power,D;
uniform vec2 center;
uniform float span;
uniform vec3 scale;
uniform sampler3D field,wind,steam;
in vec2 uv;
const vec2 right=vec2(.974087,.227104);
const vec2 fwd=vec2(-.227104,.974087);
vec2 coords(vec2 q){return (q-.5)*vec2(span,.5625*span)+center;}
float noise(vec3 p){return textureLod(wind,p/96.,0.).r-.5;}
float fb(vec3 q){
    return noise(q)*.54+noise(q*2.13)*.262+noise(q*4.37)*.128+noise(q*8.82)*.07;
}
float sq(float v){return v*v;}
float hash(vec2 p){return fract(52.982*fract(dot(p,vec2(.06711,.00584))));}
float fall(){return 1.-smoothstep(57.,177.,bottom);}
'''
fog=program(common+'''
layout(location=0) out vec4 nearSmoke;
layout(location=1) out vec4 farSmoke;
void main(){
    vec2 q=coords(uv);
    nearSmoke=vec4(0.,0.,0.,1.);farSmoke=nearSmoke;
    float t=max(0.,time-1.76);
    vec2 ray=normalize(fwd+right*q.x/D);
    float hNear=q.y-(q.y-14.6)*.14;
    vec4 fog=nearSmoke;
    if(q.y<.45 || min(q.y,hNear)>max(86.,79.*scale.z+8.) || time>13.6)return;
    float size=1.+.79*exp(-t*.319);
    float offset=hash(gl_FragCoord.xy);
    float tick=power*(1.-smoothstep(42.,147.,bottom));
    float light=power*fall();
    float extent=scale.y*76.;
    float stepLen=max(.26,extent/106.);
    float lift=max(0.,bottom-39.)*.117;
    float dd=extent/96.;
    for(int j=0;j<192;j++){
        if(j==96){nearSmoke=fog;fog=vec4(0,0,0,1);}
        if(fog.a<.011)continue;
        float dist=(float(j)-96.+offset)*dd;
        vec3 p=vec3(right*q.x*(1.+dist/D)+fwd*dist,q.y+(q.y-14.6)*dist/D);
        if(p.z<1.71)continue;
        vec3 color=vec3(0.);
        float density=0.;
        vec3 loc=p/scale;
        if(t>0. && abs(loc.x)<176. && loc.z<78.){
            vec3 dr=vec3(p.x*.61,p.y*.61,p.z-t*1.12);
            dr.x-=sign(p.x)*t*1.59;
            vec3 curl=textureLod(wind,(dr*.151+.27*noise(dr*.064))/96.,0.).rgb-.5;
            vec3 wisps=textureLod(wind,(dr*.482+curl*.761)/96.,0.).rgb-.5;
            vec3 uvw=loc+(curl*4.25+wisps*1.89)*min(1.,t*.61);
            uvw.z-=smoothstep(2.,16.,p.z)*min(7.6,lift);
            vec3 tc=(uvw+vec3(176.,61.,0.)) / vec3(360.68,136.32,77.248);
            vec4 sampleGrid=textureLod(field,tc,0.);
            if(sampleGrid.r>.004){
                float rho=sampleGrid.r*1.31*smoothstep(1.78,3.08,p.z)*smoothstep(.07,.66,t);
                float clouds=smoothstep(0.,.12,sampleGrid.r);
                float sun=sampleGrid.g/clouds;
                float ambient=sampleGrid.b/clouds;
                float heat=clamp(sampleGrid.a/clouds,0.,1.);
                float edge=smoothstep(.0,.21,sampleGrid.r);
                color=vec3(.111,.163,.277)*(.18+ambient*.887);
                color+=vec3(.621,.476,.324)*clamp(sun,0.,1.063)*(.95+.08*wisps.x);
                color+=vec3(1.,.19,.027)*pow(heat,2.67)*16.1*light;
                float rad=length(p.xy*vec2(.948,1.));
                float zone=exp(-rad*.048-abs(p.z-min(bottom-4.,23.))*.032);
                color+=vec3(1.,.292,.064)*zone*2.34*tick;
                color+=vec3(1.,.22,.04)*exp(-length(p-vec3(29.,-9.,15.))*.139)*1.62*tick;
                color+=vec3(1.,.243,.043)*exp(-length(p-vec3(-24.,-8.,14.))*.152)*1.81*tick;
                color*=.912+.139*wisps.z+.085*curl.y;
                density=.677*rho*(.975+.237*wisps.x);
            }
        }
        if(abs(p.x)<20. && abs(p.y)<12. && p.z>6. && p.z<bottom+48.){
            vec3 v=p+vec3(0.,0.,49.-bottom);
            vec3 curl=textureLod(wind,(p*.74+vec3(0.,time,-time*1.91))/96.,0.).rgb-.5;
            v+=curl*1.63;
            vec3 tc=(v-vec3(-21.,-9.,31.))/vec3(39.22,20.572,70.596);
            if(all(greaterThan(tc,vec3(0.))) && all(lessThan(tc,vec3(1.)))){
                float r=textureLod(steam,tc,0.).r*.185;
                r*=1.-smoothstep(57.,131.,bottom);
                vec3 vc=vec3(.534,.617,.719)+vec3(1.,.41,.193)*power*3.*exp(-abs(v.z-49.)*.094);
                color=(color*density+vc*r)/(density+r+.00001);
                density+=r;
            }
        }
        if(density>0.){
            float cover=1.-exp(-density*dd);
            fog.rgb+=fog.a*cover*color;
            fog.a*=1.-cover;
        }
    }
    farSmoke=fog;
}''')
picture=program(common+'''
uniform sampler2D pad,padLit,hull,hullLit,dawn,frontCloud,backCloud;
uniform vec2 pixels;
out vec4 result;
vec3 apply(vec4 fg,vec3 bg){return fg.rgb+bg*(1.-fg.a);}
vec3 flame(vec2 p){
    float d=bottom-p.y;
    float len=min(131.,22.+.623*bottom);
    float f=d/len;
    if(f<-.004||f>1.21||abs(p.x)>35.||power<.005||p.y<1.98)return vec3(0.);
    float radius=3.71+3.3*(1.-exp(-d*.048))+2.81*f+.378*sin(.421*d-6.2*time)*smoothstep(.0,.25,f);
    vec3 g=vec3(p.x*.54,(p.y-bottom+time*39.)*.137,3.78*time);
    float knots=fb(g);
    float knots2=fb(g*.437+vec3(1.213,2.81,3.29*time));
    float filament=fb(vec3(p.x*2.21,(p.y+time*66.)*.16,time*4.));
    float x=abs(p.x+knots2*(1.04+5.*f)+.072*sin(time*26.17)) / radius;
    float edge=knots*(.376+.8*f)+.213*filament;
    float a=1.-smoothstep(.33,1.02,x+edge+.53*f);
    float veil=1.-smoothstep(.5,1.651,x+edge+.256*f);
    float burst=.867+.092*sin(35.331*time+4.04*f)+.061*sin(18.865*time+f*21.);
    float flick=clamp(.91+1.15*knots+1.2*filament+.577*knots2,.076,1.7);
    float core=1.-smoothstep(.21,.979,f+.176*knots2+.14*knots);
    vec3 tint=mix(vec3(1.,.396,.134),vec3(1.,.111,.016),smoothstep(.0,.568,f));
    float jets=.84+.14*cos(p.x*4.991+knots*6.42+2.13*f)+.16*cos(p.x*7.421+f*8.71+filament*4.);
    vec3 col=tint*34.*a*core*flick*jets;
    col+=vec3(1.,.079,.008)*6.28*veil*flick*(1.-smoothstep(.091,1.10,f+.187*knots));
    col+=vec3(.621,.13,.228)*a*1.71*(1.-smoothstep(.21,1.11,f));
    col+=vec3(1.,.277,.057)*.51*exp(-1.31*x*x)*core;
    col*=smoothstep(-.004,.008,f)*power*burst;
    return col;
}
void main(){
    vec2 q=coords(uv);
    vec2 p=q;
    float d=bottom-p.y;
    vec3 blur=vec3(p.x*.226,p.y*.193+time*3.92,time*.816);
    float shimmer=power*exp(-sq(p.x/17.))*smoothstep(-9.,14.,d)*(1.-smoothstep(76.,165.,d));
    p+=vec2(noise(blur),noise(blur+32.71))*(.03+shimmer*.781);
    vec3 dir=normalize(vec3(fwd*D+right*p.x,p.y-14.6));
    vec2 skyuv=vec2(.5-atan(dir.y,dir.x)*.159155,.5-asin(dir.z)*.3183099);
    vec3 sky=textureLod(dawn,skyuv,0.).rgb*.843;
    float sh=power*fall();
    vec2 w=p;
    float bay=(1.-smoothstep(.72,1.77,p.y));
    float ripple=fb(vec3(p.x*.497,p.y*7.1,time*1.48));
    float r=fb(vec3(p.x*.146,p.y*2.+time*.84,time*.532));
    w+=bay*vec2(ripple*4.71+r*1.72,r*.618);
    vec2 padUV=vec2(.5+w.x/419.,.5-(w.y-85.4)/235.6875);
    vec4 stage=mix(texture(pad,padUV),texture(padLit,padUV),sh*(1.-.915*bay));
    stage*=1.-smoothstep(.483,.494,max(abs(padUV.x-.5),.5-padUV.y));
    stage.rgb+=vec3(1.,.278,.046)*sh*exp(-sq(p.x/42.))*.14*exp(-sq((p.y-26.)/25.))*stage.a;
    vec3 skyBack=apply(stage,sky);
    vec4 fogBack=texture(backCloud,uv);
    vec4 fogFront=texture(frontCloud,uv);
    vec3 bg=fogBack.rgb+fogBack.a*skyBack;
    vec3 fire=flame(q);
    bg=fire+bg*exp(-fire.r*.596);
    vec2 hullUV=vec2(.5+p.x/48.,.5-(p.y-bottom-60.70)/144.);
    vec4 stack=mix(texture(hull,hullUV),texture(hullLit,hullUV),power*.981);
    stack*=(1.-smoothstep(.369,.49,abs(hullUV.x-.5)))*(1.-smoothstep(.447,.49,abs(hullUV.y-.5)));
    vec3 jet=apply(stack,bg);
    vec3 c=fogFront.rgb+fogFront.a*jet;
    if(bay>0. && q.y>-12.6){
        float y=clamp(-q.y/13.,0.,1.);
        c+=bay*vec3(1.,.373,.113)*power*(.021+2.16*fall())*exp(-sq((q.x+6.5*r)/(14.+5.*y)))*max(0.,.47+ripple+.79*r);
        c*=1.+.159*ripple;
    }
    float glare=power*exp(-sq(p.x/18.)-sq((p.y-bottom+18.)/15.));
    c+=glare*vec3(.366,.072,.013);
    result=vec4(max(c,vec3(0.)),1.);
}''')
finish=program('''
uniform sampler2D imageIn;
uniform sampler3D lut;
uniform float time;
in vec2 uv;
out vec4 result;
void main(){
    vec3 color=textureLod(imageIn,uv,0.).rgb;
    vec3 glow=vec3(0.);
    for(int k=2;k<=8;k++){
        vec3 blur=textureLod(imageIn,uv,float(k)).rgb;
        glow+=max(vec3(0.),blur-vec3(1.01,.841,.66))*(.009+.002*float(k));
    }
    color+=glow*vec3(1.,.873,.617);
    color*=1.-.173*dot(uv-.5,uv-.5);
    vec3 linear=clamp((log2(color+.00390625)+8.)/16.,0.,1.);
    vec3 c=texture(lut,(linear*71.+.5)/72.).rgb;
    float grain=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))+time*.38));
    c+=.009*(grain-.5);
    result=vec4(c*smoothstep(0.,.52,time)*(1.-smoothstep(19.13,19.99,time)),1.);
}''')
