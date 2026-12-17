# SPDX-License-Identifier: Apache-2.0
"""Physical isolation and output checks for the two 30 fps speech tests."""
from render_v8 import ACTORS,OUT
from pathlib import Path
import numpy as np, json, subprocess as sp
import motion,bench
def isolated(who,skin):
    # Rest -> open -> round -> seal -> rest. No head, gaze or breathing.
    static=np.zeros((5,18))
    static[1,:4]=[20,24,.02,4.8]
    static[2,:4]=[9,10,.94,.1]
    static[3,[0,6]]=[3,1]
    seq=np.repeat(static,7,axis=0)
    poses=OUT/(who+'_isolate.txt')
    np.savetxt(poses,seq)
    flags=['--cfg','second_portrait'] if who=='woman' else []
    test=OUT/('test_'+who+'.exe')
    sp.run(['rustc','--edition=2021','--test',*flags,'portrait08.rs','-o',test],check=True)
    sp.run([test],check=True)
    exe=OUT/('stationary_'+who+'.exe')
    sp.run(['rustc','--edition=2021','-O',*flags,'portrait08.rs','-o',exe],check=True)
    samples=[]
    with sp.Popen([exe,skin,poses],stdout=sp.PIPE) as proc:
        for i in range(len(seq)):
            frame=np.frombuffer(proc.stdout.read(1200*1490*3),'uint8').reshape(1490,1200,3)
            if i%7==3:samples.append(frame)
    assert proc.returncode==0
    # Lower central neck, chin and skin lateral to the mouth in full-resolution space.
    a=np.stack(samples).astype(float)
    delta=abs(a-a[0])
    neck=delta[:,1060:1140,480:700]
    chin=delta[1,920:1000,515:665]
    cheek=delta[1,676:775,708:790]
    assert np.max(neck)<=1 and chin.mean()>1 and cheek.mean()>.15
    assert delta[4].max()==0
    print(who,'maximum neck channel change',neck.max(),'mean absolute chin change',round(chin.mean(),3),'cheek change',round(cheek.mean(),3),flush=True)
def check_exports(actor,pcm,label):
    movie=Path('OpenStage_'+label+'_08.mp4')
    if movie.exists():
        x,r=motion.audio(pcm)
        data=bench.check(movie,len(x)/r,30,round(np.ceil(len(x)*30/r)))
        raw=sp.check_output(['ffmpeg','-v','error','-i',movie,'-vn','-ar',str(r),'-ac','1','-f','s16le','-'])
        corr=np.corrcoef(np.frombuffer(raw,'<i2')[:len(x)],x)[0,1]
        assert corr>.995
        print(movie,data['video']['nb_frames'],corr)
    pair=Path('OneAudio_08_'+actor.title()+'.mp4')
    if pair.exists():
        n=1377 if actor=='man' else 2810
        raw=sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',pair])
        v,a=json.loads(raw)['streams']
        assert int(v['nb_frames'])==n and v['avg_frame_rate']=='30/1'
        assert float(v['start_time'])==float(a['start_time'])==0.
        assert 0<float(v['duration'])-float(a['duration'])<.9
        sp.run(['ffmpeg','-v','error','-xerror','-i',pair,'-f','null','-'],check=True)
        print(pair,n,'frames')
if __name__=='__main__':
    import sys
    for actor,(skin,_,pcm,label) in ACTORS.items():
        if '--exports' not in sys.argv:isolated(actor,skin)
        if '--rigs' not in sys.argv:check_exports(actor,pcm,label)


