# SPDX-License-Identifier: Apache-2.0
"""Small, deterministic posture changes around speech pauses, at 30 fps."""
import numpy as np
from scipy.ndimage import label,find_objects,gaussian_filter1d
import timing05

def phrasing(base):
    p=base.copy()
    t=np.arange(len(p))
    # Do not substitute a head bob for syllable motion. Use only longer
    # release intervals and keep the onset out of the initial still frame.
    quiet=gaussian_filter1d(np.minimum(1,p[:,1]/4),1.15)<.16
    pauses=[]
    last=-100
    for (sl,) in find_objects(label(quiet)[0]):
        a,b=sl.start,sl.stop
        if b-a<7 or a<10 or b>=len(t)-6 or a-last<41:continue
        last=a
        turn=1 if len(pauses)%3==1 else -1
        center=a+min(6,(b-a)*.48)
        def pulse(c,w):return np.exp(-.5*((t-c)/w)**2)
        hold=np.clip((t-a+3)/4,0,1)*np.clip((min(b,a+16)-t+1)/4,0,1)
        hold=hold*hold*(3-2*hold)
        p[:,16]+=turn*(2.3*hold-0.50*pulse(b+1.4,2.4))
        p[:,9]+=turn*.019*pulse(center+3,6.1)
        p[:,10]-=turn*.012*pulse(center+3.5,7.2)
        p[:,11]+=.95*pulse(b-1.7,4.6)-.65*pulse(center-2,4.)
        p[:,13]+=.24*pulse(b,3.3)-.33*pulse(center,3.5)
        # Add a recovery blink only if the original performance has room.
        extra=False
        if b-a>=11 and p[max(0,a-53):b+40,7].max()<.2:
            peak=round(center+1)
            p[:,7]=np.maximum(p[:,7],pulse(peak,np.where(t<peak,1.06,1.84)))
            extra=True
        pauses.append(dict(start=a,end=b,blink=extra))
    p[:,16]=np.clip(p[:,16],-3.6,3.6)
    p[:,11]=np.clip(p[:,11],-2.4,8.7)
    assert np.array_equal(p[:,:7],base[:,:7])
    return p,pauses

def track(who,matched,stage=8):
    wav,data,r=timing05.track(who,matched)
    if stage==8:data,r['pauses']=phrasing(data)
    return wav,data,r

