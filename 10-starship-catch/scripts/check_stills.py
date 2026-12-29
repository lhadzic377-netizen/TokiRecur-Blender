from pathlib import Path
import json
import subprocess
from PIL import Image, ImageStat

root = Path(__file__).resolve().parents[1]
shots = json.loads((root/'cache/checkpoint-stills.json').read_text())
lengths = dict(A=120,B=108,C=132,D=120)
assert len(shots)==4 and {s['shot'] for s in shots}==set(lengths)
sheet = Image.new('RGB',(1920,1080))
for row in shots:
    shot = row['shot']
    i = 'ABCD'.index(shot)
    with Image.open(row['png']) as im:
        assert im.size==(3840,2160)
        im.load()
        small = im.convert('RGB').resize((960,540),Image.Resampling.LANCZOS)
        assert ImageStat.Stat(small.convert('L')).stddev[0]>4
        sheet.paste(small,(i%2*960,i//2*540))
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',row['exr'],'-frames:v','1','-f','null','-'],check=True)
    print(shot,row['seconds'],row['exr_bytes'])
sheet.save(root/'preview/checkpoint.jpg',quality=94)
print('Weighted GPU estimate, hours:',sum(r['seconds']*lengths[r['shot']] for r in shots)/3600)
print('Largest EXR x 480, GB:',max(r['exr_bytes'] for r in shots)*480/1e9)
