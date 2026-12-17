# SPDX-License-Identifier: Apache-2.0
"""Audio-conditioned timing for the current 30 Hz rigs."""
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.signal import find_peaks
import json, motion

def refine(poses,wav,metadata):
    p=poses.copy()
    x,sr=motion.audio(wav)
    n=len(p)
    assert sr==24000 and abs(n-len(x)/800)<1
    samples=np.pad(x,(0,n*800-len(x))).reshape(n,800)
    power=abs(np.fft.rfft(samples*np.hanning(800)))**2
    energy=np.sqrt(power.sum(1))
    mids=power[:,15:58].sum(1)/(power.sum(1)+1e-8)
    e=np.clip(energy/max(np.percentile(energy,90),1e-6),0,1)
    voicing=gaussian_filter1d(np.clip(mids/.48,0,1)*np.clip(e/.26,0,1),.60)
    t=np.arange(n)
    changes=[]
    # Re-time only a labiodental release following a voiced nucleus.
    # Bound the search by the next consonant and never move a lip seal.
    phones=metadata['phonemes']
    clock=t.astype(float)
    for i,q in enumerate(phones):
        if i==0 or q['ph'] not in ('v','f') or phones[i-1]['word']!=q['word']:continue
        k=round(((q['start']+q['end'])/2-.035)*30-.5)
        if k<6 or k+6>=n or voicing[k]<.58:continue
        end=min(k+5,n-1)
        while end>k and p[k:end+1,6].max()>.04:end-=1
        fall=next((j for j in range(k+1,end+1) if voicing[j]<.42),None)
        if fall is None:continue
        delay=min(4,fall-k-1)
        if delay<1:continue
        left=max(0,k-7)
        while left<k and p[left:k+1,6].max()>.04:left+=1
        right=min(k+delay+6,n-1)
        # Keep adjacent contact peaks in place.
        for j in range(k+2,right+1):
            if p[j,6]>.02 or (p[j,4]>.88 and p[j-1,4]<.88):
                right=j;break
        if right<=k+delay or left>=k-2:continue
        if np.any(clock[left:right]!=t[left:right]):continue
        clock[left:right]=np.interp(t[left:right],[left,k+delay,right],[left,k,right])
        changes.append(dict(word=q['word'],phone=q['ph'],previous=k,updated=k+delay))
    for j in range(6):p[:,j]=np.interp(clock,t,poses[:,j])
    # Support sustained vowels through the audible nucleus. Avoid pushing
    # jaw motion into consonants, rounded vowels or silence.
    free=(1-p[:,4])*(1-p[:,6])*(1-p[:,5])*np.clip(1-p[:,2],0,1)
    active=free*np.clip((p[:,1]-3)/5,0,1)*voicing
    for j,amount in [(0,.33),(1,.57)]:
        old=p[:,j].copy()
        support=maximum_filter1d(old,5,origin=2)
        p[:,j]+=amount*active*np.maximum(0,support-old)
    # Phrase accents from sustained, voiced energy. Cheek and lid movement
    # follow the accent, while brows begin to rise slightly earlier.
    env=gaussian_filter1d(e*voicing,2.3)
    peaks=find_peaks(env,height=.19,distance=19,prominence=.14)[0]
    for k in peaks:
        a=min(1.,env[k]*1.6)
        emph=a*np.exp(-.5*((t-k+2.4)/5.4)**2)
        settle=a*np.exp(-.5*((t-k-2.8)/4.9)**2)
        p[:,11]+=2.8*emph-1.8*settle
        p[:,13]+=1.35*emph-.85*settle
        p[:,12]+=.34*settle
    p[:,11]=np.clip(p[:,11],-2.4,8.7)
    p[:,12]=np.clip(p[:,12],0,1.35)
    p[:,13]=np.clip(p[:,13],-1.3,3)
    assert np.isfinite(p).all()
    assert np.array_equal(p[:,6:11],poses[:,6:11])
    assert np.array_equal(p[poses[:,6]>.99,1],poses[poses[:,6]>.99,1])
    return p,dict(contacts=changes,accents=len(peaks))

def track(who,matched):
    if matched:
        wav=Path('build/v3')/(who+'.wav')
        meta=wav.with_suffix('.json')
        poses=wav.with_suffix('.txt')
    elif who=='man':
        wav,meta,poses='OpenStage_Diction.wav','build/diction.json','build/performance.txt'
    else:
        wav,meta,poses='Visual_Speech.wav','build/visual_speech/speech.json','build/visual_speech/poses.txt'
    p,report=refine(np.loadtxt(poses),wav,json.loads(Path(meta).read_text(encoding='utf8')))
    return wav,p,report
if __name__=='__main__':
    for who in ('man','woman'):
        for matched in (True,False):
            wav,p,report=track(who,matched)
            print(who,matched,report)
            if who=='man' and matched:print(p[148:161,:5].round(2))

