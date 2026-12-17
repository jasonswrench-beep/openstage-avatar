# SPDX-License-Identifier: Apache-2.0
"""Frame-matched motion comparison with a single unmodified audio track."""
from pathlib import Path
from PIL import Image,ImageDraw
import json,subprocess as sp,tempfile
from lesson09 import font,NAVY,LIGHT,MINT
from compare_v8 import audio_hash
from runner12 import digest
import bench

OLD=Path('build/v19/long')
NEW=Path('build/v22/long')
def compare(output,before_dir=OLD,after_dir=NEW,labels=(('Previous','19'),('Revised','22')),
            crops=('864:1008:48:66','864:1008:48:66'),height=840):
    if output.exists():raise FileExistsError(output)
    for item in ['poses.txt','speaker.srt','timing.json']:
        if digest(before_dir/item)!=digest(after_dir/item):raise ValueError('Different input '+item)
    before=before_dir/'speaker.mp4'
    after=after_dir/'speaker.mp4'
    if audio_hash(before)!=audio_hash(after):raise ValueError('Different audio')
    m=json.loads((after_dir/'manifest.json').read_text())
    with tempfile.TemporaryDirectory(dir=output.parent) as d:
        label=Path(d)/'strip.png'
        file=Path(d)/'compare.mp4'
        strip=Image.new('RGB',(1440,80),NAVY)
        draw=ImageDraw.Draw(strip)
        for j,(text,tag) in enumerate(labels):
            x=720*j
            draw.text((x+26,39),text,anchor='lm',font=font(31,True),fill=LIGHT)
            draw.text((x+690,40),'OPENSTAGE   /   '+tag,anchor='rm',font=font(20,True),fill=MINT)
        draw.line((720,18,720,62),fill='#475f74',width=2)
        strip.save(label)
        graph=';'.join([f'[{j}:v]crop={crops[j]},scale=720:{height}:flags=lanczos,setsar=1[v{j}]' for j in range(2)]+
                       ['[v0][v1]hstack=shortest=1[pair]','[2:v][pair]vstack,format=yuv420p[v]'])
        sp.run(['ffmpeg','-v','error','-xerror','-i',before,'-i',after,'-framerate','30','-i',label,'-i',after_dir/'speaker.srt',
                '-filter_complex_threads','4','-filter_complex',graph,'-map','[v]','-map','1:a:0','-map','3:s:0',
                '-c:v','libx264','-preset','veryfast','-crf','17','-threads','6','-c:a','copy','-c:s','mov_text',
                '-metadata:s:s:0','language=eng','-movflags','+faststart',file],check=True)
        print(bench.check(file,m['samples']/24000,30,m['frames']))
        if audio_hash(file)!=audio_hash(before):raise ValueError('Audio changed')
        file.rename(output)
if __name__=='__main__':compare(Path('OpenStage_22_Comparison.mp4'))
