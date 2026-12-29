from wood import *
import cv2
base=TMP/'basis'
z=cv2.imread(str(base/'depth.png'),-1)[:,:,0]*np.float32(16/65535)
logs=z[548:780,720:1260]
assert z.shape==(1080,1920) and 6.<np.median(logs[logs>0])<9.
assert 2.6<np.median(z[1070])<3.7
np.save(base/'depth.npy',np.where(z>.2,z,16.))
