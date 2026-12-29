from flight import *
import sys,subprocess,time as watch
sys.path[:0]=[str(P/'lib'),str(P.parents[1]/'Blackout/py')]
import moderngl as gl
import OpenEXR,cv2
from PIL import Image,ImageDraw
cv2.setNumThreads(3)
full='master' in sys.argv or 'sample' in sys.argv
W,H=(3840,2160) if full else (1280,720)
G=gl.create_standalone_context(backend='egl',require=430)
print(G.info['GL_RENDERER'],flush=True)
def program(fragment):
    v='''#version 430
out vec2 uv;
void main(){uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(uv*2.-1.,0.,1.);}
'''
    return G.program(vertex_shader=v,fragment_shader='#version 430\n'+fragment)
exec(compile((P/'shading.py').read_text(),str(P/'shading.py'),'exec'))
def vol(raw,dtype='f1',repeat=False):
    n,k,m=raw.shape[:3]
    tex=G.texture3d((m,k,n),1 if raw.ndim==3 else raw.shape[3],np.ascontiguousarray(raw),dtype=dtype,alignment=1)
    tex.repeat_x=tex.repeat_y=tex.repeat_z=repeat;tex.filter=(gl.LINEAR,gl.LINEAR)
    return tex
def tex(raw,repeat=False):
    h,w,c=raw.shape
    g=G.texture((w,h),c,np.ascontiguousarray(raw.astype('f2')),dtype='f2')
    g.repeat_x=g.repeat_y=repeat;g.build_mipmaps();g.anisotropy=4
    return g
rng=np.random.default_rng(7931)
maps={'field':vol(np.load(cache/'Steam.npy',mmap_mode='r')),'steam':vol(np.load(cache/'Condensation.npy',mmap_mode='r')),
      'wind':vol(rng.integers(0,256,(96,96,96,3),dtype='uint8'),repeat=True)}
for name,file in [('pad','Pad'),('padLit','PadFire'),('hull','Stack'),('hullLit','StackFire')]:
    maps[name]=tex(OpenEXR.File(str(cache/(file+'.exr'))).channels()['RGBA'].pixels)
maps['dawn']=tex(cv2.imread(str(P.parent/'Gulf_dawn.hdr'),-1)[:,:,::-1],True)
lut=cv2.imread(str(cache/'AgX.png'),-1)[::-1,:,::-1].reshape(72,72,72,3)
maps['lut']=vol((lut.astype('f')/65535).astype('f2'),'f2')
for label in ['backCloud','frontCloud','imageIn']:
    size=(W,H) if label=='imageIn' else (W//2,H//2)
    a=G.texture(size,4,dtype='f2')
    a.repeat_x=a.repeat_y=False
    maps[label]=a
cloudfb=G.framebuffer([maps['frontCloud'],maps['backCloud']])
bodyfb=G.framebuffer([maps['imageIn']])
output=G.framebuffer([G.texture((W,H),4)])
passes=[]
for shader,fb in [(fog,cloudfb),(picture,bodyfb),(finish,output)]:
    for k,(label,texture) in enumerate(maps.items()):
        if label in shader:shader[label].value=k
    passes.append((shader,fb,G.vertex_array(shader,[])))
for j,g in enumerate(maps.values()):g.use(j)
K=np.load(cache/'keys.npy')
def draw(n):
    h,p,sx,sy,sz,w,x,y=K[n]
    params={'time':n/fps,'D':distance,'center':(x,y),'span':w,'bottom':h,'power':p,'scale':(sx,sy,sz),'pixels':(W,H)}
    for shader,fb,quad in passes:
        fb.use()
        for name,value in params.items():
            if name in shader:shader[name].value=value
        quad.render(vertices=3)
        if fb is bodyfb:maps['imageIn'].build_mipmaps()
    return np.frombuffer(output.read(components=3,alignment=1),np.uint8).reshape(H,W,3)[::-1]
if __name__=='__main__':
    start=watch.perf_counter()
    if 'sheet' in sys.argv:
        times=[.8,1.96,2.38,2.78,3.51,4.6,4.77,5.67,6.91,7.55,8.33,9.52,10.94,12.3,12.45,13.9,16.17,16.39,17.84,19.06]
        sheet=Image.new('RGB',(1680,5*256))
        pen=ImageDraw.Draw(sheet)
        for i,t in enumerate(times):
            f=Image.fromarray(draw(round(t*fps)))
            x=i%4*420;y=i//4*256
            sheet.paste(f.resize((418,235)),(x,y));pen.text((x+3,y+236),str(t))
            if i in [2,6,9,12,15,18]:f.save(cache/f'proof{i}.jpg',quality=95)
        sheet.save(cache/'shots.jpg',quality=96)
    else:
        pilot='sample' in sys.argv
        dest=cache/'Pilot.mp4' if pilot else P/'Ascent.mp4' if full else cache/'Proof.mp4'
        args=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-i',str(P/'Ascent.wav'),'-shortest','-c:v','libx264','-threads','16','-preset','fast' if full else 'veryfast','-crf','15','-vf','scale=out_color_matrix=bt709,format=yuv420p','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-c:a','aac','-b:a','320k','-movflags','+faststart',str(dest)]
        proc=subprocess.Popen(args,stdin=subprocess.PIPE)
        for n in range(5*fps,9*fps) if pilot else range(N):
            proc.stdin.write(draw(n).tobytes())
            if n%192==0:print(n,round(watch.perf_counter()-start,2),flush=True)
        proc.stdin.close();assert proc.wait()==0
    print('Elapsed',round(watch.perf_counter()-start,2))
