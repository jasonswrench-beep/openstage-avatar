# SPDX-License-Identifier: Apache-2.0
"""Optional stress-driven delivery. No reference images or reference motion as inputs."""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from delivery11 import ease
import motion

def project(base,meta,wav,strength=1.):
    if not 0<=strength<=1.5:raise ValueError('Strength must be between 0 and 1.5')
    if strength==0:return base.copy()
    x,rate=motion.audio(wav)
    if rate!=24000 or len(base)!=(len(x)+799)//800:raise ValueError('Mismatched speaker and timing')
    t=(np.arange(len(base))+.5)/30
    rms=np.sqrt(np.mean(np.pad(x*x,(0,len(t)*800-len(x))).reshape(-1,800),axis=1))
    env=gaussian_filter1d(rms,1.15)
    amplitude=ease(env/max(np.percentile(env,85),.001))
    gestures=np.zeros((3,len(t)))
    stressed=None
    for q in meta['phonemes']:
        symbol=q['ph']
        if symbol in ('ˈ','ˌ'):
            stressed=q
            continue
        if symbol in ('.',',','!','?',':',';'):
            stressed=None
            continue
        if symbol not in 'æɑaɒʌɛɐəeiɪɜɔoʊuIAWQOY':continue
        start=stressed['start'] if stressed else q['start']
        end=q['end']
        prominence=1. if stressed and stressed['ph']=='ˈ' else .61 if stressed else .32
        stressed=None
        width=min(.115,.048+.31*(end-start))
        center=start+(end-start)*(.39 if symbol in 'IAW' else .53)-.033
        pulse=np.exp(-.5*((t-center)/width)**2)*prominence
        if symbol in 'æɑaɒʌɛɐIAW':
            gestures[0]=np.maximum(gestures[0],pulse)
        if symbol in 'uʊoɔO':
            gestures[1]=np.maximum(gestures[1],pulse)
        if prominence>.7:
            accent=np.exp(-.5*((t-center+.08)/.19)**2)
            gestures[2]=np.maximum(gestures[2],accent)
    p=base.copy()
    # Keep the opening entirely clear of approaching closures and dental contacts.
    free=(1-ease(np.max(base[:,4:7],axis=1)/.55))*ease((base[:,1]-3.5)/6)
    open_v,round_v,accent=gestures
    effort=free*strength*(.58+.42*amplitude)
    excited=open_v*effort*(1-ease(base[:,2]/.67))
    p[:,1]+=excited*np.minimum(7.8,base[:,1]*.46)
    p[:,3]+=excited*1.52
    p[:,2]+=round_v*effort*.48*(1-base[:,2])
    # Spread the expression across the phrase instead of bobbing at each phone.
    focus=gaussian_filter1d(accent*(.5+.5*amplitude),3.7)*strength
    p[:,11]=np.clip(base[:,11]+3.6*focus,-3,12)
    p[:,12]=np.clip(base[:,12]+.48*gaussian_filter1d(excited,3.5),0,1.5)
    p[:,13]=np.clip(base[:,13]+.97*focus,-1.3,4.2)
    return p

def benchmark(actor,folder):
    from runner12 import digest,compile_worker,ENGINE,ACTORS,encode,write
    from delivery11 import performance,audit
    from pathlib import Path
    import json,bench
    folder.mkdir(exist_ok=False,parents=True)
    wav=Path('build/v3')/(actor+'.wav')
    meta=json.loads(wav.with_suffix('.json').read_text(encoding='utf8'))
    meta['captions']=[]
    old,_=performance(wav,meta)
    p=project(old,meta,wav)
    np.savetxt(folder/'poses.txt',p,fmt='%.7f')
    exe=compile_worker(actor,digest(ENGINE))
    seconds=encode(folder,dict(skin=ACTORS[actor][0],voice=wav),len(p),lambda *a,**kw:None,lambda:None,exe)
    vis=np.loadtxt(folder/'visible.csv',delimiter=',',dtype=int)
    result=audit(meta,p,vis)
    write(folder/'contacts.json',result)
    write(folder/'motion.json',dict(seconds=seconds,streams=bench.check(folder/'speaker.mp4',meta['duration'],30,len(p))))
    print(actor,seconds,result['checked'],result['leaks'],result['flags'],flush=True)

if __name__=='__main__':
    from pathlib import Path
    for actor in ('man','woman'):benchmark(actor,Path('build/v16')/actor)
