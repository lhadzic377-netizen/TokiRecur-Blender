import vessel as V
from vessel import *
def fuselage(stations,c):
    from scipy.interpolate import PchipInterpolator
    a=np.asarray(stations)
    x=np.linspace(a[0,0],a[-1,0],84)
    z,w,h=PchipInterpolator(a[:,0],a[:,1:])(x).T[:,:,None]
    t=np.arange(56)*2*pi/56
    wrap(np.stack([x[:,None]+t*0,w*np.cos(t),z+h*np.sin(t)],2),c,True)
def foil(rows,c):
    u=np.arange(42)*pi/21
    wrap([np.stack([x+w*np.cos(u),u*0+y,z+h*np.sin(u)],1) for y,x,z,w,h in rows],c,True)
V.group='Center aircraft'
fuselage([(-8.7,.97,.15,.16),(-6.9,.77,.533,.618),(-4,.33,1.13,1.34),(1.,0,1.53,1.52),(5.,.059,1.395,1.452),(7.63,-.041,1.01,.997),(8.45,-.2,.09,.094)],light)
ball(5.81,0,.771,1.83,1.342,.778,blue,40)
for s in [-1,1]:
    line((7.46,.113*s,.863),(6.53,.186*s,1.512),.041,hull)
    line((6.97,.921*s,.776),(6.21,1.069*s,1.285),.043,hull)
    foil([(0,.616,1.285,2.52,.322),(s*4.46,.57,1.206,1.946,.243),(s*12.32,.271,1.32,.947,.089)],light)
    foil([(0,-7.13,1.08,1.18,.189),(s*5.51,-7.53,1.04,.81,.08)],steel)
    for dy in [2.21,4.772]:
        wrap([rect(-7.15,s*dy,.19,1.981,.151),rect(-7.687,s*dy,3.111,1.217,.083)],hull)
    ball(1.42,s*4.16,.551,2.75,.749,.81,steel,32)
    line((3.75,s*4.16,.574),(4.56,s*4.16,.574),.588,black,32,.158)
    line((-3.379,s*.999,1.13),(-2.51,s*1.43,3.18),.131,light,8)
    line((-.614,s*1.112,1.35),(-1.69,s*1.424,3.164),.137,hull)
ball(-2.14,0,3.26,3.459,3.459,.489,light,54)
pole(-2.14,0,3.132,.18,3.443,edge,54)
save('Twin')
V.group='Air screws'
for k in range(8):
    a=k*pi*.25
    def p(u,v,x):return [x,u*cos(a)-v*sin(a),u*sin(a)+v*cos(a)]
    wrap([[p(.142,-.13,i),p(1.92,-.128,i),p(2.04,.022,i),p(.611,.189,i)] for i in [-.038,.038]],rubber)
    line(p(1.854,0,0),p(2.02,0,0),.068,ochre)
save('Spinner')
V.group='Helicopter'
fuselage([(-10.38,1.82,.089,.181),(-8.881,1.621,.291,.376),(-4.01,.823,.467,.686),(-2.13,.219,1.13,1.31),(2.381,.16,1.326,1.438),(4.619,-.16,1.096,.94),(5.661,-.493,.272,.43)],steel)
ball(3.923,0,.537,1.681,1.266,1.01,blue,36)
line((5.415,0,.181),(4.43,0,1.58),.067,steel)
for sign in (-1,1):
    y=sign*1.26
    for x in [-1.018,.096,1.51,2.427]:
        box(x,y,.424,.853,.131,.747,blue,.058)
    line((4.81,sign*.998,.01),(4.03,sign*.944,1.313),.065,hull)
    ball(.15,.729*sign,1.494,2.216,.483,.573,hull,27)
    line((2.314,y,-.496),(2.177,sign*1.773,-1.354),.102,hull)
    line((2.177,sign*1.595,-1.404),(2.177,sign*1.874,-1.404),.334,black,16)
foil([(-2.4,-8.917,1.23,.51,.096),(2.4,-8.917,1.23,.51,.096)],light)
wrap([rect(-9.211,0,1.51,1.413,.287),rect(-10.21,0,3.965,.796,.17)],hull)
pole(.343,0,1.47,1.43,.198,edge);pole(.343,0,2.762,.29,.564,hull)
line((-5.81,0,.369),(-5.81,0,-.408),.093,steel)
line((-5.81,-.21,-.419),(-5.81,.21,-.419),.263,rubber,16)
save('Heli')
V.group='Rotor'
for j in range(4):
    a=pi*j/2
    for r0,r1,c in [(.343,7.91,black),(7.91,8.154,cream if False else white)]:
        line((r0*cos(a),r0*sin(a),0),(r1*cos(a),r1*sin(a),.042*r1),.118,c,6)
save('Rotor')
