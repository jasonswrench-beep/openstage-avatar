# SPDX-License-Identifier: Apache-2.0
"""Render original short lessons from a timed voice or a new text file."""
from pathlib import Path
import argparse,json,subprocess as sp,os,unicodedata
import numpy as np
import motion,acting08,timing05,render_v8,speech45

def controls(voice,meta):
    # Quotes and other punctuation take time but do not make a mouth shape.
    phones=[]
    for ph in meta['phonemes']:
        s=ph['ph']
        if s not in motion.SOUNDS and s not in motion.GLIDES and s not in '.?!,:;- ' and unicodedata.category(s).startswith('P'):
            continue
        phones.append(ph)
    clean=dict(meta,phonemes=phones)
    p,contacts,d=motion.plan(voice,clean,30,lead=.035,max_duration=speech45.MAX_SECONDS)
    p[:,8:11]*=[.72,.82,.85]
    p[:,11]=np.clip(p[:,11],-1.4,7.6)
    p[:,12]=np.clip(p[:,12],0,1.)
    p[:,13]=np.minimum(p[:,13],2.5)
    p[:,1]=np.maximum(p[:,1],10.2*p[:,5]*(1-p[:,6])*(1-p[:,4]))
    p[:,2]=np.clip(p[:,2]*1.07,-.24,1.)*(1-.75*p[:,6])
    p[:,3]=np.maximum(p[:,3],3.8*p[:,5]*(1-p[:,6]))
    t=(np.arange(len(p))+.5)/30
    chest=1.25*np.sin(t*1.45)
    poses,r=timing05.refine(np.column_stack((p,chest)),voice,clean)
    poses,r['pauses']=acting08.phrasing(poses)
    r['phonetic_contacts']=contacts
    return voice,poses,r

def stamp(t):
    ms=round(t*1000)
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'

def present(dir,actor,photo=None):
    voice=dir/'voice.wav'
    meta=json.loads((dir/'timing.json').read_text(encoding='utf8'))
    dest=dir/'speaker.mp4'
    if dest.exists():raise FileExistsError(dest)
    track=controls(voice,meta)
    sub='\n\n'.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i,c in enumerate(meta.get('captions',[])))
    if sub:(dir/'speaker.srt').write_text(sub+'\n',encoding='utf8')
    custom=None
    crop=None
    if photo:
        import fit08
        if actor!='man':raise ValueError('For a fitted portrait choose the neutral man rig')
        info=fit08.fit(photo,dir/'portrait')
        crop=info['crop']
        custom=(dir/'portrait/skin.rgb',dir/'portrait/profile.txt',dest)
    render_v8.render(actor,custom=custom,crop=crop,provided=track,output=dest)
    return dest

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('actor',choices=['man','woman'])
    p.add_argument('folder',type=Path)
    p.add_argument('--photo',type=Path)
    p.add_argument('--script',type=Path)
    p.add_argument('--voice')
    p.add_argument('--speed',type=float,default=.95)
    p.add_argument('--python312',type=Path,default=Path(os.environ.get('OPENSTAGE_NARRATION_PYTHON','python-narration/python.exe')))
    a=p.parse_args()
    if a.script:
        if a.folder.exists() and any(a.folder.iterdir()):p.error('Choose a new folder for the new recording')
        voice=a.voice or ('af_heart' if a.actor=='woman' else 'am_michael')
        sp.run([a.python312,'-B','narrate09.py',a.script,a.folder,'--voice',voice,'--speed',str(a.speed)],check=True)
    present(a.folder,a.actor,a.photo)

