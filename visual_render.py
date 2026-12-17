# SPDX-License-Identifier: Apache-2.0
"""Render the second OpenStage comparison portrait at 30 fps."""
import sys,subprocess,os,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps
import bench
from visual_track import ROOT,FPS

def render(source,quick=False):
    with Image.open(source) as raw:
        im=ImageOps.exif_transpose(raw).convert('RGB')
        if im.size!=(1792,2688):raise ValueError('Expected the original 1792 x 2688 PNG')
        actor=im.resize((1365,2048),Image.Resampling.LANCZOS).crop((95,24,1295,1514))
        (ROOT/'skin.rgb').write_bytes(actor.tobytes())
    exe=ROOT/('second.exe' if os.name=='nt' else 'second')
    subprocess.run(['rustc','--edition=2021','-O','--cfg','second_portrait','portrait.rs','-o',exe],check=True)
    meta=json.loads((ROOT/'speech.json').read_text(encoding='utf8'))
    poses=ROOT/'poses.txt'
    data=np.loadtxt(poses)
    movie=Path('Visual_Speech.mp4')
    if quick:
        blink=int(np.argmax(data[:350,7]))
        ids=[0,blink-1,blink,blink+2,655,663,672,690,842,849,861,868,990,1003,1019,1038,1150,1166,1352,1549,1736,1739,1767,1771]
        poses=ROOT/'check.txt'
        np.savetxt(poses,data[ids])
        tail=['-vf','crop=600:558:294:435,scale=270:-2,tile=6x4','-frames:v','1',ROOT/'sample.png']
    else:
        tail=['-i','Visual_Speech.wav','-map','0:v','-map','1:a',
              '-vf','split=2[base][patch];[patch]crop=332:174:430:710,gblur=sigma=1.08[lips];[base][lips]overlay=430:710:format=rgb,scale=960:1192:flags=lanczos,format=yuv420p',
              '-c:v','libx264','-preset','veryfast','-crf','16','-threads','5','-c:a','aac','-b:a','160k','-movflags','+faststart',movie]
    with subprocess.Popen([exe,ROOT/'skin.rgb',poses],stdout=subprocess.PIPE) as worker:
        try:
            subprocess.run(['ffmpeg','-y','-v','error','-xerror','-f','rawvideo','-pix_fmt','rgb24','-s','1200x1490','-framerate',str(FPS),'-i','pipe:0']+tail,stdin=worker.stdout,check=True)
        finally:
            worker.stdout.close()
            if worker.wait():raise RuntimeError('Renderer failed')
    if not quick:print(bench.check(movie,meta['duration'],FPS,len(data)))
if __name__=='__main__':render(sys.argv[1],'--sample' in sys.argv)

