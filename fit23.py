# SPDX-License-Identifier: Apache-2.0
"""Calibrated 2:3 portrait for Studio 09. Retain the full camera field and head tilt."""
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw
from tempfile import TemporaryDirectory
import argparse, hashlib, json
import numpy as np

PROFILE = Path('build/v23/neutral')
DIGEST = '7347ba6cf26e63238ce39eaf1681dbd632c5916c87a58c06453643b62ee21b06'

def calibrate():
    # Measured in original 1792 x 2688 image coordinates, left to right.
    scale = .614
    def x(u): return 589 + (u - 924)*scale
    def y(v): return 796 + (v - 1394)*scale
    eyes = [x(735), y(1007), x(1094), y(992)]
    # The dark lip line slopes up at the right corner. Follow both edges
    # through the slight opening in the middle of the resting lips.
    pts = np.array([(782,1406),(791,1403),(812,1404),(830,1401),(861,1398),
                    (884,1397),(900,1395),(914,1393),(924,1394),(938,1393),
                    (954,1392),(980,1394),(1002,1393),(1028,1390),(1046,1387),
                    (1066,1380)])
    dx = np.arange(-120,121,6)
    seam = np.interp(589+dx,x(pts[:,0]),y(pts[:,1]))
    return np.r_[eyes, 142*scale*.96, y(1631), seam], scale

def fit(path,dest=PROFILE):
    if dest.exists(): raise FileExistsError(dest)
    raw = hashlib.sha256(path.read_bytes()).hexdigest()
    if raw != DIGEST: raise ValueError('Use the original Studio 09 PNG. These marks are specific to that portrait.')
    with Image.open(path) as image:
        source = ImageOps.exif_transpose(image).convert('RGB')
    if source.size != (1792,2688): raise ValueError('Unexpected dimensions')
    p, scale = calibrate()
    # A single uniform registration. Only the unused side margins extend past the photo.
    tex = source.transform((1200,1490),Image.Transform.AFFINE,
           (1/scale,0,924-589/scale,0,1/scale,1394-796/scale),Image.Resampling.BICUBIC)
    a = np.array(tex)
    a[:,:24] = a[:,24:25]
    a[:,1122:] = a[:,1121:1122]
    info = dict(source=path.name, sha256=raw, eyes=p[:4].tolist(), chin=p[5],
                lip_half_width=p[4], scale=scale, crop=[1020,1266,80,6], motion='soft-neutral')
    dest.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        d = Path(tmp)/'portrait'
        d.mkdir()
        (d/'skin.rgb').write_bytes(a.tobytes())
        np.savetxt(d/'profile.txt',p,fmt='%.4f')
        (d/'fit.json').write_text(json.dumps(info,indent=2),encoding='utf8')
        marks = ImageDraw.Draw(tex)
        for u,v in p[:4].reshape(2,2):
            marks.ellipse((u-16,v-16,u+16,v+16),outline='#32eed3',width=2)
        marks.line([(589+dx,v) for dx,v in zip(range(-120,121,6),p[6:]) if abs(dx)<=88],fill='#32eed3',width=1)
        marks.line((560,p[5],618,p[5]),fill='#32eed3',width=2)
        tex.crop((308,431,868,991)).save(d/'landmarks.png')
        d.rename(dest)
    return info

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original',type=Path)
    print(fit(parser.parse_args().original))
