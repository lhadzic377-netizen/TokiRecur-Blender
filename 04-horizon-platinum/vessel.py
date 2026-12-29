from pathlib import Path
import numpy as np, random
from math import sin,cos,pi,sqrt,radians
from PIL import Image,ImageDraw,ImageFont,ImageFilter
P=Path(__file__).parent
cache=P/'cache'
random.seed(78)
rng=np.random.default_rng(78)
# Decorative exterior geometry, grouped by finish and assembly.
parts={};group='Hull'
def unit(v):return v/np.linalg.norm(v)
def rgb(s):return (np.array(list(bytes.fromhex(s)))/255.)**2.18
hull='a5acb1';steel='899499';light='c2c7c6';white='e5e4da';edge='666f76';black='212935'
deck='444951';blue='273f53';ochre='eab34a';red='c3392c';rubber='151d22'
def mesh(v,f,c,smooth=False,key=0,uv=None):
    V=np.array(v,float).reshape(-1,3)
    F=np.asarray(f,'i').reshape(-1,3)
    A,B,C=V[F].transpose(1,0,2)
    normals=np.cross(B-A,C-A)
    normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-12)
    if uv is None:uv=np.zeros((len(V),2))
    if smooth:
        n=np.zeros_like(V)
        for col in F.T:np.add.at(n,col,normals)
        n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
    else:
        n=np.repeat(normals,3,axis=0);V=V[F.ravel()];uv=np.asarray(uv)[F.ravel()]
        F=np.arange(len(V)).reshape(-1,3)
    param=[*rgb(c),key,.24,.46]
    data=np.column_stack([V,n,uv,np.broadcast_to(param,(len(V),6))]).astype('f')
    parts.setdefault((group,c,key),[]).append((data,F))
def save(name):
    verts=[];inds=[];marks=[];start=0;count=0
    for (tag,c,key),batches in parts.items():
        for v,f in batches:
            verts.append(v);inds.append(f+count);count+=len(v)
        marks.append([tag,c,int(key),start,count])
        start=count
    import json
    np.savez(cache/(name+'.npz'),v=np.concatenate(verts),i=np.concatenate(inds).astype('i'))
    (cache/(name+'.json')).write_text(json.dumps(marks))
    print(name,count,sum(map(len,inds)),len(marks),flush=True)
    parts.clear()
def wrap(rows,c,smooth=False,key=0):
    a=np.array(rows);n,k=a.shape[:2]
    u=np.arange((n-1)*k);v=u+1-(u%k==k-1)*k
    f=np.vstack([np.stack([u,v,v+k],1),np.stack([u,v+k,u+k],1)])
    for s in [0,1]:
        b=np.arange(1,k-1)
        j=np.stack([b*0,b,b+1],1)
        f=np.vstack((f,j+(n-1)*k if s else j[:,::-1]))
    mesh(a,f,c,smooth,key)
def rect(x,y,z,l,w,cut=0):
    a=l/2;b=w/2;k=min(cut,a*.8,b*.8)
    return [(x+dx,y+dy,z) for dx,dy in ([(-a,-b),(a,-b),(a,b),(-a,b)] if not k else [(-a+k,-b),(a-k,-b),(a,-b+k),(a,b-k),(a-k,b),(-a+k,b),(-a,b-k),(-a,-b+k)])]
def box(x,y,z,l,w,h,c=hull,k=0):wrap([rect(x,y,z-h/2,l,w,k),rect(x,y,z+h/2,l,w,k)],c)
def line(a,b,r,c=steel,k=7,r2=None):
    a,b=map(lambda v:np.array(v,float),(a,b));z=unit(b-a)
    x=unit(np.cross([0,1,0] if abs(z[2])>.75 else [0,0,1],z));y=np.cross(z,x)
    ang=np.arange(k)*2*pi/k;v=np.outer(np.cos(ang),x)+np.outer(np.sin(ang),y)
    wrap([a+r*v,b+(r if r2 is None else r2)*v],c,True)
def pole(x,y,z,h,r,c=light,k=14,r2=None):line((x,y,z),(x,y,z+h),r,c,k,r2)
def ball(x,y,z,a,b,h,c=white,k=20):
    ang=np.arange(k)*2*pi/k
    wrap([np.stack([x+a*cos(t)*np.cos(ang),y+b*cos(t)*np.sin(ang),np.full(k,z+h*sin(t))],1) for t in np.linspace(-1.54,1.54,13)],c,True)
def rail(a,b,h=.92):
    a,b=np.array(a),np.array(b)
    for z in (.44*h,h):line(a+[0,0,z],b+[0,0,z],.037,light,5)
    for x,y,z in np.linspace(a,b,1+max(1,int(np.linalg.norm(a-b)/2.64))):pole(x,y,z,h,.043,steel,5)
def railbox(x,y,z,l,w):
    q=rect(x,y,z,l,w)
    for a,b in zip(q,q[1:]+q[:1]):rail(a,b)
def glyph(text,at,size,axis,c):
    # Block numerals are actual raised shapes on the island.
    for i,d in enumerate(text):
        bits={'7':[0,1,2],'8':range(7)}[d]
        for j in bits:
            u,v,w,h=[(0,.46,.53,.083),(.239,.24,.078,.43),(.239,-.24,.078,.43),(0,-.46,.53,.083),(-.239,-.24,.078,.43),(-.239,.24,.078,.43),(0,0,.53,.077)][j]
            u+=(i-.5)*.63
            x,y,z=at
            if axis==0:box(x,y+u*size,z+v*size,.09,w*size,h*size,c)
            else:box(x+u*size,y,z+v*size,w*size,.09,h*size,c)
outline=[(-163,-27),(-131,-29),(-116,-37),(-57,-37),(-44,-35),(20,-35),(51,-28),(109,-26),(144,-23),(163,-19),(163,19),(128,23),(76,25),(54,40),(42,42),(9,42),(-2,38),(-68,38),(-119,33),(-163,29)]
def texture():
    N=8192;im=Image.new('RGB',(N,N//4),'#46494e');d=ImageDraw.Draw(im)
    def xy(x,y):return round((x+164)*N/328),round((43-y)*N/344)
    def path(coords,col,w):d.line([xy(*a) for a in coords],fill=col,width=max(1,int(w*N/328)),joint='curve')
    def stripe(a,b,col,w):path([a,b],col,w)
    def square(x,y,l,w,col):
        d.rectangle((*xy(x-l/2,y+w/2),*xy(x+l/2,y-w/2)),col)
    for x in range(-162,164,6):
        for y in range(-41,43,4):
            a=random.randint(65,73);square(x,y,5.982,3.972,(a,a+3,a+7))
    for x in np.arange(-163,164,2.42):
        for y in np.arange(-42,42,2.52):
            a,b=xy(x,y);d.ellipse((a-2,b-2,a+2,b+2),'#24292e')
    for s in (-1,1):
        for y in [10.1,10.73]:
            stripe((33,s*y),(131,s*y),'#d3d3c8',.137)
        for y in [5.03,5.68]:
            stripe((37,s*y),(136,s*y),'#21252a',.197)
            stripe((37,s*y+.17),(136,s*y+.17),'#a6a49b',.087)
        for x in range(42,135,6):stripe((x,5.34*s),(x+3.3,5.34*s),'#d6b955',.133)
    def paint(a,b,y,c,w):stripe((a,10+.129*a+y),(b,10+.129*b+y),c,w)
    for y in [-11.,11.]:
        paint(-159,62,y,'#28292b',1.38)
        paint(-159,62,y,'#d2cfc3',.724)
        paint(-151,53,y+np.sign(y)*.821,'#d9b644',.151)
    for x in np.arange(-157,54,8.23):
        paint(x,x+4.06,0,'#e5e2d6',.416)
        paint(x,x+7,.41,'#bfa350',.111)
    for x in (-145,-116,-83,-58,-32,-4,21,48):
        for y in (-10,10):paint(x,x+3,y,'#eeeae0',.41)
    for x in [-119,-105,-90,-77]:
        stripe((x,-15),(x-2.51,13),'#20242a',.171)
        stripe((x+.2,-15),(x-2.31,13),'#767a7b',.087)
    for x,y in [(29,-25),(-86,-26),(-41,29)]:
        for w,col in [(1.7,'#202429'),(.36,'#d4d3c6')]:
            path([(x-10,y-7),(x+10,y-7),(x+10,y+7),(x-10,y+7),(x-10,y-7)],col,w)
    for y in [-16,16]:
        stripe((67,y),(155,y),'#a3a297',.151)
    for k in range(126):
        y=np.clip(random.gauss(.0,2.18),-7.8,7.8)
        x=random.uniform(-154,-94)
        paint(x,x+random.uniform(8,54),y,'#303235',random.uniform(.06,.192))
    for w,col in [(.67,'#252829'),(.28,'#d2cec4')]:path([(x*.988,y*.965) for x,y in outline+[outline[0]]],col,w)
    mask=Image.new('L',(950,960))
    f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf',646)
    ImageDraw.Draw(mask).text((475,466),'78',font=f,anchor='mm',fill=255)
    mask=mask.rotate(-90).resize((449,572))
    a,b=xy(148.9,0);im.paste((191,194,189),(a-224,b-286),mask)
    arr=np.asarray(im,dtype='f')
    for w,h,r in [(24,14,3),(114,41,2.3),(48,920,1.42),(N,N//4,3.1)]:
        arr+=np.asarray(Image.fromarray(rng.normal(size=(h,w)).astype('f')).resize(im.size,Image.Resampling.BICUBIC))[:,:,None]*r
    Image.fromarray(np.clip(arr,0,255).astype('uint8')).save(P/'FlightDeck.png',compress_level=2)
def carrier():
    global group
    group='Hull'
    knots=np.array([[-161,13,16,20],[-137,17,21,25],[-97,19,23,27],[-32,19.5,24,29],[30,19.2,23,28],[79,17.5,21,24],[112,12,17,22],[139,6.9,11.4,19],[154,2.35,7,16.5],[160,.48,2,14.3],[162,.02,.23,10.3]])
    from scipy.interpolate import PchipInterpolator
    x=np.linspace(-161,162,170)
    a,b,c=PchipInterpolator(knots[:,0],knots[:,1:],axis=0)(x).T
    def row(z,width,nose=0):
        xx=x+np.minimum(1,np.maximum(0,(x-105)/57))**2*nose
        return np.r_[np.c_[xx,-width,x*0+z],np.c_[xx[::-1],width[::-1],x*0+z]]
    wrap([row(-7,a*.736,-7),row(-.46,a,-3.6),row(1.16,a+.18,-2.6)],rubber)
    wrap([row(1.12,a+.185,-2.61),row(4.05,a*.55+b*.45,-1.74),row(10.9,b,-.916),row(16.87,c,-.06),row(18.47,c+.1)],hull,True)
    for side in (-1,1):
        for i in range(33):
            x0=-144+8*i
            y=side*(np.interp(x0,x,b)+.12)
            line((x0,y,11),(x0+6.7,y,11),.045,edge)
        for j in (-123,-65,-15,37,85):
            y=side*np.interp(j,x,b)
            box(j,y,11.34,8.4,.85,2.12,edge)
            for i in range(5):box(j-3+i*1.48,y+side*.473,11.46,1.16,.06,1.42,black)
        for xx in [146,149,152]:
            y=side*(np.interp(xx,x,b)*.7+np.interp(xx,x,c)*.3)
            ball(xx,y,12.65,.66,.414,.61,edge)
    group='Flight deck'
    # A triangulated top retains the asymmetric outline without filling the side cut-ins.
    top=np.array([[x,y,19.] for x,y in outline])
    bottom=top-[0,0,1.13]
    for i in range(len(top)):
        j=(i+1)%len(top)
        mesh([bottom[i],bottom[j],top[j],top[i]],[[0,1,2],[0,2,3]],steel)
    v=np.vstack([top,[0,0,19]])
    uv=np.c_[(v[:,0]+164)/328,(v[:,1]+43)/86]
    faces=[[len(top),i,(i+1)%len(top)] for i in range(len(top))]
    mesh(v,faces,deck,key=16,uv=uv)
    mesh(v-[0,0,1.11],np.array(faces)[:,::-1],edge)
    group='Galleries'
    for i,(a0,b0) in enumerate(zip(top,np.roll(top,-1,axis=0))):
        dv=b0-a0
        outward=unit([dv[1],-dv[0],0])
        a1=a0+1.18*outward-[0,0,1.27];b1=b0+1.18*outward-[0,0,1.27]
        line(a1,b1,.18,hull);rail(a1,b1,.866)
        count=max(2,int(np.linalg.norm(dv)/2.9))
        for j in range(count):
            p=a1+(b1-a1)*(j/count)
            line(p,p-1.41*outward-[0,0,.674],.079,steel)
            line(p,p-1.31*outward,.092,edge)
            if j%3==0:ball(*list(p+[0,0,.16]),.181,.18,.142,white,8)
    for sign in (-1,1):
        for j,width,length in [(-143,31,19),(-99,34,16),(-55,35,22),(9,33,23),(49,29,21),(105,25,27),(139,22,19)]:
            if sign>0 and j in (49,9):width=39
            if sign<0 and j==49:width=28
            y=sign*width
            q=rect(j,sign*(width-5),16.61,length,13,1.43)
            root=rect(j-1,sign*(np.interp(j,x,b)-2),8.23,length*.41,5.5,1.04)
            wrap([root,q,[(a,b,c+.48) for a,b,c in q]],light)
            box(j,y,17.156,length*.85,2.21,.18,edge)
            rail((j-length*.44,y+sign*1.39,17.27),(j+length*.44,y+sign*1.39,17.27))
            for i in range(4):
                xx=j-3.4+i*2.1
                line((xx-.865,y+sign*.65,17.62),(xx+.865,y+sign*.65,17.62),.336,light,10)
                for dx in [-.53,.53]:box(xx+dx,y+sign*.65,17.62,.069,.746,.736,steel)
        for xx in (-144,-83,-31,58,122,154):
            y=sign*(np.interp(xx,x,c)+1)
            pole(xx,y,17.9,5.7,.086,steel,7,.042)
            line((xx,y,18.46),(xx+1.01,y,21.264),.046,steel)
    group='Island'
    X,Y=-54,-25
    def deckhouse(z,h,l,w,dx=0,dy=0,c=hull,cut=1.2):
        box(X+dx,Y+dy,z+h*.5,l,w,h,c,cut)
    deckhouse(19,10,25,11,0,0,steel,1.8)
    deckhouse(22.63,5,17,2.8,-1,5.1,hull)
    for z,h,l,w,dx in [(28.5,5.32,24.7,12.26,-.25),(33.96,4.66,26.62,13.9,.96),(38.67,4.79,21.64,12.93,.62)]:
        deckhouse(z,.401,l+1.28,w+1.24,dx,0,light)
        deckhouse(z+.4,h-1.78,l-1,w-.704,dx)
        wrap([rect(X+dx,Y,z+h-1.52,l-1,w-.61,1.42),rect(X+dx,Y,z+h-.338,l,w,1.45)],blue)
        deckhouse(z+h-.38,.427,l+.452,w+.587,dx,0,light)
        for side in [-1,1]:
            for xx in np.linspace(-l/2+1.68,l/2-1.68,17):
                line((X+dx+xx,Y+side*(w*.5-.388),z+h-1.59),(X+dx+xx,Y+side*w*.5,z+h-.299),.079,light,5)
            for yy in np.linspace(-w/2+1.52,w/2-1.52,9):
                line((X+dx+side*(l*.5-.54),Y+yy,z+h-1.59),(X+dx+side*l*.5,Y+yy,z+h-.31),.073,light,5)
            for y in (-.51,.51):
                box(X+dx+side*(l*.5-.437),Y+y*w,z+h-.71,.21,.43,.366,black)
        railbox(X+dx,Y,z+.635,l+1.05,w+1)
    deckhouse(43.3,4.41,11.774,9.61,-.67,0,hull)
    for xx in np.arange(-63,-44,2.26):
        box(xx,-19.111,23.17,.69,.247,1.44,edge)
        box(xx,-19.081,25.06,1.39,.24,.336,blue)
    glyph('78',(-41.427,-25,24.31),6.51,0,black)
    glyph('78',(-41.354,-25,24.391),6.19,0,white)
    glyph('78',(-55,-30.67,24.29),6.41,1,white)
    for ss in [-1,1]:
        yy=Y+ss*5.611
        for xx in (-64.4,-62.8,-47.93,-45.97,-43.88):
            box(xx,yy,24.1,.118,.29,8.1,light)
            for z in [21.1,23.3,25.6]:box(xx,yy+ss*.14,z,.276,.17,.172,edge)
        for xx in (-61.2,-46.9):
            box(xx,yy,20.26,1.237,.281,2.419,edge,.13)
            box(xx,yy+ss*.16,20.38,.948,.094,2.1,steel)
            ball(xx,yy+ss*.236,20.764,.213,.062,.23,blue)
        for z in (28.18,33.69,38.56,43.34):
            for x0 in np.arange(-63,-43,1.687):
                line((x0,yy,z-.818),(x0,yy+ss*1.317,z),.083,steel)
    for x0 in [-63.3,-59,-51.6,-46.2]:
        box(x0,-32.013,29.278,1.013,.61,.671,edge,.06)
    for x0 in [-45.14,-42.78]:
        pole(x0,-30.13,19.2,8.86,.064,edge)
        pole(x0+.53,-30.13,19.2,8.86,.064,edge)
        for z in np.arange(19.27,28,.36):line((x0,-30.13,z),(x0+.53,-30.13,z),.042,light)
    for z in [31.04,36.99,41.77]:
        for n in range(13):box(-63+n*1.42,-31.21,z-.56,.44,.22,.1,light)
    for z,r,h in [(47.66,3.14,8.27),(55.92,1.871,10.21),(66,1.14,7.16),(73.16,.23,5.04)]:
        pole(X-1,Y,z,h,r,hull,10,r*.627)
    for z,w,l in [(47.69,12,15),(52.043,14,10),(56.1,16,9),(61.77,13.9,5.7),(66.14,8.48,4.91),(70.22,7.95,3.166)]:
        deckhouse(z,.26,l,w,-1,0,steel,.42)
        railbox(X-1,Y,z+.141,l-.02,w-.01)
        for side in [-1,1]:
            line((X-1,Y,z-3.17),(X-1,Y+side*.44*w,z-.16),.111,steel)
            pole(X-1,Y+side*.395*w,z,1.32,.072,edge,6)
            ball(X-1,Y+side*.395*w,z+1.35,.368,.367,.416,white)
    for dx,dy,z,r in [(-8,2.5,43.6,1.93),(7.78,-3.12,43.56,1.496),(6.66,3.2,43.56,1.41),(-4.11,2.29,47.91,1.51),(2.38,-3.24,47.79,1.15),(-1,0,70.3,1.37)]:
        pole(X+dx,Y+dy,z,1.04,.76*r,steel)
        ball(X+dx,Y+dy,z+1.21,r,r,r*1.26,white)
    for j in range(13):
        xx=-64+random.random()*18
        yy=-29+random.random()*8
        pole(xx,yy,43.32,random.uniform(4.,9.3),.052,steel,5,.022)
    for sign in (-1,1):
        for y in [-3,3]:
            line((X-1,Y,70.5),(X+sign*9,Y+y,43.55),.027,edge,4)
    group='Flags'
    for j in range(13):
        stripe=[]
        for t in np.linspace(0,1,28):
            zz=65.6+.277*sin(t*6.)-t*.27-j*.181
            stripe.extend([(-55-t*5.01,-25+.45*sin(t*8),zz-dz) for dz in [0,.185]])
        f=[[2*k,2*k+1,2*k+2] for k in range(27)]+[[2*k+2,2*k+1,2*k+3] for k in range(27)]
        mesh(stripe,f,white if j%2 else red,key=17)
    box(-56,-24.94,65,1.96,.841,1.311,blue)
    for z,c in [(60.32,ochre),(58.83,blue)]:
        mesh([(-55,-25,z),(-55,-25,z-1.32),(-59,-24.7,z-.64)],[[0,1,2]],c,key=17)
    group='Deck activity'
    for x,y in [(-93,15),(-73,18),(-64,-14),(-26,-13),(55,-11),(85,9),(-112,19)]:
        box(x,y,19.657,4.38,2.12,.86,ochre,.212)
        box(x-.91,y,20.29,1.56,1.918,.76,white,.164)
        box(x-.91,y,20.44,1.59,1.949,.388,blue,.099)
        for dx in (-1.42,1.43):
            line((x+dx,y-1.18,19.406),(x+dx,y+1.18,19.406),.413,rubber,10)
    group='Deck supports'
    from staging import aircraft
    for idx,m,label in aircraft(0):
        if not label.startswith('Parked'):continue
        for pos,span in [(3.83,0),(9.21,-1.036),(9.21,1.036)]:
            xx,yy,_=(m@[pos,span,0,1])[:3]
            pole(xx,yy,19.28,.937,.084,hull)
            line((xx-.156,yy,19.311),(xx+.156,yy,19.311),.298,rubber,16)
            line((xx-.165,yy,19.311),(xx+.165,yy,19.311),.117,steel,16)
            box(xx,yy+.4,19.099,.507,.221,.197,ochre)
    group='Deck finish'
    x=np.linspace(-161,162,170)
    a,b,c=PchipInterpolator(knots[:,0],knots[:,1:],axis=0)(x).T
    for side in (-1,1):
        for xx in [-142,-111,-80,-52,-18,10,44,73,111,137]:
            y0=side*(float(np.interp(xx,x,b))+.149)
            for j in range(9):
                xp=xx+j*.69
                yside=side*(float(np.interp(xp,x,b))+.17)
                box(xp,yside,10.827,.482,.157,.553,black,.047)
                box(xp,yside,11.154,.61,.229,.07,light)
            y0=side*float(np.interp(xx,x,c))
            for zs in [13.7,15.29]:
                yside=side*float(np.interp(xx,x,b+(c-b)*(zs-10.9)/5.97))
                line((xx,yside,zs),(xx+4.06,yside,zs),.058,edge,5)
        for xx in [-125,-64,-16,57,123]:
            y0=side*float(np.interp(xx,x,b))
            for zz in [6.97,8.632]:
                y0=side*float(np.interp(xx,x,a*.232+b*.768))
                line((xx,y0,zz),(xx+1.8,y0,zz),.093,steel)
    group='Gallery trusses'
    for i,(a0,b0) in enumerate(zip(top,np.roll(top,-1,axis=0))):
        out=unit(np.cross(b0-a0,[0,0,1.]))
        if a0[0]==b0[0]:continue
        for t in np.arange(0.,1.,3.96/np.linalg.norm(b0-a0)):
            p=a0+(b0-a0)*t
            q=p+1.079*out
            r=p-2.86*out
            line(q-[0,0,1.36],r-[0,0,3.423],.125,steel,5)
            line(q-[0,0,1.19],p-[0,0,.488],.073,hull,5)
            line(q-[0,0,1.4],r-[0,0,1.43],.128,hull,5)
            if i%3!=2:line(p-[0,0,1.92],p-[0,0,.942],.063,edge,5)
            ball(*list(p+[0,0,.066]),.105,.113,.072,'ffab41',6)
    group='Bridge glazing and access'
    for z,l,w,dx in [(32.832,24.7,12.26,-.25),(37.61,26.62,13.9,.96),(42.57,21.64,12.93,.62)]:
        for side in [-1,1]:
            y0=Y+side*(w/2+.252)
            for zz in np.arange(z-2.2,z-.9,.387):
                line((X+dx-l*.437,y0,zz),(X+dx+l*.437,y0,zz),.056,steel)
            for j in range(15):
                xx=X+dx+(j-7)*l*.055
                line((xx,y0,z-.768),(xx,y0,z-2.759),.044,edge,5)
                if j in (0,1,7,8,13,14):
                    box(xx,y0,z-1.562,.528,.263,.447,edge)
                    box(xx,y0+side*.127,z-1.535,.443,.073,.252,light)
            for j in range(6):
                xx=X+dx-l*.378+j*l*.151
                box(xx,y0,z+.414,.141,.424,.116,steel)
                box(xx,y0+side*.175,z+.46,.078,.111,.079,'ffb23b')
            box(X+dx,y0,z+.826,l-.52,.49,.082,steel)
    for sign in (-1,1):
        for j in range(2):
            yy=Y+sign*(5.54+j*.036)
            for level in (20.066,21.13,26.936,27.48):
                line((-64.4,yy,level),(-44.,yy,level),.042,edge)
        for j in range(6):
            xx=-65.24+.338*j
            line((xx,Y+sign*5.72,21.98),(xx,Y+sign*5.72,27.41),.068,light)
            line((xx,Y+sign*5.72,27.41),(xx+3.22,Y+sign*5.72,27.41),.061,light)
        for j in range(3):
            xx=-49+j*1.69
            box(xx,Y+sign*5.7,25.2,1.32,.37,1.425,edge)
            for z in np.linspace(24.6,25.82,8):box(xx,Y+sign*5.906,z,1.24,.124,.063,hull)
    for xx in [-62,-45]:
        for i in range(7):
            pole(xx+i*.12,-20.5,43.41,2.47+i*.63,.054,edge,6)
    for j in range(6):
        for s in [-1,1]:
            p=(-56+j*.408,-25+s*2.37,49.6)
            q=(-56+j*.308,-25+s*1.51,60.98)
            line(p,q,.076,steel)
    for j in range(4):
        for s in [-1,1]:
            line((-55,-25,66.+j*.665),(-55+3.49*s,-25,62.),.027,edge)
    group='Deck teams'
    for i in range(124):
        xx,yy=random.choice([(-38,-19),(75,13),(-86,16),(-115,18),(51,-14),(-56,-13),(42,23)])
        xx+=random.uniform(-7.5,7.5);yy+=random.uniform(-1.97,1.97)
        col=random.choice([ochre,'aa4935','4c6967',white,'327697'])
        z=19.03
        h=random.uniform(.92,1.09)
        for sid in [-1,1]:
            foot=(xx+sid*.086,yy+sid*.037,z+.104)
            hip=(xx+sid*.082,yy,z+.829*h)
            ball(*foot,.123,.08,.076,black,8)
            line(foot,hip,.072,'3e4652',7,.096)
            elbow=(xx+sid*.261,yy+.054,z+1.114*h)
            line((xx+sid*.163,yy,z+1.369*h),elbow,.073,col)
            line(elbow,(xx+sid*.267,yy+.112,z+.94*h),.056,col)
        pole(xx,yy,z+.798*h,.611*h,.159,col,9,.214)
        ball(xx,yy,z+1.535*h,.121,.113,.14,'96583d',9)
        ball(xx,yy,z+1.656*h,.155,.143,.116,col,9)
    save('Carrier')
if __name__=='__main__':texture();carrier()
