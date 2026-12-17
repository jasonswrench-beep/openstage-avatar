# SPDX-License-Identifier: Apache-2.0
"""Check selected portraits on the same 21-second take, without changing speech or crop timing."""
import argparse,csv,json,subprocess as sp
from pathlib import Path
from PIL import Image,ImageDraw
from lesson09 import NAVY,MINT,LIGHT,font
from fit08 import fit
from runner12 import run
from compare_v8 import audio_hash
import bench

BASE=Path('build/v19')
PROFILES=Path('build/v18')
IDS=(11,25,49,54,56,60)
def render(source):
    with (PROFILES/'screen/screen.csv').open(encoding='utf-8-sig') as f:
        rows={int(r['index']):r for r in csv.DictReader(f)}
    for i in IDS:
        row=rows[i]
        if row['screen']!='candidate':raise ValueError('Screen changed, review portraits again')
        profile=PROFILES/f'face{i}'
        if not profile.exists():fit(source/Path(row['photo']).name,profile)
        run('man',Path('build/v9/listen_b'),BASE/f'portrait{i}',profile)

def export(out):
    if out.exists():raise FileExistsError(out)
    args=[]
    graph=[]
    tag=Image.new('RGB',(1920,96),NAVY)
    d=ImageDraw.Draw(tag)
    d.text((32,45),'OpenStage   /   Expressive delivery',font=font(35,True),fill=LIGHT,anchor='lm')
    d.text((1880,45),'SIX PORTRAITS     /     ONE VOICE     /     30 FPS',font=font(24,True),fill=MINT,anchor='rm')
    tag.save(BASE/'transfer.png')
    hashes=set()
    for k,i in enumerate(IDS):
        src=BASE/f'portrait{i}/speaker.mp4'
        hashes.add(audio_hash(src))
        args+=['-i',src]
        info=json.loads((PROFILES/f'face{i}/fit.json').read_text())
        w,h,x,y=info['crop']
        # Keep the lips at 60% of the panel height across camera scales.
        top=round(((796-y)*1192/h-442)/2)*2
        top=min(454,max(0,top))
        graph.append(f'[{k}:v]crop=960:738:0:{top},scale=640:492:flags=lanczos,setsar=1[v{k}]')
    if len(hashes)!=1:raise ValueError('Audio mismatch')
    graph+=['[v0][v1][v2][v3][v4][v5]xstack=inputs=6:layout=0_0|640_0|1280_0|0_492|640_492|1280_492[grid]',
            '[6:v][grid]vstack,format=yuv420p[v]']
    sp.run(['ffmpeg','-v','error','-xerror',*args,'-framerate','30','-i',BASE/'transfer.png',
            '-i',BASE/'portrait11/speaker.srt','-filter_complex_threads','4','-filter_complex',';'.join(graph),
            '-map','[v]','-map','0:a:0','-map','7:s:0','-c:s','mov_text','-metadata:s:s:0','language=eng',
            '-c:a','copy','-c:v','libx264','-threads','6','-crf','17','-preset','veryfast','-movflags','+faststart',out],check=True)
    if audio_hash(out) not in hashes:raise ValueError('Exported soundtrack changed')
    print(bench.check(out,21.4,30,642))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    a=p.parse_args()
    render(a.source)
    export(Path('OpenStage_19_Portraits.mp4'))
