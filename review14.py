# SPDX-License-Identifier: Apache-2.0
"""Re-use the previous comparison's saved reference panel, audio and cut times."""
from pathlib import Path
import subprocess as sp
from PIL import Image,ImageDraw
from lesson09 import font,NAVY,MINT,LIGHT,GREY
from compare_v8 import CUTS,cmd
import bench

def review(folder,dst,expressive=False):
    if dst.exists():raise FileExistsError(dst)
    files=[]
    for k,(actor,a,b,cue) in enumerate(CUTS):
        pic=Image.new('RGB',(1620,130),NAVY)
        d=ImageDraw.Draw(pic)
        d.text((22,12),cue,font=font(30,True),fill=LIGHT)
        d.text((1590,20),f'{k+1:02}   /   06     SHARED AUDIO',anchor='ra',font=font(20,True),fill=MINT)
        labels=[('OpenStage 15','Conversational'),('OpenStage 16','Expressive')] if expressive else [('OpenStage 08','Previous motion'),('OpenStage 15','New motion')]
        for j,(name,tag) in enumerate(labels+[('HeyGen','Reference')]):
            x=j*540
            d.rectangle((x,68,x+539,129),fill='#115F58' if j==1 else '#203951')
            d.text((x+20,80),name,font=font(25,True),fill=LIGHT)
            d.text((x+516,86),tag,anchor='ra',font=font(19),fill='#e7f6fa')
        strip=folder/f'cue{k}.png'
        pic.save(strip)
        row=folder/f'row{k}.mov'
        crop='720:720:120:174' if actor=='woman' else '742:742:110:146'
        chain=['[0:v]split=2[orig][ref]','[orig]crop=540:540:540:130[prev]',
               '[ref]crop=540:540:1080:130[ref2]',
               f'[1:v]trim=start_frame={a%30}:end_frame={a%30+b-a},setpts=PTS-STARTPTS,crop={crop},scale=540:540:flags=lanczos,setsar=1[cur]',
               '[prev][cur][ref2]hstack=inputs=3:shortest=1[faces]',
               '[2:v][faces]vstack,format=yuv420p[v]']
        previous='v15' if expressive else 'v8'
        cmd('-i',f'build/{previous}/row{k}.mov','-ss',str(a//30),'-i',folder/actor/'speaker.mp4',
            '-framerate','30','-i',strip,'-filter_complex',';'.join(chain),
            '-map','[v]','-map','0:a','-c:v','libx264','-crf','16','-preset','veryfast',
            '-threads','5','-c:a','copy',row)
        files.append(row)
    cuts=folder/'cuts.txt'
    cuts.write_text(''.join(f"file '{r.name}'\n" for r in files))
    cmd('-f','concat','-safe','1','-i',cuts,'-c:v','copy','-c:a','aac','-b:a','160k','-movflags','+faststart',dst)
    n=sum(b-a for _,a,b,_ in CUTS)
    print(bench.check(dst,n/30,30,n))

if __name__=='__main__':
    import sys
    if '--expressive' in sys.argv:
        review(Path('build/v16'),Path('OpenStage_16_Review.mp4'),True)
    else:review(Path('build/v15'),Path('OpenStage_15_Review.mp4'))
