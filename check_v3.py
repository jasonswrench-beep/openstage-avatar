# SPDX-License-Identifier: Apache-2.0
"""Run both rig test suites and validate existing exports."""
from pathlib import Path
import subprocess as sp, json
import numpy as np
from render_v3 import ACTORS,OUT
import motion, bench
for actor,(_,key,wav,label) in ACTORS.items():
    flags=['--cfg','second_portrait'] if actor=='woman' else []
    test=OUT/('test_'+actor+'.exe')
    sp.run(['rustc','--edition=2021','--test',*flags,'portrait.rs','-o',test],check=True)
    sp.run([test,'--nocapture'],check=True)
    movie=Path('OpenStage_'+label+'_03.mp4')
    if movie.exists():
        pcm,rate=motion.audio(wav)
        bench.check(movie,len(pcm)/rate,30,len(np.loadtxt(key)))
        audio=sp.check_output(['ffmpeg','-v','error','-i',movie,'-vn','-ar',str(rate),'-ac','1','-f','s16le','-'])
        r=np.corrcoef(pcm,np.frombuffer(audio,'<i2')[:len(pcm)])[0,1]
        print(movie,'original audio correlation',round(r,6))
        assert r>.995
    movie=Path('OneAudio_'+actor.title()+'.mp4')
    if movie.exists():
        frames=2810 if actor=='woman' else 1377
        streams=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',movie]))['streams']
        v,a=streams
        assert int(v['nb_frames'])==frames and v['avg_frame_rate']=='30/1'
        assert float(v['start_time'])==0 and float(a['start_time'])==0
        assert 0<float(v['duration'])-float(a['duration'])<.9
        sp.run(['ffmpeg','-v','error','-xerror','-i',movie,'-f','null','-'],check=True)
        print(movie,frames,'frames, both streams start at zero')

