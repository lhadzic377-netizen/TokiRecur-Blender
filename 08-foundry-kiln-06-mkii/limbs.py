for s in [-1,1]:
    code='L' if s<0 else 'R'
    leg=collection('10  /  '+code+'  •  Undercarriage',model)
    hy=.063;ky=-1.016 if s>0 else -.224;ay=-.638 if s>0 else .798
    hx=.883*s;kx=1.17*s;ax=1.422*s
    hip=V((hx,hy,4.073));knee=V((kx,ky,2.496));ankle=V((ax,ay,.801))
    thigh=joint(code+'  /  Swing arm',hip,pelvis,leg)
    beamseg(hip,knee,.776,.784,black,.077)
    for j in [-1,1]:
        ram(hip+V((.32*j,.023,.0)),knee+V((.396*j,-.03,.137)),.129,iron)
        hose([(hx+j*.312,.13,4.07),(kx+j*.394,.511+ky*.5,3.651),(kx+j*.44,ky+.623,2.96),(kx+j*.381,ky+.041,2.501)],.052,rub)
    for v in [.188,.438,.649]:
        p=hip.lerp(knee,v)
        box(p,(.826,.836,.131),grey,.03,(.241,0,s*-.134),'Thigh band')
    yavg=(hy+ky)*.5
    plate([(.716,3.945),(1.295,3.962),(1.552,3.661),(1.466,2.979),(1.293,2.787),(.818,2.959),(.609,3.338)],yavg-.483,.509,navy,.062,.078,'Thigh fairing',s,.261)
    plate([(.824,3.826),(1.295,3.866),(1.431,3.636),(1.351,3.142),(1.046,3.106),(.777,3.423)],yavg-.527,.205,iron,.022,.097,'Segmented shield',s,.225)
    plate([(.854,3.902),(1.319,3.946),(1.397,3.781),(.811,3.73)],yavg-.47,.187,orange,.016,.097,'Upper cuff',s,.207)
    for k in range(4):
        box((s*(1.067+.029*k),yavg-.592+.034*k,3.242+.084*k),(.349,.038,.042),black,.009,(.269,-s*.079,0),'Pressed rib')
    for k in range(3):ram(hip+V((s*(.286+.079*k),-.17+.14*k,-.17)),knee+V((s*(.226+.123*k),-.174+.113*k,.22)),.054,copper)
    shin=joint(code+'  /  Telescoping shin',knee,thigh,leg)
    disc(knee,.449,.981,iron,right,56,.026)
    hub(knee+V((s*.527,0,0)),right*s,.412,grey)
    hub(knee-V((s*.489,0,0)),-right*s,.351,iron)
    for i in range(2):
        p=V((s*(1.564+i*.12),ky-.093,2.288))
        b=V((s*(1.826+i*.13),ay+.058,1.138))
        ram(p,b,.066,iron if i else copper)
        hose([p,p+V((s*.14,.023,.287)),p+V((s*.116,.193,.576)),p+V((-s*.28,.386,.81))],.037,black)
    beamseg(ankle,knee,.745,.606,black,.088)
    wheel((ax+s*.462,ay+.311,1.131),.779,.493,s)
    for j in (-1,1):
        ram(ankle+V((j*.342,-.195,.043)),knee+V((j*.382,-.152,.065)),.159 if j==s else .139,ox)
        beamseg(ankle+V((j*.393,.081,.0)),knee+V((j*.411,.244,-.156)),.146,.183,iron,.022)
    plate([(.713,2.885),(1.268,3.031),(1.604,2.826),(1.558,2.401),(1.246,2.104),(.77,2.288),(.652,2.618)],ky-.626,.467,black,.058,.118,'Knee surround',s)
    plate([(.717,2.799),(1.236,2.949),(1.524,2.785),(1.464,2.416),(1.247,2.236),(.859,2.34),(.693,2.588)],ky-.711,.261,orange,.038,.123,'Articulated knee',s)
    plate([(.77,2.741),(1.248,2.868),(1.431,2.749),(1.369,2.65),(.81,2.569)],ky-.751,.148,gold,.015,.114,'Strike lip',s)
    for i in range(3):box((s*1.152,ky-.795,2.401+i*.065),(.282+.066*i,.049,.04),black,.008,(0,-s*.134,0),'Knee slots')
    for x,z in [(.854,2.74),(1.34,2.75)]:bolt((s*x,ky-.804,z),.023)
    y=(ky+ay)*.5-.583
    pitch=(ky-ay)/1.694
    plate([(.833,2.236),(1.464,2.38),(1.838,1.971),(1.826,1.053),(1.586,.736),(1.092,.864),(.813,1.38)],y,.588,ox,.059,.127,'Shin seat',s,pitch)
    plate([(.868,2.141),(1.397,2.27),(1.769,1.954),(1.758,1.251),(1.511,.949),(1.128,.956),(.882,1.486)],y-.107,.341,orange,.062,.09,'Folded fender',s,pitch)
    plate([(1.011,1.943),(1.401,2.082),(1.649,1.918),(1.542,1.203),(1.292,1.104),(1.096,1.3)],y-.174,.163,navy,.033,.092,'Fender insert',s,pitch)
    for i in range(5):
        box((s*1.344,y-.244+pitch*(i*.09-.116),1.434+i*.09),(.269+i*.022,.094,.047),grey,.009,(-pitch,0,0),'Oil cooler')
    box((ax,ay-.412,.96),(.812,.581,.279),iron,.039,name='Ankle cuff')
    for i in range(6):
        x=s*(1.178+i*.066)
        yy=y-.218+pitch*.406
        box((x,yy,1.994),(.034,.043,.049),stencil if i%3 else nickel,.002,(-pitch,0,0),'Alignment mark')
    for j in (-1,1):
        for t in (.331,.628):
            u=knee.lerp(ankle,t)
            disc(u+V((j*.454,-.1,.0)),.111,.185,iron,right,10,.007)
            bolt(u+V((j*.55,-.1,.0)),.044,right*j)
    stripes(ax,.965,ay-.723,.741,.158,6)
    foot=joint(code+'  /  Outrigger boot',ankle,shin,leg)
    box((ax,ay-.201,.157),(1.339,1.938,.283),rubber,.069,name='Sole')
    box((ax,ay-.199,.317),(1.372,1.881,.194),iron,.044,name='Foot chassis')
    box((ax,ay+.165,.574),(1.179,1.028,.493),navy,.066,name='Heel')
    for j in [-1,1]:
        box((ax+j*.326,ay-.811,.489),(.621,1.014,.311),black,.072,(.06,0,0),'Toe')
        box((ax+j*.326,ay-.801,.61),(.568,.956,.253),orange,.066,(.181,0,0),'Toe shell')
        box((ax+j*.326,ay-1.286,.437),(.537,.16,.196),grey,.039,name='Toe guard')
        for k in range(3):
            box((ax+j*.326,ay-1.074+k*.096,.713+k*.018),(.413,.043,.032),iron,.006,(.168,0,0),'Grip tread')
        for k in [-1,1]:bolt((ax+j*.326+.177*k,ay-1.372,.429),.023)
        hub((ax+j*.568,ay+.051,.719),right*j,.248,grey)
        for i in range(9):
            box((ax+j*.646,ay-1.023+i*.198,.125),(.143,.138,.236),rubber,.023,name='Traction block')
    for j in range(6):box((ax-.531+j*.214,ay-1.17,.156),(.142,.138,.219),rubber,.029,name='Toe tread')
    foot.rotation_euler.z=s*(.142 if s>0 else .311)
    arm=collection('20  /  '+code+'  •  Salvage manipulator',model)
    shoulder=V((s*1.822,.0,6.666));elbow=V((s*2.417,.026 if s>0 else -.398,5.25 if s>0 else 5.146))
    wrist=V((s*(2.514 if s>0 else 2.654),-.681 if s>0 else -1.519,3.853 if s>0 else 4.124))
    upper=joint(code+'  /  Shoulder axle',shoulder,chest,arm)
    disc(shoulder,.532,1.01,black,right,64,.046)
    hub(shoulder+V((0,-.468,0)),front,.489,copper)
    disc(shoulder,.558,.392,iron,right,56,.047)
    ram(shoulder,elbow,.308,black)
    for j in [-1,1]:
        ram(shoulder+V((j*.192,-.286,-.127)),elbow+V((j*.23,-.212,.212)),.113,grey)
        hose([shoulder+V((j*.249,.293,.129)),shoulder+V((s*.51,.417,-.331)),elbow+V((j*.432,.356,.402)),elbow+V((j*.201,.297,-.137))],.068,black)
    ey=elbow.y
    plate([(1.928,6.563),(2.45,6.666),(2.799,5.684),(2.619,5.294),(2.132,5.513),(1.868,5.992)],ey*.48-.393,.549,iron,.046,.169,'Upper arm housing',s,-ey*.5)
    plate([(2.009,6.342),(2.423,6.451),(2.673,5.784),(2.423,5.663),(2.161,5.789)],ey*.48-.47,.231,orange if s<0 else navy,.038,.128,'Upper arm contrast',s,-ey*.5)
    for j in range(3):
        box((s*(2.329+.023*j),ey*.5-.508,5.849+.11*j),(.309,.098,.049),black,.01,(0,s*.314,0),'Pressed vent')
    cap=joint(code+'  /  Cab guard',shoulder+V((.319*s,0,.308)),upper,arm)
    plate([(1.645,6.856),(1.759,7.368),(2.08,7.67),(2.566,7.64),(2.801,7.387),(2.943,6.78),(2.696,6.437),(2.343,6.444),(2.105,6.772)],-.671,1.28,black,.069,.184,'Pauldron subframe',s)
    plate([(1.691,6.901),(1.801,7.343),(2.094,7.596),(2.538,7.587),(2.752,7.341),(2.899,6.826),(2.676,6.557),(2.425,6.548),(2.103,6.816)],-.756,1.093,orange,.064,.176,'Fender crest',s)
    plate([(1.83,7.29),(2.11,7.628),(2.558,7.614),(2.772,7.369),(2.82,7.148),(2.453,7.311),(2.056,7.332)],-.788,1.214,gold,.022,.176,'Shoulder cap',s)
    plate([(2.67,7.263),(2.823,7.188),(2.989,6.734),(2.689,6.372),(2.566,6.443),(2.794,6.811)],-.589,1.094,navy,.029,.178,'Outer guard',s)
    for i in range(3):
        line=[(s*(1.839+.078*i),-.881+.014*i,7.199+.086*i),(s*(1.839+.078*i),-.752,7.238+.086*i)]
        rod(*line,.026,grey,8)
    if s==1:
        marking((2.317,-.916,7.069),'06',.451,stencil,0,.176)
        marking((2.321,-.916,6.874),'RECLAIM',.076,stencil,0,.176)
    else:
        slab(-2.313,7.086,.651,.292,-.87,.143,black,.021,.039)
        stripes(-2.313,7.093,-.881,.532,.198,5)
        marking((-2.344,-.916,6.816),'HEAVY LIFT',.081,stencil,0,-.178)
    for j in range(5):
        box((s*2.849,-.353+.168*j,7.032),(.139,.112,.266),black,.013,(0,-s*.327,0),'Shoulder cooling slot')
    hose([(s*2.627,-.166,7.488),(s*2.45,.046,7.804),(s*2.07,.356,7.723),(s*1.83,.553,7.318)],.059,grey)
    hub((s*2.786,.057,6.806),s*right,.357,iron)
    for d in [-.441,.267]:
        bolt((s*2.912,d,6.792),.033,right*s,grey)
    for j in range(3):
        box((s*2.856,-.223+.131*j,6.797),(.077,.076,.091),amber if j==0 else iron,.009)
    for j in (-1,1):
        rod((s*(2.21+.191*j),-.383,7.554),(s*(2.21+.191*j),-.383,7.681),.053,iron,8)
    hose([(s*2.021,-.371,7.626),(s*2.09,-.371,7.709),(s*2.35,-.371,7.709),(s*2.401,-.371,7.626)],.035,black)
    fore=joint(code+'  /  Elbow ram',elbow,upper,arm)
    disc(elbow,.421,.896,black,right,56,.042)
    hub(elbow+right*s*.459,s*right,.346,iron)
    hub(elbow-right*s*.459,-s*right,.315,iron)
    hub(elbow+front*.352,front,.294,grey)
    beamseg(elbow,wrist,.641,.687,black,.07)
    for j in [-1,1]:
        a=elbow+V((.316*j,-.019,-.119));b=wrist+V((j*.32,.062,.138))
        ram(a,b,.14,grey)
        hose([a+V((.071*j,.327,0)),a.lerp(b,.31)+V((.087*j,.429,0)),a.lerp(b,.73)+V((.23*j,.364,0)),b+V((.057*j,.193,-.118))],.061,black)
    v=elbow-wrist
    q=V((0,0,1)).rotation_difference(v.normalized())
    def mount(local):return wrist+q@V(local)
    def housing(local,dim,mt,b=.03):box(mount(local),dim,mt,b,q,'Forearm panel')
    housing((0,0,.706),(.974,.803,1.196),iron,.101)
    housing((0,-.109,.748),(.981,.784,1.069),orange,.081)
    housing((0,-.139,.293),(1.014,.816,.231),navy,.046)
    housing((.031,-.503,.812),(.641,.113,.739),navy if s<0 else ivory,.051)
    housing((.037,-.574,.837),(.44,.058,.54),iron,.033)
    for j in range(4):
        housing((.034,-.614,.672+.102*j),(.352,.062,.048),black,.009)
    for j in [-1,1]:
        ram(mount((.424*j,-.356,1.183)),mount((.433*j,-.41,.327)),.078,iron)
        for z in [.555,1.136]:bolt(mount((.236*j,-.563,z)),.023,q@front)
    for k in range(4):housing((s*.49,.033,.526+k*.152),(.144,.528,.083),grey,.013)
    for k in range(3):
        housing((s*.504,-.143,1.106+k*.053),(.157,.324,.033),black if k!=1 else gold,.004)
    for j in [-1,1]:
        housing((j*.416,-.507,.734),(.057,.113,.711),black,.01)
        housing((j*.414,-.514,.477),(.087,.136,.112),grey,.009)
        for k in [-1,1]:bolt(mount((j*.419,-.561,.742+.273*k)),.021,q@front)
        hose([mount((.468*j,.147,1.104)),mount((.582*j,.211,.957)),mount((.592*j,.215,.519)),mount((.451*j,.163,.31))],.038,black)
    disc(wrist,.349,.318,iron,v,48,.018)
    for j in range(6):disc(wrist+v.normalized()*(j*.046-.142),.355,.026,nickel if j in [0,5] else black,v,44,.005)
    hand=joint(code+'  /  Recovery hand',wrist,fore,arm)
    wx,wy,wz=wrist
    box((wx,wy-.036,wz-.338),(.766,.469,.611),black,.089,name='Palm')
    slab(wx,wz-.317,.662,.441,wy-.316,.162,navy,.039,.119,'Metacarpal shield')
    hub((wx,wy-.343,wz-.303),front,.177,grey)
    for j in range(4):
        x=wx+(j-1.5)*.192
        zz=wz-.58+.032*abs(1.5-j)
        disc((x,wy-.076,zz),.139,.179,iron,right,28,.01)
        curl=(.09+.046*j if s<0 else .244-.014*j)
        a=V((x,wy-.086,zz))
        v=V(((j-1.5)*.038,-.022,-.289))
        q1=a+v;q2=q1+V(((j-1.5)*.022,-curl,-.222 if s<0 else -.121))
        q3=q2+V((0,-.192,-.042 if s<0 else .124))
        for k,(u,w) in enumerate([(a,q1),(q1,q2),(q2,q3)]):
            beamseg(u,w,.155-k*.009,.178-k*.013,iron if k!=2 else grey,.019,'Finger segment')
            disc(w,.097-.009*k,.169-.009*k,black,right,24,.011)
            disc(w,.05,.181-.009*k,copper,right,16,.005)
        beamseg(a+front*.11,q1+front*.112,.128,.037,grey,.009,'Finger plating')
    a=wrist+V((-s*.335,-.057,-.232))
    q1=a+V((-s*.209,-.141,-.212))
    q2=q1+V((s*.056,-.212,-.233))
    for v,w in [(a,q1),(q1,q2),(q2,q2+V((s*.174,-.036,-.067)))]:
        beamseg(v,w,.237,.199,iron,.03,'Opposed thumb')
        disc(v,.134,.228,grey,right,28,.013)
    hand.rotation_euler=(.151 if s<0 else -.182,-.19*s,-s*.442)
    if s<0:fore.rotation_euler.x=-.122
chest.rotation_euler=(.085,.026,-.072)
head.rotation_euler=(.094,-.052,.427)
head.scale=(.928,.963,.967)
