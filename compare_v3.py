# SPDX-License-Identifier: Apache-2.0
"""Compare on one soundtrack. Requires the two supplied HeyGen exports for the matched runs."""
import argparse,subprocess as sp
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from render_v3 import OUT
import hashlib
def bar(name,labels,notes):
    img=Image.new('RGB',(1280,94),'#0c1a2e')
    d=ImageDraw.Draw(img)
    def font(n,b=False):
        return ImageFont.truetype('C:/Windows/Fonts/segoeui'+('b' if b else '')+'.ttf',n)
    for i in range(2):
        x=640*i+22
        d.text((x,9),labels[i],font=font(27,True),fill='white')
        d.text((x,51),notes[i],font=font(20),fill='#97e5d6')
    d.line((639,15,639,79),fill='#3c5167',width=1)
    f=OUT/(name+'.png')
    img.save(f)
    return f
def cmd(*args):
    sp.run(['ffmpeg','-y','-v','error','-xerror',*args],check=True)
def audio_hash(path):
    return hashlib.sha256(sp.check_output(['ffmpeg','-v','error','-i',path,'-map','0:a:0','-c:a','copy','-f','adts','-'])).hexdigest()
def pair(actor, reference):
    woman=actor=='woman'
    dst=Path('OneAudio_'+actor.title()+'.mp4')
    strip=bar(actor,['OpenStage 03','HeyGen'],['Driven by the reference audio','Original performance  /  shared audio'])
    # One unmodified audio stream, common zero. No change to either take's speed.
    a='720:720:120:174' if woman else '742:742:110:146'
    b='810:810:134:240' if woman else '1080:1080:0:276'
    vf=f'[0:v]crop={a},scale=640:640:flags=lanczos,setsar=1,fps=30[l];[1:v]crop={b},scale=640:640:flags=lanczos,setsar=1,fps=30,tpad=stop_mode=clone:stop_duration=0.06[r];[l][r]hstack=shortest=1[faces];[faces][2:v]vstack,format=yuv420p[out]'
    cmd('-i',OUT/(actor+'_matched.mp4'),'-i',reference,'-framerate','30','-i',strip,'-filter_complex',vf,'-map','[out]','-map','1:a:0','-r','30','-c:a','copy','-c:v','libx264','-crf','17','-preset','veryfast','-threads','6','-movflags','+faststart',dst)
    assert audio_hash(dst)==audio_hash(reference)
    print(dst,'identical AAC',audio_hash(dst),flush=True)
def ab():
    # Each interval is defined in 30 fps source frames.
    chunks=[]
    for i,(a,b) in enumerate([(48,249),(1122,1227),(1302,1437),(985,1048),(1145,1213),(1734,1881)]):
        woman=i>=3
        old='Visual_Speech.mp4' if woman else 'OpenStage_Diction_Baseline.mp4'
        new='OpenStage_VisualSpeech_03.mp4' if woman else 'OpenStage_Diction_03.mp4'
        topic=['Peter Piper  /  jaw and neck','Brown cow  /  chin and cheeks','Cool blue moon  /  lip rounding','Blue, moon, wool and zoo  /  smile','Father and awesome  /  opening','Fast speech  /  closures'][i]
        strip=bar('compare'+str(i),['Previous build','OpenStage 03'],[topic,'Same voice, timing and framing'])
        f=OUT/f'clip{i}.mov'
        crop='640:640:154:248' if woman else '640:640:150:218'
        vf=';'.join(f'[{n}:v]trim=end_frame={b-a},setpts=PTS-STARTPTS,crop={crop},setsar=1[v{n}]' for n in [0,1])
        vf+=f';[v0][v1]hstack=shortest=1[faces];[faces][2:v]vstack,format=yuv420p[out];[0:a]atrim=end_sample={(b-a)*800},asetpts=PTS-STARTPTS,afade=in:d=0.015,afade=out:st={(b-a)/30-.02}:d=0.02[a]'
        cmd('-ss',str(a/30),'-i',old,'-ss',str(a/30),'-i',new,'-i',strip,'-filter_complex',vf,'-map','[out]','-map','[a]','-c:a','pcm_s16le','-c:v','libx264','-threads','5','-preset','veryfast','-crf','16',f)
        chunks.append(f)
    lst=OUT/'cuts.txt'
    lst.write_text(''.join(f"file '{f.name}'\n" for f in chunks))
    cmd('-f','concat','-safe','1','-i',lst,'-c:v','copy','-c:a','aac','-b:a','160k','-movflags','+faststart','Jaw_Before_After.mp4')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode',choices=['ab','man','woman'])
    ap.add_argument('reference',type=Path,nargs='?')
    args=ap.parse_args()
    if args.mode=='ab':ab()
    elif args.reference:pair(args.mode,args.reference)
    else:ap.error('Provide the original HeyGen MP4 as the second argument')



