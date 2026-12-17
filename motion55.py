# SPDX-License-Identifier: Apache-2.0
"""Final 30 Hz motion pass. Preserve the speech clock and all contact targets."""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from delivery11 import ease

def blinks(p):
    """Find quiet beats near a loose cadence, using the actual mouth and jaw tracks."""
    n=len(p)
    # The old track marks phrase boundaries. Treat those as hints, not appointments.
    hints=gaussian_filter1d(p[:,7],5.)
    effort=np.minimum(1.,p[:,1]/13)+.45*np.minimum(1.,p[:,0]/10)
    cost=gaussian_filter1d(effort,2.5)-.45*hints
    peaks=[]
    last=0
    while True:
        # Allow a longer look at the camera while a phrase is in progress.
        delay=(94,117,102,129)[len(peaks)%4]
        start=last+(42 if not peaks else 67)
        stop=min(n-21,last+delay+39)
        if stop<=start or n-last<delay-12:break
        centers=np.arange(start,stop)
        score=cost[centers]+.00043*(centers-last-delay)**2
        last=int(centers[np.argmin(score)])
        peaks.append(last)
    track=np.zeros(n)
    # Close faster than the lid opens, without a fractional, half-closed peak.
    for i,k in enumerate(peaks):
        span=slice(k-4,k+8)
        t=np.arange(-4,8)
        track[span]=1-ease(abs(t)/np.where(t<0,3.6,5.5+.5*(i%2)))
    return track,peaks

def refine(poses,report):
    p=poses.copy()
    n=len(p)
    # Smooth movement between targets, never the timebase. Preserve full seals,
    # incisors, tongue contacts and the exact original annotated target frames.
    pressure=np.max(p[:,4:7],axis=1)
    locked=pressure>=.55
    for item in report['phonetic_contacts']:locked[item['frame']]=True
    free=(~locked)*ease(p[:,1]/2)*(1-ease(pressure/.55))
    for j,mix,limit in ((1,.76,3.4),(2,.52,.075),(3,.60,.55)):
        original=poses[:,j]
        neighbors=(original[:-2]+original[2:])*.5
        delta=np.clip((neighbors-original[1:-1])*mix,-limit,limit)
        # Opening into a consonant or leaving it too abruptly can make the
        # lower lip jump even if the aperture curve looks smooth.
        contact=np.maximum(pressure[:-2],pressure[2:])
        weight=np.where(delta>0,1-.68*ease(contact/.6),1.)
        p[1:-1,j]+=delta*free[1:-1]*weight
    # The jaw has more inertia than the lips. Keep its trajectory centered.
    p[:,0]+=.62*(gaussian_filter1d(poses[:,0],1.06,mode='nearest')-poses[:,0])*ease(poses[:,0]/2)
    p[:,7],peaks=blinks(poses)
    # Keep slower changes in posture independent of rapid articulation.
    for j,sigma in ((8,2.),(9,2.3),(10,2.3),(11,1.9),(12,1.65),(13,1.8),(14,2.4),(15,2.),(16,1.25)):
        p[:,j]=gaussian_filter1d(poses[:,j],sigma,mode='nearest')
    # Leave room for brows and lids to relax on a run of short questions.
    for j,threshold,gain in ((11,6.,.49),(13,1.8,.56),(12,.85,.64)):
        p[:,j]-=(1-gain)*np.maximum(0,p[:,j]-threshold)
    # Land gently on the still portrait in leading or trailing silence only.
    active=np.flatnonzero((poses[:,0]>.5)|(poses[:,1]>.5)|(poses[:,4:7].max(axis=1)>.5))
    if len(active):
        t=np.arange(n)
        if active[0]>=5:p[:,8:]*=ease(t/min(12,active[0]))[:,None]
        if n-1-active[-1]>=5:p[:,8:]*=ease((n-1-t)/min(12,n-1-active[-1]))[:,None]
    for pause in report.get('pauses',[]):
        pause['blink']=any(pause['start']<=k<pause['end'] for k in peaks)
    report['finishing']=dict(blink_frames=peaks,peak_step=float(abs(np.diff(p[:,1])).max()),
                             locked_frames=int(locked.sum()))
    return p
