# SPDX-License-Identifier: Apache-2.0
"""Three fresh automatic fits with no landmark edits."""
from fit08 import sample, OUT
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from compare_v8 import cmd
import argparse,bench
def trials(files):
    folders=[OUT/f'trial{i}' for i in range(3)]
    for photo,folder in zip(files,folders):
        sample(photo,folder)
    top=Image.new('RGB',(1620,110),'#0c1a2e')
    d=ImageDraw.Draw(top)
    def font(size,bold=False):
        return ImageFont.truetype('C:/Windows/Fonts/segoeui'+('b' if bold else '')+'.ttf',size)
    d.text((20,9),'OpenStage 08    /    Automatic portrait fitting',font=font(30,True),fill='white')
    d.text((1596,18),'ONE VOICE   /   THREE PORTRAITS',font=font(18,True),anchor='ra',fill='#82e3ce')
    for i,f in enumerate(files):
        d.text((20+540*i,65),f.stem,font=font(21,True),fill='#abebdd')
    top.save(OUT/'trial.png')
    args=[]
    for f in folders:args+=['-i',f/'preview.mp4']
    chain=';'.join(f'[{i}:v]crop=736:736:104:158,scale=540:540:flags=lanczos,setsar=1[v{i}]' for i in range(3))
    chain+=';[v0][v1][v2]hstack=inputs=3[three];[3:v][three]vstack,format=yuv420p[out]'
    dest='OpenStage_08_AutoFit.mp4'
    cmd(*args,'-framerate','30','-i',OUT/'trial.png','-filter_complex',chain,'-map','[out]','-map','0:a','-c:a','copy','-c:v','libx264','-preset','veryfast','-crf','16','-threads','5','-movflags','+faststart',dest)
    print(bench.check(dest,6.7,30,201))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('photos',type=Path,nargs=3)
    trials(ap.parse_args().photos)

