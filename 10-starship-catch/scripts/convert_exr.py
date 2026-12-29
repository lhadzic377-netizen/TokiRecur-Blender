"""Apply the scene's display transform to linear EXRs, streaming 16-bit frames to FFmpeg."""
import bpy
import os
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
scene = bpy.context.scene
settings = scene.render.image_settings
settings.file_format = 'PNG'
settings.color_mode = 'RGB'
settings.color_depth = '16'
settings.compression = 0
test = os.environ.get('ENCODER_TEST') == '1'
inputs = ([root/'preview/probe-3840x2160-f0285-s032.png'] if test else
          [root/f'renders/frames/frame_{frame:04d}.exr' for frame in range(1,481)])
if not all(p.is_file() for p in inputs):
    raise FileNotFoundError('Incomplete 4K frame sequence')
folder = root/('cache' if test else 'renders')
prefix = 'encoder-test' if test else 'starship-catch-4k'
master = folder/(prefix+'-master.mov')
mp4 = folder/(prefix+'.mp4')
common = ['-an','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709']
cmd = ['ffmpeg','-nostdin','-v','error','-xerror','-y','-f','image2pipe','-framerate','24',
       '-c:v','png','-i','pipe:0',*common,
       '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv422p10le',
       '-c:v','prores_ks','-profile:v','3','-vendor','apl0',str(master),
       *common,'-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
       '-c:v','libx264','-preset','slow','-crf','16','-profile:v','high','-level','5.1',
       '-movflags','+faststart',str(mp4)]
with tempfile.TemporaryDirectory(dir=folder) as tmp, subprocess.Popen(cmd,stdin=subprocess.PIPE) as encoder:
    png = Path(tmp)/'frame.png'
    for n,src in enumerate(inputs,1):
        subprocess.run(['bash',str(root/'scripts/disk_guard.sh')],check=True,stdout=subprocess.DEVNULL)
        image = bpy.data.images.load(str(src),check_existing=False)
        try:
            if tuple(image.size) != (3840,2160):
                raise ValueError(f'Invalid dimensions: {src}')
            image.save_render(str(png),scene=scene)
        finally:
            bpy.data.images.remove(image)
        encoder.stdin.write(png.read_bytes())
        if n%24==0:
            print('Converted',n,flush=True)
    encoder.stdin.close()
    if encoder.wait():
        raise RuntimeError('FFmpeg export failed')
print('Encoded',len(inputs),'frames',master,mp4)
