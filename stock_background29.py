# SPDX-License-Identifier: Apache-2.0
"""Measure background stability alongside the jaw on a stock Expressive take."""
from pathlib import Path
import argparse,subprocess as sp,json
import numpy as np
from PIL import Image,ImageOps
import stock29,runner12

def inspect(profile,take,source):
    sig=stock29.signature(profile)
    if runner12.digest(source)!=sig['source_sha256']:raise ValueError('Source has changed')
    m=stock29.read(take/'manifest.json')
    if not runner12.verified(take,m['key']):raise ValueError('Render output has changed')
    for label,name in [('fit','fit.json'),('profile','profile.txt'),('skin','skin.rgb')]:
        if m['spec']['inputs'][label]!=sig['files'][name]:raise ValueError('Wrong render for this fit')
    info=stock29.read(profile/'fit.json')
    w,h,x,y=info['crop']
    s=info['scale']
    mx,my=info['points'][3]
    with Image.open(source) as im:
        image=ImageOps.exif_transpose(im)
        if 'A' not in image.getbands():raise ValueError('A cutout with an alpha channel is required.')
        alpha=image.getchannel('A')
        # Project the source alpha into the rest camera at the output resolution.
        mask=np.asarray(alpha.transform((960,1192),Image.Transform.AFFINE,
            (w/960/s,0,mx+(x-589)/s,0,h/1192/s,my+(y-796)/s),Image.Resampling.BILINEAR))
    lip=round((796-y)*1192/h)
    top=2*((lip-16)//2)
    tiles={}
    for side,a in [('left',mask),('right',mask[:,::-1])]:
        for r in range(4,101,12):
            # Include wisps and translucent hair. Keep 24 pixels of clearance.
            edge=np.flatnonzero(a[top+r-4:top+r+12,:480].max(axis=0)>2)
            if not edge.size or edge[0]<36:continue
            col=int(edge[0])-32
            x0=col if side=='left' else 960-col-8
            tiles[side,x0,r]=[]
    with sp.Popen(['ffmpeg','-v','error','-xerror','-threads','3','-i',take/'speaker.mp4',
                   '-vf',f'crop=960:112:0:{top},format=gray','-f','rawvideo','-'],stdout=sp.PIPE) as proc:
        for i in range(m['frames']):
            frame=np.frombuffer(proc.stdout.read(960*112),np.uint8).reshape(112,960)
            for (_,x0,r),values in tiles.items():
                values.append(float(frame[r:r+8,x0:x0+8].mean()))
        if proc.stdout.read() or proc.wait():raise ValueError('Unexpected frame count or decode error')
    results={}
    for side in ('left','right'):
        boxes=[dict(x=xx,y=r+top,range=float(np.ptp(seq)),first_second_region=float(np.ptp(seq[18:56])))
               for (name,xx,r),seq in tiles.items() if side==name]
        worst=max((b['range'] for b in boxes),default=None)
        status='unmeasured' if len(boxes)<3 else ('inspect' if worst>=5 else 'pass')
        results[side]=dict(tiles=boxes,peak_range=worst,status=status)
    return dict(id=profile.name,frames=m['frames'],sides=results)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('profile','take','source'):p.add_argument(key,type=Path)
    args=p.parse_args()
    result=inspect(args.profile,args.take,args.source)
    print(json.dumps(result,indent=2))
    if any(side['status']!='pass' for side in result['sides'].values()):raise SystemExit(1)
