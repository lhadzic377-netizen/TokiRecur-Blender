from wood import *
import cv2,sys,subprocess
mode=sys.argv[1]
take=np.load(TMP/mode/'take.npz')
f=take['film'][...,0]
color=np.stack([f*18,f*5.1,f*.95],-1)
rgb=np.uint8(255*(1-np.exp(-color))**.46)
dest=TMP/f'{mode}.mp4'
n,h,w=rgb.shape[:3]
subprocess.run(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r','30','-i','-','-vf','scale=560:520','-c:v','libx264','-crf','14','-pix_fmt','yuv420p',str(dest)],input=rgb.tobytes(),check=True)
frames=[8,12,16,20,60,90,109,120,130,150,180,230]
montage=np.concatenate([np.concatenate(rgb[frames[k:k+4]],1) for k in range(0,len(frames),4)])
cv2.imwrite(str(ROOT/'preview'/f'{mode}.jpg'),cv2.resize(montage[:,:,::-1],(1344,936)))
distances=take['lights'][:,1]
print('Centroid at rest, gust, recovery:',[distances[a:b].mean() for a,b in [(1,80),(112,130),(180,215)]])
print('Height where integrated energy > .01 [m]:',np.percentile((h-np.argmax(f.max(2)>.01,axis=1))*take['dx'],[5,50,95,100]))
print('Temporal steps, seam and p05/50/95:',np.abs(f[0]-f[-1]).mean(),np.percentile(abs(np.diff(f,axis=0)).mean((1,2)),[5,50,95]))
