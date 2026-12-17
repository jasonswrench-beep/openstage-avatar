# SPDX-License-Identifier: Apache-2.0
"""Technical sign-off only. A reviewer must still judge the motion."""
import json,subprocess as sp
from pathlib import Path
import numpy as np
import bench,runner12,check_v8
from compare_v8 import audio_hash
from transfer15 import IDS
ROOT=Path('build/v18')

def isolated():
    # Use the same isolated rest / open / round / seal / rest test as Preview 08.
    for actor,(skin,*_) in runner12.ACTORS.items():
        flags=['--cfg','second_portrait'] if actor=='woman' else []
        test=ROOT/f'test_{actor}.exe'
        sp.run(['rustc','--edition=2021','--test',*flags,runner12.ENGINE,'-o',test],check=True)
        sp.run([test],check=True)
        exe=runner12.compile_worker(actor,runner12.digest(runner12.ENGINE))
        p=np.zeros((5,18))
        p[1,:4]=[20,24,.02,4.8]
        p[2,:4]=[9,10,.94,.1]
        p[3,[0,6]]=[3,1]
        track=ROOT/f'{actor}_stationary.txt'
        np.savetxt(track,np.repeat(p,7,axis=0))
        views=[]
        with sp.Popen([exe,skin,track],stdout=sp.PIPE) as proc:
            for k in range(35):
                frame=np.frombuffer(proc.stdout.read(1200*1490*3),'uint8').reshape(1490,1200,3)
                if k%7==3:views.append(frame)
        assert proc.returncode==0
        delta=abs(np.stack(views).astype('int16')-views[0])
        neck=delta[:,1060:1140,480:700].max()
        chin=delta[1,920:1000,515:665].mean()
        cheek=delta[1,676:775,708:790].mean()
        assert neck==0 and chin>1 and cheek>.15 and delta[4].max()==0
        print(actor,'neck',neck,'chin',round(chin,2),'cheek',round(cheek,2),flush=True)

def results():
    table={}
    for group,names in [('v15',['man','woman']),('v16',['man','woman']),
                        ('v18',['long']+[f'portrait{i}' for i in IDS])]:
        for name in names:
            folder=Path('build')/group/name
            audit=json.loads((folder/'contacts.json').read_text())
            assert not audit['leaks'] and not audit['flags'] and audit['checked']
            measures=audit['measurements']
            assert all(q['interior_pixels']==0 for q in measures if q['phone'] in 'pbm')
            fmt='manifest.json' if group=='v18' else 'motion.json'
            run=json.loads((folder/fmt).read_text())
            if group=='v18':
                assert runner12.verified(folder,run['key'])
            streams=run['streams']
            delta=abs(float(streams['video']['duration'])-float(streams['audio']['duration']))
            assert delta<=1/30
            table[f'{group}/{name}']=dict(frames=int(streams['video']['nb_frames']),
                contacts=audit['checked'],full_seal_frames=audit['seal_frames'],
                max_absolute_contact_offset_ms=max(abs(q['offset_ms']) for q in measures),
                av_end_difference_ms=round(delta*1000,3))
    assert audio_hash('OpenStage_18_Feedback.mp4')==audio_hash(ROOT/'long/speaker.mp4')
    assert audio_hash('OpenStage_18_Portraits.mp4')==audio_hash(ROOT/'portrait11/speaker.mp4')
    for name,frames,duration in [('16_Review',834,27.8),('18_Feedback',2061,68.695),('18_Portraits',642,21.4)]:
        file='OpenStage_'+name+'.mp4'
        bench.check(file,duration,30,frames)
        print(file,runner12.digest(file))
    print(json.dumps(table,indent=1))
    runner12.write(ROOT/'checks.json',table)
if __name__=='__main__':
    import sys
    if '--media' not in sys.argv:isolated()
    if '--rigs' not in sys.argv:results()
