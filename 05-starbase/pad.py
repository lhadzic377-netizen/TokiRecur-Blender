group('04   /   Launch tower • structural steel')
X,Y=-28.85,6
def rail(B,u,v,h=.998,m=gal):
    a,b=map(Vector,[u,v])
    for z in [.49,h]:B.rod(a+Vector((0,0,z)),b+Vector((0,0,z)),.038,m,6)
    for q in np.linspace(0,1,1+max(1,int((b-a).length/2.2))):
        x,y,z=a.lerp(b,float(q))
        B.cyl(x,y,z,.047,h,m,6)
def deck(B,x,y,z,l,w,railing=True):
    B.box((x,y,z),(l,w,.246),iron)
    for j in (-1,1):
        B.box((x+j*l/2,y,z-.24),(.289,w,.577),paint)
        B.box((x,y+j*w/2,z-.24),(l,.279,.577),paint)
        if railing:
            rail(B,(x+j*l/2,y-w/2,z+.11),(x+j*l/2,y+w/2,z+.11))
            rail(B,(x-l/2,y+j*w/2,z+.11),(x+l/2,y+j*w/2,z+.11))
    for a in np.arange(-l*.45,l*.5,1.49):B.box((x+a,y,z-.236),(.121,w,.347),edge)
B=Batch()
B.box((X,Y,5.642),(18.,18.,10),concrete)
for side in (-1,1):
    for f in (-1,1):
        x=X+5.71*side;y=Y+5.71*f
        B.box((x,y,78.35),(1.26,1.26,138.3),iron)
        B.box((x+side*.58,y+f*.58,78.841),(.212,.212,137.86),gal)
        for z in np.arange(10,148,7.59):
            B.box((x,y,z),(1.572,1.572,.361),paint)
            for k in [-.44,0,.44]:
                B.cyl(x+k,y+f*.768,z-.057,.064,.372,edge,6)
        B.box((x,y,11.131),(1.952,1.952,2.123),gal)
for j in range(9):
    z=10+j*15.18
    for side in [-1,1]:
        for plane in range(2):
            def p(u,h):return (X+side*5.71,Y+u,z+h) if plane==0 else (X+u,Y+side*5.71,z+h)
            for h in (0,7.59,15.18):
                B.beam(p(-5.71,h),p(5.71,h),.611,iron,.783)
            for k in (0,1):
                B.beam(p(-5.67,k*15.18),p(5.67,(1-k)*15.18),.562,paint,.563)
                B.beam(p(0,7.59),p(5.71,k*15.18),.246,gal)
                B.beam(p(-5.61,7.59),p(0,k*15.18),.281,iron)
            for a in (-4.58,4.58):B.beam(p(a,.66),p(a,14.62),.124,gal)
    deck(B,X,Y,z+.26,11.86,11.86,False)
    if j%2==0:deck(B,X-7.01,Y,z+.3,1.9,12.96)
B.flush('Nine structural bays')
B=Batch()
for i in range(36):
    y=Y+1.623;z=10+i*3.794;side=(-1)**i
    deck(B,X+side*3.228,y,z,2.119,4.31,False)
    for j in (-1,1):
        B.beam((X+side*3.03,y+j*.791,z),(X-side*3.03,y+j*.791,z+3.794),.199,edge)
        B.rod((X+side*3.03,y+j*.791,z+.85),(X-side*3.03,y+j*.791,z+4.644),.051,gal)
    for k in range(14):
        B.box((X+side*(3.05-6.1*k/14),y,z+k*3.794/14),(.439,1.64,.091),gal)
for dx,w,m in [(-3.718,.606,gal),(-2.61,.34,edge),(-1.71,.376,steel),(1.52,.466,gal),(2.428,.24,edge),(3.138,.307,tanks),(4.18,.44,dark)]:
    B.cyl(X+dx,Y-3.84,8,w,138,m,12)
    for z in np.arange(11,144,5.06):B.cyl(X+dx,Y-3.84,z,w+.072,.112,dark,12)
for side in (-1,1):
    for x in (5.01,6.394):B.box((X+x,Y+6.312*side,81.33),(.239,.224,132.),gal)
    for z in np.arange(17.4,148,3.8):
        B.box((X+5.742,Y+side*6.33,z),(1.141,.419,.166),iron)
        B.box((X-5.798,Y+side*6.361,z),(.119,.113,.121),lamp)
B.flush('Visible floors, stairs and risers')
group('05   /   Gantries • parked')
B=Batch()
deck(B,X,Y,147.28,14.74,14.02)
deck(B,X+1.44,Y,145.38,15.94,14.41)
B.cyl(X-2,Y,147,.249,13.731,gal,16,.087)
B.cyl(X-2,Y,160.76,.123,.25,red)
for j in [-1,1]:
    B.cyl(X+j*5.72,Y-5.7,147.55,.239,1.67,steel,10)
    B.cyl(X+j*5.72,Y-5.7,149.216,.206,.211,red)
for z,h,l,offset in [(119.27,4.121,8.2,3.64),(89.14,5.21,12.67,-4.14),(89.14,5.21,9.56,5.01)]:
    x0=X+5.6
    y0=Y+offset
    side=1 if offset>0 else -1
    def end(x,w,h):return (x0+x,y0+w+side*.464*x,z+h)
    for w in (-1.218,1.218):
        for h0 in (0,h):
            B.beam(end(0,w,h0),end(l,w,h0),.51,iron,.591)
        for j in range(6):
            x=l*j/6
            B.beam(end(x,w,0),end(x,w,h),.28,gal)
            B.beam(end(x,w,(j%2)*h),end(x+l/6,w,(1-j%2)*h),.297,paint)
        rail(B,end(0,w,h+.24),end(l,w,h+.24))
        B.beam(end(0,w,-6.63),end(6.91,w,0),.546,iron)
        B.rod(end(0,w,h+2.4),end(l*.774,w,h+.311),.16,gal)
    for x in np.linspace(0,l,12):B.beam(end(x,-1.21,h),end(x,1.21,h),.18,edge)
    B.box((x0,y0,z+h*.5),(2.81,4.799,h+2.44),paint)
    B.box((x0+l,y0+side*.464*l,z+h*.5),(1.469,3.1,h+.436),iron)
    B.box((x0+l+.704,y0+side*.464*l,z+h*.79),(.197,3.23,.313),yellow)
    B.cyl(x0+l,y0+side*.464*l,z+h+.33,.185,.251,red)
for z in [107,136.491]:
    deck(B,X-7.6,Y-4,z,3.8,5.47)
    B.box((X-7.9,Y-4,z+1.57),(2.969,4.5,3.07),paint)
    for j in range(9):B.box((X-7.9,Y-6.295,z+.52+j*.173),(2.45,.105,.088),iron)
B.flush('Upper gantry and twin arms')
group('06   /   Launch platform')
B=Batch()
for j in range(6):
    a=j*pi/3+.261
    B.rod(polar(10,a,1.),polar(7.67,a,15.83),1.314,concrete,18,.977)
    B.cyl(*polar(10,a,1.),1.619,2.6,gal)
    B.beam(polar(8.87,a,6.),polar(7.76,a+.966,14.3),.636,iron)
for z,r,w in [(14.6,7.756,1.08),(15.76,8.02,1.36),(17.33,7.617,1.46),(18.66,7.03,.585)]:
    B.hoop(0,0,z,r,w,gal)
for j in range(32):
    a=pi*j/16.
    B.box(polar(7.33,a,16.605),(1.7,.841,4.135),iron,a)
    B.box(polar(8.434,a,16.676),(.512,.789,.818),paint,a)
    B.cyl(*polar(7.851,a,18.79),.073,1.11,gal,6)
B.hoop(0,0,19.916,7.85,.094,edge)
B.flush('Ring and concrete supports')
group('07   /   Coastal complex')
B=Batch()
B.box((0,8,-.564),(760,98,5.06),soil)
B.box((0,-13,1.79),(355,47,.709),concrete)
for j in range(23):
    x=rnd.choice([-1,1])*rnd.uniform(106,264);y=rnd.uniform(16,60)
    z=rnd.uniform(6,26)
    r=rnd.uniform(2.27,5.554)
    B.cyl(x,y,1,r,z,tanks,40)
    B.cyl(x,y,z+1.,r,.862,tanks,40,r*.72)
    for zz in np.arange(3,z,.45*r):B.hoop(x,y,zz,r,.049,gal,42)
    B.cyl(x,y,z+2,.06,2.6,edge)
    B.hoop(x,y,z+2.498,r*.68,.047,edge,34)
    for a in np.linspace(0,2*pi,12,endpoint=False):B.cyl(x+r*.68*cos(a),y+r*.68*sin(a),z+1.73,.04,.792,gal,5)
for j in range(35):
    x=rnd.choice([-1,1])*rnd.uniform(66,254);y=rnd.uniform(-24,18);h=rnd.uniform(3,8.45)
    B.box((x,y,h/2+1.6),(rnd.uniform(4,14),rnd.uniform(4,12),h),rnd.choice([iron,concrete,gal,paint]))
for a in [-1,1]:
    for j in [-1,1,4]:B.rod((a*66,-26.,3.41+.41*j),(a*234,-26.,3.41+.41*j),.191,tanks)
    for x in np.arange(62,222,8.16):
        B.box((a*x,-26,3.36),(.36,1.12,3.86),iron)
        if int(x)%4==0:B.box((a*x,-26.5,5.036),(.36,.3,.24),lamp)
for x,y,h in [(-101,-9,29.),(133,8,35.),(165,28,27.),(-175,18,36.),(92,-18,29.),(36,-29,17.1),(-61,-23,27.)]:
    B.cyl(x,y,1.,.305,h,gal,12,.081)
    for w in [-1,1]:
        B.rod((x+w*.81,y,1.),(x,y,h),.122,steel,8,.043)
        for zz in np.arange(3,h,2.42):
            B.beam((x+w*.817*(1-zz/h),y,zz),(x,y,zz+1.21),.061,edge)
    B.cyl(x,y,h+1.,.16,.267,red,12)
    B.box((x,y,h-5.26),(2.12,.27,.678),iron)
    for j in range(4):B.box((x-.84+.56*j,y-.175,h-5.26),(.39,.13,.493),lamp)
B.flush('Tank farm • causeways • light standards')
B=Batch()
for j in range(1401):
    x=rnd.uniform(-295,300)
    y=-42+.933*sin(x*.105)+rnd.uniform(-1.,1.)
    h=rnd.uniform(.141,1.471)
    B.box((x,y,.336+h*.41),(rnd.uniform(.437,2.366),rnd.uniform(.428,1.747),h),rnd.choice([rock,soil,shrub]),rnd.random()*pi)
for j in range(1450):
    x=rnd.uniform(-120,120)
    y=-366+4*sin(.1*x)+rnd.uniform(-9,4)
    height=rnd.uniform(.33,1.12)+.33*cos(x*.273)
    B.cyl(x,y,-.98,rnd.uniform(.14,1.436),height+.806,rnd.choice([soil,grass,shrub]),6,.196)
    if j%4==0:
        for k in range(7):
            B.rod((x,y,.1),(x+rnd.uniform(-.392,.392),y+rnd.uniform(-.36,.36),height+.26*rnd.random()),.04,grass,4,.006)
B.flush('Rock revetment and foreground cordgrass')
B=Batch()
for i in range(660):
    x=rnd.uniform(-449,310)
    y=257+21*sin(x*.022)+rnd.uniform(-11.,11.)
    B.cyl(x,y,-1.22,rnd.uniform(1.19,5.42),4.42+.94*sin(x*.062)+rnd.uniform(.13,2.77),rnd.choice([soil,rock,grass]),7,.184)
for sgn in [-1,1]:
    for px in [122,143,162,183,199]:
        xx=sgn*px
        B.box((xx,7.6,4.535),(12.11,4.65,5.42),concrete)
        for dx in [-5,5]:
            B.cyl(xx+dx,4,4,.163,7.66,iron,8)
            B.beam((xx+dx,4,10.3),(xx+dx*.47,4,7),.149,gal)
        for zz in [7.31,9.89]:
            B.rod((xx-8.8,4.,zz),(xx+8.8,4,zz),.21,gal)
        rail(B,(xx-5.77,4.79,7.23),(xx+5.77,4.79,7.23))
        for i in range(7):
            B.box((xx-5.+1.52*i,5.145,5.253),(1.183,.269,.638),iron)
            B.box((xx-5.+1.52*i,5.,5.56),(.49,.092,.08),lamp)
    for i in range(22):
        xx=sgn*rnd.uniform(108,211)
        B.box((xx,rnd.uniform(-20.,-10.),3.49),(rnd.uniform(1.76,6.92),1.875,rnd.uniform(1.08,3.74)),rnd.choice([gal,edge,rust,dark]))
B.flush('Distant shore and buildings')
