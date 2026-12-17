# SPDX-License-Identifier: Apache-2.0
"""Prepare the two specifically fitted benchmark photos, without modifying either original."""
from pathlib import Path
from PIL import Image,ImageOps
import numpy as np, argparse

def prepare(man,woman):
    Path('build/visual_speech').mkdir(exist_ok=True,parents=True)
    with Image.open(man) as src:
        a=ImageOps.exif_transpose(src).convert('RGB')
        if a.size!=(1199,1489): raise ValueError('Expected the original 1199 x 1489 male JPG')
        m=np.pad(np.asarray(a),((0,1),(0,1),(0,0)),mode='edge').tobytes()
    with Image.open(woman) as src:
        b=ImageOps.exif_transpose(src).convert('RGB')
        if b.size!=(1792,2688): raise ValueError('Expected the original 1792 x 2688 female PNG')
        w=b.resize((1365,2048),Image.Resampling.LANCZOS).crop((95,24,1295,1514)).tobytes()
    Path('build/actor.rgb').write_bytes(m)
    Path('build/visual_speech/skin.rgb').write_bytes(w)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('man',type=Path)
    ap.add_argument('woman',type=Path)
    args=ap.parse_args()
    prepare(args.man,args.woman)

