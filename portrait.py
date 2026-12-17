# SPDX-License-Identifier: Apache-2.0
import sys, subprocess, os
from pathlib import Path
from PIL import Image,ImageOps
import numpy as np,bench
from performance import fps
def generate(path,sample=False):
    out=Path('build');out.mkdir(exist_ok=True)
    with Image.open(path) as im:
        face=ImageOps.exif_transpose(im).convert('RGB')
        if face.size!=(1199,1489):raise ValueError("This rig expects IMG_3382 2.JPG at 1199x1489")
        (out/'actor.rgb').write_bytes(np.pad(np.asarray(face),((0,1),(0,1),(0,0)),mode='edge').tobytes())
    poses=out/'performance.txt'
    track=np.loadtxt(poses)
    exe=out/('portrait.exe' if os.name=='nt' else 'portrait')
    subprocess.run(['rustc','--edition=2021','-O','portrait.rs','-o',exe],check=True)
    if sample:
        ids=[0,12,29,53,57,65,68,75,87,101,122,141,170,271,389,572,607,759,870,1010,1234,1476,1501,1535]
        print([(k,*np.round(track[k,:2],1)) for k in ids])
        poses=out/'sample.txt';np.savetxt(poses,track[ids])
        tail=['-vf','crop=624:628:278:392,scale=300:-2,tile=6x4','-frames:v','1',out/'faces.png']
    else:
        tail=['-i','OpenStage_Diction.wav','-map','0:v','-map','1:a','-vf','split=2[base][patch];[patch]crop=312:168:432:722,gblur=sigma=1.05[lips];[base][lips]overlay=432:722:format=rgb,scale=960:1192:flags=lanczos,format=yuv420p',
              '-c:v','libx264','-preset','veryfast','-crf','16','-threads','5','-c:a','aac','-b:a','160k','-movflags','+faststart','OpenStage_Diction_Baseline.mp4']
    with subprocess.Popen([exe,out/'actor.rgb',poses],stdout=subprocess.PIPE) as worker:
        try:
            subprocess.run(['ffmpeg','-y','-v','error','-xerror','-f','rawvideo','-pix_fmt','rgb24','-s','1200x1490','-framerate',str(fps),'-i','pipe:0']+tail,stdin=worker.stdout,check=True)
        finally:
            worker.stdout.close()
            if worker.wait():raise RuntimeError('Renderer failed')
    if not sample:
        print(bench.check('OpenStage_Diction_Baseline.mp4',52.185,fps,len(track)))
if __name__=='__main__':generate(sys.argv[1],'--sample' in sys.argv)

