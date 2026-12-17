# SPDX-License-Identifier: Apache-2.0
"""Local, opt-in background color for cutouts and simple studio photos."""
import numpy as np
from scipy import ndimage as ndi
from PIL import Image
import portraits24

COLORS={'Original':None,'White':'#ffffff','Light gray':'#e9eef1','Navy':'#0d1b30','Teal':'#10685c','Green screen':'#00ff00'}
UNSUITABLE='Could not separate a plain background safely. Try a transparent PNG or use Original.'

def plain(texture,crop):
    w,h,x,y=crop
    # Work at registered resolution and extend past the frame for head movement.
    l,t,r,b=max(0,x-22),max(0,y-22),min(texture.width,x+w+22),min(texture.height,y+h+22)
    a=np.asarray(texture.crop((l,t,r,b)),dtype=np.int16)
    corners=np.concatenate([a[:30,:30],a[:30,-30:]],axis=1)
    color=np.median(corners,axis=(0,1)).astype(np.int16)
    if np.max(np.abs(corners-color),axis=2).mean()>10:raise ValueError(UNSUITABLE)
    distance=np.max(np.abs(a-color),axis=2)
    seed=np.zeros_like(distance,bool)
    seed[:20,:20]=seed[:20,-20:]=True
    seed &= distance<14
    connected=ndi.binary_propagation(seed,mask=distance<32)
    if not .035<connected.mean()<.78:raise ValueError(UNSUITABLE)
    # Reject a likely leak into the face, including low-contrast subjects.
    if connected[460-t:865-t,466-l:714-l].any():raise ValueError(UNSUITABLE)
    strength=np.clip((32-distance.astype(np.float32))/18,0,1)*connected
    matte=ndi.gaussian_filter(strength,.85)
    mask=Image.new('L',texture.size)
    mask.paste(Image.fromarray(np.rint(255*matte).astype(np.uint8)),(l,t))
    return mask

class Background:
    def __init__(self,source,portrait,crop):
        self.photo=portrait.texture
        self.original=crop
        self.mask=None
        self.cutout=None
        if hasattr(source,'portrait_rgba'):
            # Transform premultiplied pixels so a transparent edge keeps its true color.
            scale=portrait.info['scale']
            mx,my=portrait.info['points'][3]
            self.cutout=source.portrait_rgba.transform(portraits24.SIZE,Image.Transform.AFFINE,
                (1/scale,0,mx-589/scale,0,1/scale,my-796/scale),Image.Resampling.BICUBIC)
    def apply(self,color):
        if color is None:return self.photo
        surface=Image.new('RGB',self.photo.size,color)
        if self.cutout is not None:
            surface.paste(self.cutout,mask=self.cutout.getchannel('A'))
            return surface
        if self.mask is None:self.mask=plain(self.photo,self.original)
        return Image.composite(surface,self.photo,self.mask)

