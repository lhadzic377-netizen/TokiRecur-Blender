from pathlib import Path
from PIL import Image
import cv2,numpy as np
P=Path(__file__).parent
for name,w,h in [('Liftoff',3840,2160),('Liftoff-Portrait',2160,3840)]:
    a=cv2.imread(str(P/(name+'.png')),cv2.IMREAD_UNCHANGED)
    assert a.dtype==np.uint16 and a.shape==(h,w,3)
    print(name,a.shape,a.dtype,'mean',np.round(a.mean((0,1))/65535,3),'contrast',np.round(a.std()/65535,3))
    assert a.std()>4800
    im=Image.open(P/(name+'.png'))
    im.load()
    im.thumbnail((1600,1440),Image.Resampling.LANCZOS)
    im.save(P/(name+'-preview.jpg'),quality=96,subsampling=0)
