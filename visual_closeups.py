# SPDX-License-Identifier: Apache-2.0
"""Close-ups from the actual export, with every source frame retained."""
from pathlib import Path
import subprocess,sys
import bench
from visual_track import ROOT
# Each pair is an exclusive-end interval on the 30 fps source clock.
clips=[(652,718,'F and V'),(836,882,'Tongue placement'),(985,1044,'Rounded vowels'),
       (1145,1213,'Jaw opening'),(1349,1428,'J, ZH, SH and CH'),
       (1525,1627,'Vowel transitions'),(1731,1881,'Fast speech')]
def review():
    movies=[]
    for i,(a,b,label) in enumerate(clips):
        dst=ROOT/f'check{i}.mp4'
        length=(b-a)/20
        filt=(f"trim=end_frame={b-a},settb=1/60,setpts=N*3,fps=20:round=near,"
              "crop=480:320:234:482,scale=960:640:flags=lanczos,pad=960:720:0:0:color=0x0c1a2e,"
              f"drawtext=fontfile='C\\:/Windows/Fonts/segoeuib.ttf':text='{label}':fontcolor=white:fontsize=31:x=28:y=665,"
              f"drawtext=fontfile='C\\:/Windows/Fonts/segoeui.ttf':text='0.67x    /    {a/30:.1f} s':fontcolor=0x93e2d5:fontsize=25:x=w-tw-28:y=668")
        subprocess.run(['ffmpeg','-y','-v','error','-ss',str(a/30),'-t',str((b-a)/30),'-i','Visual_Speech.mp4',
                        '-vf',filt,'-af',f'atempo=0.66666667,apad,atrim=duration={length},afade=t=in:d=0.018,afade=t=out:st={length-.025}:d=0.025',
                        '-r','20','-t',str(length),'-c:v','libx264','-crf','16','-preset','veryfast','-threads','4','-c:a','pcm_s16le',dst.with_suffix('.mov')],check=True)
        movies.append(dst.with_suffix('.mov'))
    inputs=ROOT/'clips.txt'
    inputs.write_text(''.join('file '+f.name+'\n' for f in movies))
    output='Visual_Speech_Closeups.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','1','-i',inputs,
                    '-c:v','copy','-c:a','aac','-b:a','160k','-movflags','+faststart',output],check=True)
    total=sum(b-a for a,b,_ in clips)
    print(bench.check(output,total/20,20,total))
if __name__=='__main__':review()

