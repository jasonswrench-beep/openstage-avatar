# SPDX-License-Identifier: Apache-2.0
"""Make a synchronized review of six to eight presenters with one audio track."""
from pathlib import Path
import argparse,json,subprocess as sp
from tempfile import TemporaryDirectory
from PIL import Image,ImageDraw
import bench,runner12
from lesson09 import font,NAVY,MINT,LIGHT,CORAL
from compare_v8 import audio_hash

def export(profiles,reading,cache,out):
    count=len(profiles)
    if not 6<=count<=8 or len(set(profiles))!=count:raise ValueError('Select six to eight different profiles.')
    cols=3 if count==6 else 4
    cell=1920//cols
    cw,ch=(960,810) if count==6 else (848,954)
    if out.exists():raise FileExistsError(out)
    args=[]
    graph=[]
    badge=Image.new('RGBA',(1920,1080))
    draw=ImageDraw.Draw(badge)
    hashes=set()
    for k,folder in enumerate(profiles):
        info=json.loads((folder/'fit.json').read_text(encoding='utf8'))
        w,h,x,y=info['crop']
        key=runner12.describe('man',reading,folder,1.,runner12.DEFAULT_PROJECTION)[0]
        take=cache/('take'+folder.name.removeprefix('stock-'))
        runner12.run('man',reading,take,folder)
        if not runner12.verified(take,key):raise ValueError('Stale review render')
        m=json.loads((take/'manifest.json').read_text())
        if m['leaks'] or m['flags']:raise ValueError(f"Inspect contact events for {folder.name}.")
        hashes.add((audio_hash(take/'speaker.mp4'),runner12.digest(take/'speaker.srt'),m['frames'],m['samples']))
        if k==0:captions=take/'speaker.srt'
        args+=['-threads','2','-i',take/'speaker.mp4']
        top=max(0,min(1192-ch,round(((796-y)*1192/h-.625*ch)/2)*2))
        graph.append(f'[{k}:v]crop={cw}:{ch}:{(960-cw)//2}:{top},scale={cell}:540:flags=lanczos,setsar=1[v{k}]')
        tx=cell*(k%cols)+14
        ty=540*(k//cols)+14
        draw.rounded_rectangle((tx,ty,tx+118,ty+38),radius=9,fill=NAVY)
        draw.text((tx+59,ty+18),info['name'],font=font(21,True),fill=MINT,anchor='mm')
    if len(hashes)!=1:raise ValueError('Timings or narration differ.')
    sound,_,frames,samples=hashes.pop()
    inputs=''.join(f'[v{i}]' for i in range(count))
    layout='|'.join(f'{i%cols*cell}_{i//cols*540}' for i in range(count))
    graph+=[f'{inputs}xstack=inputs={count}:layout={layout}:fill=black[grid]',
            f'[grid][{count}:v]overlay=0:0,format=yuv420p[v]']
    with TemporaryDirectory(dir=out.parent) as tmp:
        labels=Path(tmp)/'numbers.png'
        if count==7:
            draw.rectangle((1440,540,1920,1080),fill=NAVY)
            for k,height in enumerate([16,29,50,35,20]):
                xx=1478+k*10
                draw.rounded_rectangle((xx,607-height//2,xx+6,607+height//2),radius=3,fill=MINT if k!=2 else CORAL)
            draw.text((1544,606),'OpenStage Avatar',font=font(30,True),fill=LIGHT,anchor='lm')
            draw.line((1478,666,1882,666),fill='#32455C',width=2)
            draw.text((1478,714),'PRESENTER REVIEW    /    29',font=font(21,True),fill=MINT)
            draw.multiline_text((1475,762),'Expressive\ndelivery',font=font(64,True),fill=LIGHT,spacing=0)
            draw.text((1478,995),'Same narration   /   30 fps',font=font(26),fill=MINT)
        badge.save(labels)
        movie=Path(tmp)/'proof.mp4'
        sp.run(['ffmpeg','-v','error','-xerror',*args,'-framerate','30','-i',labels,'-i',captions,
                '-filter_complex_threads','4','-filter_complex',';'.join(graph),
                '-map','[v]','-map','0:a:0','-map',f'{count+1}:s:0','-c:s','mov_text','-metadata:s:s:0','language=eng',
                '-c:a','copy','-c:v','libx264','-threads','6','-crf','17','-preset','veryfast','-movflags','+faststart',movie],check=True)
        if audio_hash(movie)!=sound:raise ValueError('Soundtrack changed')
        print(bench.check(movie,samples/24000,30,frames))
        movie.rename(out)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('profiles',type=Path,nargs='+')
    p.add_argument('--reading',type=Path,default=Path('build/v9/listen'))
    p.add_argument('--cache',type=Path,default=Path('build/stock-reels'))
    a=p.parse_args()
    export(a.profiles,a.reading,a.cache,a.out)
