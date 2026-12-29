def select_joint(j):
    global part,origin,C
    part=j
    C=part.users_collection[0]
    origin=pivots[j].copy()
def coil(pts,r,m=black,step=.034):
    p=np.array(pts)
    path=[]
    for j in range(len(p)-1):
        a,b,c,d=[p[min(len(p)-1,max(0,j+k))] for k in (-1,0,1,2)]
        t=np.linspace(0,1,90,endpoint=False)[:,None]
        path.extend(b+.5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a))))
    path=np.array(path+[p[-1]])
    s=np.r_[0,np.linalg.norm(np.diff(path,axis=0),axis=1).cumsum()]
    turns=max(1.,s[-1]/step)
    x=np.linspace(0,s[-1],int(turns*8)+1)
    c=np.column_stack([np.interp(x,s,path[:,k]) for k in range(3)])
    f=np.gradient(c,axis=0);f/=np.linalg.norm(f,axis=1,keepdims=True)
    u=np.zeros_like(f);u[0]=np.cross(f[0],np.eye(3)[np.argmin(abs(f[0]))])
    for j in range(1,len(u)):
        u[j]=u[j-1]-f[j]*np.dot(f[j],u[j-1]);u[j]/=np.linalg.norm(u[j])
    v=np.cross(f,u)
    phi=np.arange(24)*2*pi/24
    dist=r*(.91+.104*np.cos(2*pi*x[:,None]/step+phi))
    rows=c[:,None,:]+dist[:,:,None]*(np.cos(phi)[None,:,None]*u[:,None,:]+np.sin(phi)[None,:,None]*v[:,None,:])
    i=np.arange((len(c)-1)*24);k=i+1-(i%24==23)*24
    faces=np.stack([i,k,k+24,i+24],1)
    shape('Helical protective conduit',(rows-c[0]).reshape(-1,3).tolist(),faces.tolist(),m,c[0],soft=True)
    for k in [0,-1]:
        disc(c[k],r*1.171,r*1.63,grey,f[k],24,.007,'Swage')
        disc(c[k]+f[k]*(r*.827*(1 if k==0 else -1)),r*1.231,r*.23,copper,f[k],24,.002,'Swage cuff')
def weld(a,b,r):
    a,b=V(a),V(b)
    d=(b-a).normalized()
    v=d.cross(front).normalized()
    num=round((b-a).length/(r*1.16))
    pts=[a.lerp(b,k/num)+v*r*rng.uniform(-.21,.21) for k in range(num+1)]
    hose(pts,r,iron,'Weld')
    for p in pts[1:-1]:
        rod(p-v*r*.91+front*r*.669,p+v*r*.86+d*r*.4+front*r*.656,r*.426,grey,8,.0009)
def lensface(p,r,z,m):
    pts=[]
    for u in np.linspace(.006,pi*.5,23):
        for a in np.arange(96)*pi/48:
            pts.append((r*sin(u)*cos(a),-z*cos(u),r*sin(u)*sin(a)))
    i=np.arange(22*96);k=i+1-(i%96==95)*96
    faces=np.stack([i,i+96,k+96,k],1)
    shape('Convex optical dome',pts,faces.tolist(),m,p,soft=True)
def cablebundle(x,y,z,x2,y2,z2,sign):
    for j,m in enumerate([copper,rub,navy,rub]):
        u=(j-1.5)*.048
        hose([(x+u,y,z),(x+u+.092*sign,y-.072,z-.157),(x2+.138*sign+u,y2-.031,z2+.366),(x2+u,y2,z2)],.021,m,'Braided return line')
        for h in [0,.058]:
            disc((x+u,y,z-h),.028,.025,grey,up,16,.002)
select_joint(chest)
for side in [-1,1]:
    s=side
    coil([(s*1.466,.026,6.182),(s*1.32,-.658,5.891),(s*1.124,-.819,5.552),(s*.835,-.736,5.376),(s*.708,-.59,5.12)],.073,black,.034)
    coil([(s*1.687,.053,6.751),(s*1.645,.264,7.393),(s*1.279,.246,7.682),(s*.912,.182,7.546),(s*.766,.011,7.131)],.079,iron,.037)
    for i in range(3):
        x=.895+i*.203;y=-1.245+.265*(x-1.128);z=6.552+i*.035
        for j in range(6):
            box((s*x+s*(j-2.5)*.017,y-.079+(j-2.5)*.0043,z),(.005,.006,.102),glass,.001,(0,0,s*.242),'Reeded light')
        box((s*x,y-.094,z+.074),(.143,.081,.024),iron,.004,(0,-s*.169,s*.241),'Lamp shade')
        box((s*x,y-.091,z-.073),(.143,.059,.016),grey,.004,(0,-s*.169,s*.241),'Lamp guard')
    for j in range(6):
        u=.806+j*.102
        socket((s*u,-1.198+.298*(u-1.117),7.172-.043*(u-1.12)),front,.014,grey)
    plate([(1.411,6.929),(1.584,6.912),(1.469,6.447),(1.322,6.418)],-1.141,.188,navy,.019,.211,'Auxiliary hook plate',s)
    beamseg((s*1.48,-1.213,6.62),(s*1.37,-1.245,6.303),.08,.082,grey,.012)
    for x,z in [(1.483,6.625),(1.376,6.324)]:
        socket((s*x,-1.287,z),front,.035,nickel)
    for j in range(4):
        box((s*(1.086+j*.062),-1.013+j*.017,5.956+j*.035),(.041,.084,.151),nickel,.006,(0,-s*.411,s*.379),'Vent rake')
    beamseg((s*1.603,-.398,6.442),(s*1.837,-.441,7.251),.173,.242,grey,.037,'Fender guide')
    for z in [6.07,6.37]:
        disc((s*1.629,-.326,z),.16,.18,grey,front,36,.016)
        disc((s*1.629,-.434,z),.114,.066,black,front,32,.009)
    # Real flange, toothed return path and cable entry behind the lit winch.
    for i in range(3):
        arch((0,-1.288-.023*i,6.18),front,.715+.016*i,.009,iron,144,12,-.69+s*pi*.49,1.21+s*pi*.49)
    for j in range(3):
        box((s*.874,-.892,7.344+j*.031),(.211,.39,.032),grey,.006,(0,0,.174*s),'Cast grille')
    bar=[(s*1.178,.82,6.885),(s*1.172,1.1,7.719),(s*1.376,1.097,7.999),(s*1.725,1.084,8.039),(s*2.141,1.018,7.9),(s*2.251,.876,7.55),(s*2.328,.924,6.723)]
    hose(bar,.061,iron,'Rear grab hoop')
    for x,y,z in bar[1:3]:disc((x,y,z),.082,.101,grey,up,20,.009)
    ram((s*1.183,1.204,5.776),(s*1.387,1.168,7.941),.066,iron)
    for j in range(3):
        box((s*1.68,1.157,7.97+j*.054),(.487,.284,.04),black if j!=1 else grey,.009,name='Overhead rest')
for i in range(84):
    a=2*pi*i/84
    box((.602*sin(a),-1.36,6.18+.602*cos(a)),(.011,.028,.036),nickel if i%3==0 else iron,.002,(0,a,0),'Winch timing tick')
for i in range(21):
    a=i*pi*2/21
    socket((.277*sin(a),-1.472,6.18+.277*cos(a)),front,.019,grey)
for r,m in [(.173,iron),(.159,grey),(.144,copper),(.105,black),(.081,chrome)]:
    arch((0,-1.565,6.18),front,r,.007,m,112)
lensface((0,-1.566,6.18),.105,.037,glass)
for j in range(5):
    a=2*pi*j/5
    torus((0,-1.579,6.18),.189,.007,small,front,20,7,'Indicator',a,a+.708)
select_joint(spine)
for s in [-1,1]:
    coil([(s*.504,-.423,4.129),(s*.846,-.517,4.516),(s*.904,-.506,4.971),(s*1.072,-.566,5.374)],.069,iron,.038)
    ram((s*.779,-.564,4.126),(s*1.076,-.661,5.535),.067)
    for i in range(4):
        z=4.399+i*.26
        w=.496+.106*i;y=-.805-.041*i
        for j in range(4):
            box((s*(.163+j*.049),y,z+.117),(.024,.048,.054),black,.004,(0,.27*s,0),'Belly vent')
        if i==2:marking((s*.469,y-.009,z+.081),'06',.069,stencil)
select_joint(head)
for s in (-1,1):
    # Independent optical elements are all seated behind a projecting rain guard.
    x=s*.241;z=8.034
    for a,r,t,m in [(-.76,.076,.038,black),(-.783,.069,.018,grey),(-.794,.056,.012,deep),(-.797,.041,.017,cyan),(-.809,.029,.014,glass)]:
        disc((x,a,z),r,t,m,front,56,.004,'Optical iris')
    for i in range(12):
        phi=pi*i/6
        box((x+.048*cos(phi),-.804,z+.048*sin(phi)),(.019,.006,.004),nickel,.001,(0,-phi-.32,0),'Iris leaf')
    arch((x,-.806,z),front,.059,.0036,copper)
    arch((x,-.82,z),front,.025,.0031,core)
    lensface((x,-.816,z),.023,.013,glass)
    disc((x,-.831,z),.009,.006,cyan,front,36,.001)
    for i in range(5):
        xx=.309+.0235*i
        zz=8.061+.009*i
        box((s*xx,-.762,zz),(.017,.014,.03+.006*i),cyan if i<4 else small,.002,(0,.28*s,.18*s),'Optical scale')
    # Mechanical jaw slides, acoustic vanes and the helmet perimeter gasket.
    p=V((s*.508,-.636,7.951));q=V((s*.302,-.763,7.497))
    ram(q,p,.043,iron)
    disc(p,.075,.106,grey,front,40,.014)
    socket(p+front*.061,front,.037,black)
    for j in range(4):
        x0=s*(.373-.016*j)
        beamseg((x0,-.776,7.807-.05*j),(x0-.058*s,-.813,7.763-j*.05),.017,.018,iron,.003,'Jaw vent')
    coil([(s*.474,-.39,7.787),(s*.573,-.38,7.617),(s*.537,-.324,7.436),(s*.254,-.14,7.349)],.041,rub,.021)
    for y in (-.288,-.081,.16):
        beamseg((s*.556,y,8.082),(s*.415,y+.023,8.633),.051,.059,iron,.009)
    beamseg((s*.446,-.501,8.461),(s*.332,.244,8.694),.084,.102,iron,.013,'Helmet rail')
    for j in range(7):
        disc((s*.517,-.336+j*.078,8.375+.023*j),.019,.024,nickel,right*s,8,.003)
    beamseg((s*.077,-.757,8.157),(s*.462,-.697,8.277),.026,.028,nickel,.006)
    plate([(.059,8.203),(.262,8.305),(.525,8.358),(.424,8.256),(.103,8.141)],-.698,.216,navy,.014,.1,'Tempered brow',s)
    for j in range(4):
        box((s*(.17+.027*j),-.678+.002*j,8.378+j*.016),(.017,.02,.055),grey,.003,(0,-.497*s,0),'Temple mark')
    hose([(s*.286,-.527,8.672),(s*.192,-.555,8.705),(s*.149,-.47,8.733),(s*.124,.156,8.786),(s*.315,.376,8.615)],.028,black,'Crown band')
    for j in [-1,1]:
        socket((s*(.195+.04*j),-.794,7.581+.02*j),front,.023,grey)
for i in range(5):
    z=7.778+i*.062
    box((0,-.877,z),(.081,.03,.024),iron,.004,name='Centerline breath slot')
for i in range(3):
    box((0,-.611+i*.017,8.521+i*.06),(.169,.07,.033),iron,.006,(.2,0,0),'Inlay vent')
for i in range(6):
    socket((-.145+i*.058,-.738,7.485),front,.012,grey)
select_joint(pelvis)
for s in [-1,1]:
    hub((s*1.145,-.502,4.138),front,.219,iron)
    coil([(s*.688,-.321,4.405),(s*.984,-.392,4.233),(s*1.22,-.276,4.104),(s*1.253,.096,3.963)],.062,rubber)
    for j in range(3):
        box((s*(.374+.075*j),-.839,4.132-j*.097),(.188,.054,.042),grey,.007,(0,s*.792,0),'Pelvic slide')
for s in (-1,1):
    code='L' if s<0 else 'R'
    def focus(label):select_joint(next(j for j in pivots if j.name.startswith(code+'  /  '+label)))
    focus('Swing arm')
    ky=-1.016 if s>0 else -.224;ay=-.638 if s>0 else .798
    ax=1.422*s;kx=1.17*s
    thighY=(ky+.063)*.5
    for i in range(3):
        x=s*(1.401+i*.068)
        ram((x-.051*s,thighY+.077*i,3.964),(x+.146*s,ky+.163*i,2.696),.063,black if i else copper)
    beamseg((s*.711,thighY-.518,3.683),(s*.859,thighY-.674,3.012),.09,.102,nickel,.021,'Leg runner')
    for i in range(5):
        socket((s*(.822+i*.106),thighY-.465,3.786),front,.019,iron)
    for i in range(2):
        x=s*(1.058+i*.289)
        ram((x,thighY-.628,3.183),(x,ky-.447,2.736),.054)
    focus('Telescoping')
    center=(ky+ay)*.5-.583
    slope=(ky-ay)/1.694
    coil([(s*1.699,ky-.053,2.485),(s*1.828,ky-.258,2.276),(s*1.97,ay-.291,1.862),(s*1.866,ay-.212,1.221)],.061,iron,.032)
    for j in [-1,1]:
        ram((s*(1.356+j*.39),ay-.41,.736),(s*(1.234+j*.37),ky-.466,2.066),.079,iron)
        for k in range(3):
            socket((s*(1.286+j*.351),center-.186+slope*(k*.19-.141),1.475+k*.19),front,.023,grey)
    for k in range(6):
        x=1.181+.062*k
        box((s*x,ky-.803,2.512),(.023,.061,.084),black,.004,(0,s*.23,0),'Shield slot')
    for j in range(3):
        hose([(s*1.557,ky+.271,2.677),(s*(1.891+j*.047),ky+.176,2.373),(s*2.006,ay+.336,1.903)],.032,copper if j==1 else rub)
    focus('Outrigger')
    for j in [-1,1]:
        for k in range(5):
            y=ay-.873+k*.278
            socket((ax+j*.688,y,.318),right*j,.036,iron)
        for k in range(6):
            x=ax+.326*j
            box((x-.193+.078*k,ay-1.169,.628),(.031,.093,.035),black,.007,(.192,0,0),'Toe gripper')
    for k in range(9):
        box((ax-.611+.153*k,ay-1.299,.153),(.118,.163,.282),rubber,.026,(.096,0,0),'Front sole cleat')
    for i in range(7):
        box((ax,ay-1.07+i*.242,.044),(1.36,.117,.091),rubber,.017,name='Underfoot cleat')
    focus('Shoulder')
    sh=V((s*1.822,0,6.666))
    el=V((s*2.417,.026 if s>0 else -.398,5.25 if s>0 else 5.146))
    coil([sh+V((.389*s,.046,.093)),sh+V((.786*s,-.066,-.347)),el+V((.511*s,.14,.27)),el+V((.281*s,.318,.063))],.081,iron,.044)
    cablebundle(s*2.477,-.186,6.693,s*2.724,el.y-.169,5.328,s)
    focus('Cab guard')
    y=-.909
    for h in [0,1]:
        z=6.974+.28*h
        x=1.879+.085*h
        socket((x*s,y+.176*(x-1.931),z),front,.032,iron)
    for j in range(9):
        x=1.966+j*.077
        z=7.334+.061*sin(j*.4)
        box((x*s,-.832+.176*(x-2.171),z),(.047,.078,.027),black,.005,(0,-s*.02,s*.176),'Shoulder lip')
    beamseg((s*2.748,-.523,7.277),(s*2.881,-.481,6.831),.131,.151,iron,.019)
    for j in range(4):
        socket((s*(2.742+.048*j),-.612,7.211-.121*j),front,.025,grey)
    for j in [-1,1]:
        lampx=s*(2.43+j*.098)
        box((lampx,-.681,7.612),(.141,.126,.066),black,.019,(.16,0,.126*s),'Marker hood')
        box((lampx,-.742,7.624),(.112,.062,.036),amber,.011,(.16,0,.126*s),'Marker lamp')
    plate([(2.291,6.729),(2.638,6.771),(2.694,6.625),(2.436,6.539)],-.739,.117,iron,.011,.176,'Fastener seat',s)
    if s>0:marking((2.526,-.768,6.664),'LH   •   14',.056,stencil,.088,.176)
    focus('Elbow')
    wr=V((s*(2.514 if s>0 else 2.654),-.681 if s>0 else -1.519,3.853 if s>0 else 4.124))
    q=up.rotation_difference((el-wr).normalized())
    def local(v):return wr+q@V(v)
    for z in [.408,1.237]:
        box(local((0,-.497,z)),(.645,.099,.071),black,.014,q,'Retainer')
        for j in range(5):socket(local((-.27+.137*j,-.559,z)),q@front,.021,grey)
    for j in [-1,1]:
        coil([local((.32*j,.166,.174)),local((.578*j,.036,.37)),local((.632*j,.163,.888)),local((.471*j,.137,1.164))],.047,black,.026)
        for z in [.554,.987]:
            box(local((.567*j,.083,z)),(.083,.532,.073),iron,.01,q,'Heat shield')
    for i in range(7):
        box(local((s*.572,-.242,.514+i*.088)),(.047,.115,.041),gold if i%2 else black,.006,q@Q(right,-.36),'Caution marks')
    focus('Recovery')
    wx,wy,wz=wr
    for j in range(4):
        x=wx+(j-1.5)*.192
        z=wz-.58+.032*abs(1.5-j)
        curve=(.09+.046*j if s<0 else .244-.014*j)
        A=V((x,wy-.086,z));B=A+V(((j-1.5)*.038,-.022,-.289));D=B+V(((j-1.5)*.022,-curve,-.222 if s<0 else -.121));E=D+V((0,-.192,-.042 if s<0 else .124))
        for k,(a,b) in enumerate([(A,B),(B,D),(D,E)]):
            for side in [-1,1]:
                axis=side*right
                socket(b+axis*.09,axis,.029,grey)
            loc=a.lerp(b,.49)
            depth=V((0,-.086,.029)) if k==0 else V((0,-.076,.071))
            beamseg(a.lerp(b,.21)+depth,a.lerp(b,.84)+depth,.139,.047,navy if k==0 else grey,.011,'Finger cover')
        hose([(x,wy-.297,wz-.381),A+front*.149,B+front*.123,D+front*.086],.016,black,'Knuckle tendon')
        disc(A+front*.141,.03,.061,copper,front,20,.002)
    for side in (-1,1):
        q=right*side
        socket((wx+.378*side,wy-.042,wz-.327),q,.059,grey)
# Bias the upper mass toward the forward leg without disturbing the planted soles.
chest.rotation_euler=(.123,.018,-.161)
head.rotation_euler=(.173,-.042,.478)
for o in pivots:
    if o.name.startswith('L  /  Shoulder'):o.rotation_euler=(.124,.127,-.091)
    if o.name.startswith('R  /  Shoulder'):o.rotation_euler=(-.105,-.213,.042)
    if o.name.startswith('L  /  Elbow'):o.rotation_euler.x=-.263
    if o.name.startswith('R  /  Elbow'):o.rotation_euler.x=-.246
    if o.name.startswith('R  /  Recovery'):o.rotation_euler.z=-.428
