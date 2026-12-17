# SPDX-License-Identifier: Apache-2.0
"""Align a second performance of one of the two scripted benchmarks by audio alone."""
from pathlib import Path
from render_v3 import OUT, ACTORS
import argparse, motion
import numpy as np, subprocess, json
from scipy import signal, fft, ndimage
from scipy.spatial.distance import cdist

def features(n):
    pcm=subprocess.check_output(['ffmpeg','-v','error','-i',str(n),'-vn','-ar','16000','-ac','1','-f','f32le','-'])
    x=np.frombuffer(pcm,'<f4')
    windows=np.lib.stride_tricks.sliding_window_view(np.pad(x,(320,320)),640)[::320,:]
    power=abs(fft.rfft(windows*np.hanning(640),n=1024))**2
    hz=fft.rfftfreq(1024,1/16000)
    banks=np.geomspace(770,8300,36)-700
    m=np.maximum(0,1-abs(np.interp(hz,banks,np.arange(len(banks)))[:,None]-np.arange(1,len(banks)-1)))
    spec=np.log(np.maximum(power@m, np.percentile(power,99)*2e-6))
    cep=fft.dct(spec,type=2,norm='ortho')[:,:15]
    cep=ndimage.gaussian_filter1d(cep,.88,axis=0)
    cep=(cep-cep.mean(0))/np.maximum(1e-6,cep.std(0))
    cep[:,0]*=1.9
    v=np.c_[cep, (np.roll(cep,-2,axis=0)-np.roll(cep,2,axis=0))*.5]
    return v
def warp(a,b):
    cost=cdist(a,b,'euclidean')
    n,m=cost.shape
    D=np.full((n+1,m+1),1e7)
    D[0,0]=0
    for k in range(2,n+m+1):
        i=np.arange(max(1,k-m),min(k,n)+1)
        j=k-i
        D[i,j]=np.minimum(D[i-1,j-1],np.minimum(D[i-1,j],D[i,j-1])+.95)+cost[i-1,j-1]
    i=n;j=m; pairs=[]
    while i*j:
        pairs.append((i-1,j-1))
        d=np.argmin([D[i-1,j-1],D[i-1,j]+.95,D[i,j-1]+.95])
        i-=int(d!=2);j-=int(d!=1)
    x,y=np.array(pairs[::-1]).T
    return (np.bincount(x,y)/np.bincount(x))*.02

def drill():
    # Repeated syllables in this particular reference have no 1:1 mapping.
    for a,b,c,d in [(79.06,79.335,79.69,80.20),(80.49,80.81,81.105,81.69)]:
        times=[a,a+.078,a+.12,b,b+.077,c,c+.085,d]
        for phone,start,end in zip('pˈɑtɑkɑ',times,times[1:]):
            yield dict(ph=phone,start=start,end=end,word='pa-ta-ka')
    for a,b,c in [(81.92,82.32,82.8),(83.05,83.405,83.88),(84.06,84.39,84.77),(85.035,85.32,85.71)]:
        times=[a,a+.05,b,b+.04,c]
        for phone,start,end in zip('ˈuˈi',times,times[1:]):
            yield dict(ph=phone,start=start,end=end,word='ooh-ee')

def prepare(actor,source,reference=False):
    woman=actor=='woman'
    _,_,pcm,_=ACTORS[actor]
    meta=json.loads(Path('build/visual_speech/speech.json' if woman else 'build/diction.json').read_text('utf8'))
    wav=OUT/(actor+'.wav')
    args=['ffmpeg','-v','error','-y','-i',str(source),'-vn','-ac','1','-ar','24000']
    if reference:
        args+=['-af','apad','-t','93.64' if woman else '45.88']
    subprocess.run(args+[wav],check=True)
    x,rate=motion.audio(wav)
    duration=len(x)/rate
    if duration>130 or duration<.58*meta['duration'] or np.max(np.abs(x))<.001:
        raise ValueError('Expected another audible reading of this script, under 130 seconds')
    mapping=warp(features(pcm),features(wav))
    # Slight local regularization prevents short consonants collapsing into one bin.
    def at(t):
        u=np.arange(len(mapping))*.02
        return float(.60*np.interp(t,u,mapping)+.2*(np.interp(t-.044,u,mapping)+np.interp(t+.044,u,mapping)))
    phones=[]
    for ph in meta['phonemes']:
        if reference and woman and ph.get('line')==10:continue
        a,b=at(ph['start']),at(ph['end'])
        if reference and woman:
            if ph.get('line')==9:a,b=min(79.,a),min(79.,b)
            if ph.get('line')==11:a,b=max(85.89,a),max(85.89,b)
        if reference and not woman and ph['word']=='Zero':
            a,b=44.30+(ph['start']-50.84)*.78,44.30+(ph['end']-50.84)*.78
        phones.append(dict(ph,start=min(a,duration),end=min(b,duration)))
    if reference and woman:phones.extend(drill())
    phones.sort(key=lambda p:p['start'])
    # Prosody, mouth and head poses are generated afresh on the reference clock.
    aligned=dict(duration=duration,phonemes=phones)
    p,contacts,d=motion.plan(wav,aligned,30,lead=.035,max_duration=130)
    t=(np.arange(len(p))+.5)/30
    def bump(c,w):return np.exp(-.5*((t-c)/w)**2)
    p[:,8:11]*=[.78,.84,.91]
    p[:,11]=np.clip(p[:,11],-1.4,7.6)
    p[:,12]=np.clip(p[:,12],0,1.)
    p[:,13]=np.minimum(p[:,13],2.5)
    p[:,14]*=1.46
    p[:,16]*=1.4
    p[:,1]=np.maximum(p[:,1],10.2*p[:,5]*(1-p[:,6])*(1-p[:,4]))
    p[:,2]=np.clip(p[:,2]*1.07,-.24,1.)
    p[:,2]*=1-.75*p[:,6]
    p[:,3]=np.maximum(p[:,3],3.8*p[:,5]*(1-p[:,6]))
    from scipy.interpolate import CubicSpline
    rng=np.random.default_rng(57 if woman else 103)
    knots=np.arange(-1,d+4,2.65)
    for k,gain in [(14,5),(9,.024),(10,.018),(8,.021)]:
        p[:,k]+=gain*CubicSpline(knots,rng.uniform(-1,1,len(knots)))(t)
    chest=1.45*np.sin(1.46*t)
    if reference and not woman:
        sigh=bump(1.21,.14)
        laugh=bump(43.77,.072)+.8*bump(44.13,.066)
        p[:,0]+=10*sigh+10*laugh
        p[:,1]+=12*sigh+12*laugh
        p[:,2]+=.32*sigh
        p[:,3]+=1.4*sigh+4*laugh
        p[:,7]=np.maximum(p[:,7],bump(1.30,.059))
        p[:,12]+=1.02*bump(43.95,.20)
        chest+=2.8*bump(.99,.20)
    if woman:
        p[:,12]+=.43*bump(d-1.15,.50)
    np.savetxt(OUT/(actor+'.txt'),np.column_stack((p,chest)),fmt='%.7f')
    aligned['contacts']=contacts
    (OUT/(actor+'.json')).write_text(json.dumps(aligned,indent=1),encoding='utf8')
    print(actor,len(p),duration,len(contacts),[(q['word'],q['frame']) for q in contacts if q['word'] in ('five','Bob','father','Peter','pa-ta-ka')],flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('actor',choices=ACTORS)
    ap.add_argument('source',type=Path)
    ap.add_argument('--reference',action='store_true',help='Only for the two original HeyGen MP4s. Applies manual cue corrections.')
    a=ap.parse_args()
    prepare(a.actor,a.source,a.reference)

