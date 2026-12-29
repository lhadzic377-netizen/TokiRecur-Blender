import numpy as np,bpy
from pathlib import Path
P=Path(__file__).parent
s=bpy.context.scene
n=72
q=np.exp2(np.linspace(0,1,n,dtype='f')*16-8)-2**-8
b,g,r=np.meshgrid(q,q,q,indexing='ij')
image=bpy.data.images.new('Transform',n*n,n,alpha=True,float_buffer=True)
image.pixels.foreach_set(np.stack([r,g,b,np.ones_like(r)],axis=3).ravel())
s.render.image_settings.file_format='PNG'
s.render.image_settings.color_depth='16'
image.save_render(str(P/'cache/AgX.png'),scene=s)
print(s.view_settings.view_transform,s.view_settings.look,s.view_settings.exposure)
