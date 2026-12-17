# SPDX-License-Identifier: Apache-2.0
"""Rerun the two existing aligned reference readings and preserve their audio clock."""
import json,subprocess as sp,sys
import numpy as np
from pathlib import Path
from runner12 import encode,write,ACTORS,ENGINE
from delivery11 import audit,performance
import bench

def match(actor, folder):
    folder.mkdir(parents=True)
    wav=Path('build/v3')/(actor+'.wav')
    meta=json.loads(wav.with_suffix('.json').read_text(encoding='utf8'))
    # Existing hand corrections for the repeated drill remain in the phonemes.
    # No caption-driven expression inference on externally timed clips.
    meta['captions']=[]
    p,report=performance(wav,meta)
    np.savetxt(folder/'poses.txt',p,fmt='%.7f')
    flags=['--cfg','second_portrait'] if actor=='woman' else []
    sp.run(['rustc','--edition=2021','-O',*flags,ENGINE,'-o',folder/'worker.exe'],check=True)
    duration=encode(folder,dict(skin=ACTORS[actor][0],voice=wav),len(p),lambda *a,**k:None,lambda:None)
    visibility=np.loadtxt(folder/'visible.csv',delimiter=',',dtype=int)
    contacts=audit(meta,p,visibility)
    write(folder/'contacts.json',contacts)
    report.update(seconds=duration,streams=bench.check(folder/'speaker.mp4',meta['duration'],30,len(p)))
    write(folder/'motion.json',report)
    print(actor,len(p),duration,contacts['checked'],contacts['flags'],flush=True)
if __name__=='__main__':
    for actor in ('man','woman'):
        if len(sys.argv)==1 or actor in sys.argv:
            match(actor,Path('build/v15')/actor)
