# SPDX-License-Identifier: Apache-2.0
"""Compare on one soundtrack. Requires the two supplied HeyGen exports for the matched runs."""
import runtime34
import argparse,subprocess as sp
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from render_v8 import OUT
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
    sp.run([runtime34.media('ffmpeg'),'-y','-v','error','-xerror',*args],check=True)
def audio_hash(path):
    return hashlib.sha256(sp.check_output([runtime34.media('ffmpeg'),'-v','error','-i',path,'-map','0:a:0','-c:a','copy','-f','adts','-'])).hexdigest()
def pair(actor, reference):
    woman=actor=='woman'
    dst=Path('OneAudio_08_'+actor.title()+'.mp4')
    strip=bar(actor,['OpenStage 08','HeyGen'],['Driven by the reference audio','Original performance  /  shared audio'])
    # One unmodified audio stream, common zero. No change to either take's speed.
    a='720:720:120:174' if woman else '742:742:110:146'
    b='810:810:134:240' if woman else '1080:1080:0:276'
    vf=f'[0:v]crop={a},scale=640:640:flags=lanczos,setsar=1,fps=30[l];[1:v]crop={b},scale=640:640:flags=lanczos,setsar=1,fps=30,tpad=stop_mode=clone:stop_duration=0.06[r];[l][r]hstack=shortest=1[faces];[faces][2:v]vstack,format=yuv420p[out]'
    cmd('-i',OUT/(actor+'_matched.mp4'),'-i',reference,'-framerate','30','-i',strip,'-filter_complex',vf,'-map','[out]','-map','1:a:0','-r','30','-c:a','copy','-c:v','libx264','-crf','17','-preset','veryfast','-threads','6','-movflags','+faststart',dst)
    assert audio_hash(dst)==audio_hash(reference)
    print(dst,'identical AAC',audio_hash(dst),flush=True)

# Actor, source start and end in 30 fps frames, and cue for the viewer.
CUTS=[
 ('man',48,244,'Peter Piper   /   lip closure, jaw and neck'),
 ('man',1031,1120,'Brown cow   /   opening into rounded lips'),
 ('woman',808,913,'Five, velvet and vivid   /   lower lip against teeth'),
 ('woman',1266,1374,'Blue, moon, wool and zoo   /   smile creases'),
 ('woman',1500,1604,'Father, awesome and exact   /   upper teeth'),
 ('woman',2454,2686,'Ooh-ee and Bob bought   /   rapid transitions')]
def three_way(refs):
    # Reuse the same audio for each generation.
    files=[]
    for k,(actor,a,b,cue) in enumerate(CUTS):
        female=actor=='woman'
        pic=Image.new('RGB',(1620,130),'#0c1a2e')
        d=ImageDraw.Draw(pic)
        def font(n,bold=False):
            return ImageFont.truetype('C:/Windows/Fonts/segoeui'+('b' if bold else '')+'.ttf',n)
        d.text((21,11),cue,font=font(30,True),fill='white')
        d.text((1594,18),f'{k+1:02}   /   {len(CUTS):02}     SHARED AUDIO',anchor='ra',font=font(19,True),fill='#9ae8d8')
        for j,(name,tag) in enumerate([('OpenStage 05','Previous'),('OpenStage 08','Current'),('HeyGen','Reference')]):
            x=j*540
            d.rectangle((x,68,x+539,129),fill='#106557' if j==1 else '#203951')
            d.text((x+21,80),name,font=font(25,True),fill='white')
            d.text((x+516,86),tag,anchor='ra',font=font(19),fill='#c9e9eb')
        strip=OUT/f'cue{k}.png'
        pic.save(strip)
        row=OUT/f'row{k}.mov'
        crops=['720:720:120:174' if female else '742:742:110:146']*2+['810:810:134:240' if female else '1080:1080:0:276']
        chain=[]
        inputs=[]
        for i,path in enumerate([Path('build/v5')/(actor+'_matched.mp4'),OUT/(actor+'_matched.mp4'),refs[actor]]):
            # Seek to a whole second before cutting, so 25/30 fps sampling has a common phase.
            inputs+=['-ss',str(a//30),'-i',path]
            chain.append(f'[{i}:v]fps=30,trim=start_frame={a%30}:end_frame={a%30+b-a},setpts=PTS-STARTPTS,crop={crops[i]},scale=540:540:flags=lanczos,setsar=1[v{i}]')
        chain+=['[v0][v1][v2]hstack=inputs=3:shortest=1[faces]','[3:v][faces]vstack,format=yuv420p[video]',
                f'[2:a]aresample=48000,atrim=start_sample={a%30*1600}:end_sample={(a%30+b-a)*1600},asetpts=PTS-STARTPTS,afade=t=in:d=0.014,afade=t=out:st={(b-a)/30-.018}:d=0.018[audio]']
        cmd(*inputs,'-framerate','30','-i',strip,'-filter_complex',';'.join(chain),'-map','[video]','-map','[audio]','-c:v','libx264','-preset','veryfast','-threads','5','-crf','16','-c:a','pcm_s16le',row)
        files.append(row)
    lst=OUT/'cuts.txt'
    lst.write_text(''.join(f"file '{f.name}'\n" for f in files))
    dst='OpenStage_08_Review.mp4'
    cmd('-f','concat','-safe','1','-i',lst,'-c:v','copy','-c:a','aac','-b:a','160k','-movflags','+faststart',dst)
    import bench
    n=sum(b-a for _,a,b,_ in CUTS)
    print(bench.check(dst,n/30,30,n))

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('man',type=Path)
    ap.add_argument('woman',type=Path)
    ap.add_argument('--mode',choices=['man','woman','reel','all'],default='all')
    args=ap.parse_args()
    refs=dict(man=args.man,woman=args.woman)
    if args.mode in ('all','reel'):three_way(refs)
    for who in refs:
        if args.mode in ('all',who):pair(who,refs[who])

