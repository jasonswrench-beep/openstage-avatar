# SPDX-License-Identifier: Apache-2.0
"""Render uncompressed crops directly from the rig for regression review."""
from pathlib import Path
import os,subprocess as sp,sys
from PIL import Image,ImageDraw
import numpy as np
OUT=Path('build/v8')
OUT.mkdir(exist_ok=True,parents=True)
def grid(stage,actor):
    source=np.loadtxt('build/v5/'+actor+'_reference.txt')
    female=actor=='woman'
    frames=([1500,1504,1507,388,1292,1532] if female else [151,153,157,719,265,1050])
    frames+=[int(source[:,7].argmax()),int(source[:,6].argmax())]
    stack=np.concatenate([source[f-4:f+5] for f in frames])
    path=OUT/'grid.txt'
    np.savetxt(path,stack)
    exe=OUT/f'{actor}_grid.exe'
    sp.run(['rustc','-O','--edition=2021',*(['--cfg','second_portrait'] if female else []),'portrait'+('05' if stage==5 else '08')+'.rs','-o',exe],check=True)
    skin='build/visual_speech/skin.rgb' if female else 'build/actor.rgb'
    sheet=Image.new('RGB',(4*300,2*218))
    with sp.Popen([exe,skin,path],env=dict(os.environ,AVATAR_PASS=str(stage)),stdout=sp.PIPE) as proc:
        for i in range(len(stack)):
            b=proc.stdout.read(1200*1490*3)
            if i%9!=4:continue
            f=frames[i//9]
            y=457 if i//9==6 else 703
            img=Image.frombytes('RGB',(1200,1490),b).crop((442,y,742,y+218))
            if i//9==6:img=Image.frombytes('RGB',(1200,1490),b).crop((357,362,837,711)).resize((300,218))
            ImageDraw.Draw(img).text((6,4),str(f),'white',stroke_width=1,stroke_fill='black')
            sheet.paste(img,((i//9%4)*300,i//36*218))
        assert proc.wait()==0
    sheet.save(OUT/f'{actor}{stage}.png')
if __name__=='__main__':
    for a in ('man','woman'):grid(int(sys.argv[1]),a)

