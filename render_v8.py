# SPDX-License-Identifier: Apache-2.0
"""Two fixed rigs, 30 frames per second. Use existing PCM and pose files."""
import runtime34
from pathlib import Path
import subprocess as sp
import os, sys, wave, time
import bench
OUT=Path('build/v8')
ACTORS={
 'man':('build/actor.rgb','build/performance.txt','OpenStage_Diction.wav','Diction'),
 'woman':('build/visual_speech/skin.rgb','build/visual_speech/poses.txt','Visual_Speech.wav','VisualSpeech')}
def render(actor, matched=False, custom=None, start=0, end=None, stage=8, crop=None, provided=None, output=None):
    import acting08, numpy as np, json
    if stage not in (6,7,8):raise ValueError('Pass must be 6, 7 or 8')
    out=OUT if stage==8 else OUT/('pass'+str(stage))
    out.mkdir(exist_ok=True,parents=True)
    skin,poses,wav,label=ACTORS[actor]
    dst=Path(f'OpenStage_{label}_{stage:02d}.mp4')
    if matched:
        wav=Path('build/v3')/(actor+'.wav')
        poses=Path('build/v3')/(actor+'.txt')
        dst=out/(actor+'_matched.mp4')
    wav,data,report=provided if provided is not None else acting08.track(actor,matched,stage)
    name=actor+('_reference' if matched else '_studio')
    if custom:
        skin,profile,dst=custom
        out=Path(dst).parent.resolve()
        name='autofit'
        data=data[start:end]
    if output is not None:
        dst=Path(output).resolve()
        out=dst.parent
        name='performance'
    poses=out/(name+'.txt')
    np.savetxt(poses,data,fmt='%.7f')
    poses.with_suffix('.json').write_text(json.dumps(report,indent=2))
    exe=out/(('auto' if custom else actor)+('.exe' if os.name=='nt' else ''))
    flags=['--cfg','second_portrait'] if actor=='woman' else []
    sp.run(['rustc','--edition=2021','-O',*flags,'portrait08.rs','-o',exe],check=True)
    with wave.open(str(wav),'rb') as w:
        duration=w.getnframes()/w.getframerate()
    frames=len(Path(poses).read_text().splitlines())
    if custom: duration=frames/30
    assert abs(frames/30-duration)<1/30
    began=time.monotonic()
    vf='split=2[b][p];[p]crop=344:192:420:702,gblur=sigma=1.04[l];[b][l]overlay=420:702:format=rgb,scale=960:1192:flags=lanczos,format=yuv420p'
    if crop:
        if not custom:raise ValueError('Crop requires a fitted portrait')
        vf=vf.replace(',scale=960',',crop='+':'.join(map(str,crop))+',scale=960')
    with sp.Popen([exe,skin,poses]+([profile] if custom else []),stdout=sp.PIPE,env=dict(os.environ,AVATAR_PASS=str(stage))) as worker:
        try:
            sp.run([runtime34.media('ffmpeg'),'-y','-loglevel','error','-xerror','-f','rawvideo','-pix_fmt','rgb24','-s','1200x1490','-framerate','30','-i','pipe:0',*(['-ss',str(start/30),'-t',str(duration)] if custom else []),'-i',wav,'-vf',vf,'-c:v','libx264','-threads','5','-preset','veryfast','-crf','16','-c:a','aac','-b:a','160k','-movflags','+faststart',dst],stdin=worker.stdout,check=True)
        finally:
            worker.stdout.close()
            if worker.wait(): raise RuntimeError('Renderer failed')
    print(dst,round(time.monotonic()-began,1),bench.check(dst,duration,30,frames),flush=True)
if __name__=='__main__':
    for who in ['man','woman']:
        if not {'man','woman'}.intersection(sys.argv) or who in sys.argv:
            render(who,'--matched' in sys.argv,stage=int(sys.argv[sys.argv.index('--stage')+1]) if '--stage' in sys.argv else 8)




