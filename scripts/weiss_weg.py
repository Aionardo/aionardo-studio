# usage: weiss_weg.py <png> fx,fy [fx,fy ...]  -> flood-fills light region at each seed (fractions of size) to alpha 0
import sys, numpy as np
from PIL import Image
from scipy import ndimage
p=sys.argv[1]; im=np.array(Image.open(p).convert('RGBA')).astype(int)
h,w=im.shape[:2]; rgb=im[...,:3]
for s in sys.argv[2:]:
    fx,fy=map(float,s.split(',')); x,y=int(fx*w),int(fy*h)
    c=rgb[y,x]; d=np.abs(rgb-c).max(-1)
    m=(d<38)&(im[...,3]>0)
    lab,_=ndimage.label(m); k=lab[y,x]
    if k==0: print('seed not light', s, c); continue
    reg=lab==k; reg=ndimage.binary_dilation(reg,iterations=1)&(np.abs(rgb-c).max(-1)<70)
    im[reg,3]=0; print(s,'color',c.tolist(),'px',int(reg.sum()),f'{reg.mean():.1%}')
Image.fromarray(im.astype(np.uint8)).save(p)
