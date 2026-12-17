# SPDX-License-Identifier: Apache-2.0
"""Two fixed rigs, 30 frames per second. Use existing PCM and pose files."""
from pathlib import Path
import subprocess as sp
import os, sys, wave, time
import bench
OUT=Path('build/v4')
OUT.mkdir(parents=True,exist_ok=True)
ACTORS={
 'man':('build/actor.rgb','build/performance.txt','OpenStage_Diction.wav','Diction'),
 'woman':('build/visual_speech/skin.rgb','build/visual_speech/poses.txt','Visual_Speech.wav','VisualSpeech')}
def render(actor, matched=False):
    skin,poses,wav,label=ACTORS[actor]
    dst=Path('OpenStage_'+label+'_04.mp4')
    if matched:
        wav=Path('build/v3')/(actor+'.wav')
        poses=Path('build/v3')/(actor+'.txt')
        dst=OUT/(actor+'_matched.mp4')
    exe=OUT/(actor+('.exe' if os.name=='nt' else ''))
    flags=['--cfg','second_portrait'] if actor=='woman' else []
    sp.run(['rustc','--edition=2021','-O',*flags,'portrait04.rs','-o',exe],check=True)
    with wave.open(str(wav),'rb') as w:
        duration=w.getnframes()/w.getframerate()
    frames=len(Path(poses).read_text().splitlines())
    assert abs(frames/30-duration)<1/30
    start=time.monotonic()
    vf='split=2[b][p];[p]crop=344:192:420:702,gblur=sigma=1.04[l];[b][l]overlay=420:702:format=rgb,scale=960:1192:flags=lanczos,format=yuv420p'
    with sp.Popen([exe,skin,poses],stdout=sp.PIPE) as worker:
        try:
            sp.run(['ffmpeg','-y','-loglevel','error','-xerror','-f','rawvideo','-pix_fmt','rgb24','-s','1200x1490','-framerate','30','-i','pipe:0','-i',wav,'-vf',vf,'-c:v','libx264','-threads','5','-preset','veryfast','-crf','16','-c:a','aac','-b:a','160k','-movflags','+faststart',dst],stdin=worker.stdout,check=True)
        finally:
            worker.stdout.close()
            if worker.wait(): raise RuntimeError('Renderer failed')
    print(dst,round(time.monotonic()-start,1),bench.check(dst,duration,30,frames),flush=True)
if __name__=='__main__':
    for who in ['man','woman']:
        if not {'man','woman'}.intersection(sys.argv) or who in sys.argv:
            render(who,'--matched' in sys.argv)

