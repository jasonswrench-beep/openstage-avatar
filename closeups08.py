# SPDX-License-Identifier: Apache-2.0
"""Compare four straight-on portraits at their automatically chosen scale."""
import argparse
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from fit08 import sample,OUT
from compare_v8 import cmd
import bench
def compare(files):
    args=[]
    chains=[]
    for i,f in enumerate(files):
        folder=OUT/f'close{i}'
        sample(f,folder)
        args+=['-i',folder/'preview.mp4']
        chains.append(f'[{i}:v]scale=480:596:flags=lanczos,setsar=1[v{i}]')
    top=Image.new('RGB',(1920,98),'#0c1a2e')
    d=ImageDraw.Draw(top)
    def font(size,bold=False):
        return ImageFont.truetype('C:/Windows/Fonts/segoeui'+('b' if bold else '')+'.ttf',size)
    d.text((28,23),'OpenStage 08    /    Close-up fitting',font=font(35,True),fill='white')
    d.text((1892,32),'FOUR PORTRAITS     /     ONE PERFORMANCE',font=font(23,True),anchor='ra',fill='#82e3ce')
    top.save(OUT/'close.png')
    chains+=['[v0][v1][v2][v3]hstack=inputs=4[four]','[4:v][four]vstack,format=yuv420p[out]']
    dest='OpenStage_08_Closeups.mp4'
    cmd(*args,'-framerate','30','-i',OUT/'close.png','-filter_complex',';'.join(chains),'-map','[out]','-map','0:a','-c:a','copy','-c:v','libx264','-preset','veryfast','-crf','16','-threads','5','-movflags','+faststart',dest)
    print(bench.check(dest,6.7,30,201))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('photos',nargs=4,type=Path)
    compare(parser.parse_args().photos)

