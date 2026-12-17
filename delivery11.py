# SPDX-License-Identifier: Apache-2.0
"""Articulation, sentence intent and evidence from visible surfaces, 30 Hz."""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from present09 import controls

def ease(x):
    x = np.clip(x, 0, 1)
    return x*x*(3-2*x)

def performance(wav, meta, intensity=1.0):
    if not 0 <= intensity <= 1.5:
        raise ValueError('Expression intensity must be between 0 and 1.5')
    # The American English tap (capital T) has the same external lip target as d.
    normalized = dict(meta, phonemes=[dict(q,ph='d') if q['ph']=='T' else q
                                      for q in meta['phonemes']])
    _, old, report = controls(wav,normalized)
    p = old.copy()
    # Ease travel in both directions. Pin measured consonant targets and rests.
    lock = np.maximum.reduce([p[:,4],p[:,5],p[:,6]])
    free = (1-ease(lock)) * ease(p[:,1]/3.)
    for j, width, mix in [(1,.86,.84),(2,1.,.68),(3,.8,.70)]:
        blurred = gaussian_filter1d(old[:,j],width,mode='nearest')
        p[:,j] += free * mix * (blurred-old[:,j])
    # Round the lips in advance of the vowel where no seal or bite intervenes.
    lead = np.r_[p[1:,2],p[-1,2]]
    p[:,2] += .28*free*np.maximum(0,lead-np.maximum(p[:,2],0))
    # A following F may already be preparing as B closes ("before"). Finish
    # the seal before the lower lip curls in. Never override the jaw arc.
    pressure = ease((p[:,6]-.83)/.16)
    p[:,[1,3,4,5]] *= 1-pressure[:,None]
    t = (np.arange(len(p))+.5)/30
    cues = []
    def pulse(center, width):
        return intensity*np.exp(-.5*((t-center)/width)**2)
    for i, line in enumerate(meta['captions']):
        words = [q for q in meta['phonemes'] if q.get('line')==i]
        if not words:
            continue
        a,b = words[0]['start'],words[-1]['end']
        # Finish with the last stressed vowel rather than the padded end of audio.
        stresses = [q['start'] for q in words if q['ph']=='ˈ']
        beat = stresses[-1] if stresses else b-.24
        question = line['text'].rstrip(' "\'”’').endswith('?')
        quoted = line['text'].lstrip().startswith(('"','“'))
        if question:
            look = pulse(beat+.14,.32)
            p[:,11] += 3.6*look
            p[:,13] += 1.18*look
            p[:,10] -= .026*look
            p[:,8] += .032*look
            p[:,12] -= .21*look
        else:
            p[:,8] -= .019*pulse(beat+.18,.17)
            p[:,11] -= .96*pulse(beat+.19,.26)
        if quoted:
            turn = pulse(a+.31,.46)
            p[:,9] -= .036*turn
            p[:,16] += .86*pulse(a-.09,.13)
            p[:,10] += .014*turn
        if question or quoted:
            cues.append(dict(line=i+1,question=question,quoted=quoted,beat=beat))
    for j,lo,hi in [(8,-.087,.096),(9,-.094,.094),(10,-.059,.059),
                    (11,-3,10.2),(12,0,1.35),(13,-1.3,3.7),(16,-3.6,3.6)]:
        p[:,j] = np.clip(p[:,j],lo,hi)
    # Replace inherited target estimates with values from the outgoing motion.
    for c in report['phonetic_contacts']:
        row=p[c['frame']]
        c.update(gap_px=round(row[1],3),bite=round(row[4],3),tongue=round(row[5],3))
    def motion_stats(x):
        return dict(peak_step=round(float(abs(np.diff(x[:,1])).max()),3),
                    mean_acceleration=round(float(abs(np.diff(x[:,1],2)).mean()),4))
    report.update(expression=cues,baseline=motion_stats(old),candidate=motion_stats(p))
    return p, report

def audit(meta, poses, visibility):
    """Count actual pixels. F/V is a proxy: incisor exposure during a bite."""
    if visibility.shape != (len(poses),5) or not np.array_equal(visibility[:,0],np.arange(len(poses))):
        raise ValueError('Missing frame measurements')
    exposed = visibility[:,1:].sum(axis=1)
    closed = (exposed<=4) & (poses[:,6]>.94)
    bite = (visibility[:,3]>=20) & (poses[:,4]>.75) & (poses[:,6]<.3)
    checks=[]
    for q in meta['phonemes']:
        if q['ph'] not in ('m','p','b','f','v'):
            continue
        mid = (q['start']+q['end'])/2
        target = mid-.035
        seal = q['ph'] in ('m','p','b')
        valid = np.flatnonzero(closed if seal else bite)
        valid = valid[abs((valid+.5)/30-target)<=.08]
        k = int(valid[np.argmin(abs((valid+.5)/30-target))]) if len(valid) else None
        checks.append(dict(word=q['word'],phone=q['ph'],mid=round(mid,4),frame=k,
                           offset_ms=None if k is None else round(((k+.5)/30-mid)*1000,1),
                           interior_pixels=None if k is None else int(exposed[k]),
                           upper_tooth_pixels=None if k is None else int(visibility[k,3])))
    flagged = [q for q in checks if q['frame'] is None or abs(q['offset_ms'])>80]
    return dict(checked=len(checks),flags=flagged,measurements=checks,
                seal_frames=int(np.sum(poses[:,6]>=.99)),
                leaks=np.flatnonzero((poses[:,6]>=.99)&(exposed>0)).tolist())
