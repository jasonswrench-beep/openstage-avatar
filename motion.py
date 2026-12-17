# SPDX-License-Identifier: Apache-2.0
"""Direct continuous controls from Kokoro phonemes, with waveform-dependent emphasis."""
import math, wave
import numpy as np

# Each phoneme specifies a jaw target, relative parting, rounding and upper lip lift.
# Horizontal lip pressure is independent of jaw angle.
SHAPES = {
    'ɑaæɒ': (21, 24, .04, 4.9), 'ɛʌɜɐ': (14, 16, .04, 4.1),
    'əɚᵊɨᵻ': (9, 10, .09, 2.4), 'iɪey': (8, 10, -.22, 4.9),
    'uʊw': (8.5, 10, .92, .1), 'oɔ': (16, 18, .69, .8),
    'ɹr': (7.5, 8, .38, 1.4), 'sz': (3.2, 5, -.09, 4.2),
    'ʃʒʧʤ': (5, 6.7, .45, 3.1), 'θð': (5.8, 6, .02, 2.7),
    'fv': (4, 4, .04, 3.7), 'l': (7, 8.5, .04, 3.1),
    'mbp': (2.3, 0, 0, 0), 'tdknɡgŋhɾj': (6, 7, .02, 2.6)
}


SOUNDS={s:v for group,v in SHAPES.items() for s in group}
GLIDES=dict(I='ɑɪ',W='ɑʊ',O='oʊ',A='ɛɪ',Y='ɔɪ',Q='əʊ')
KEYS='jaw gap round teeth bite tongue seal blink nod yaw roll brow cheeks widen shift rise gaze'.split()

def audio(path):
    with wave.open(str(path),'rb') as f:
        if f.getsampwidth()!=2 or f.getnchannels()!=1: raise ValueError('Use PCM16 mono WAV')
        return np.frombuffer(f.readframes(f.getnframes()),'<i2').astype(float)/32768,f.getframerate()

def expression(time, phones, t, env):
    """Time gestures to phrases, anchored to stressed syllables and pauses."""
    phrases, beats = [], []
    for p in phones:
        if p['ph'] in ('\u02c8', '\u02cc'):
            a = p['start']
            if beats and a-beats[0] > 2.65:
                phrases.append(beats)
                beats = []
            beats.append(a + .06)
        elif p['ph'] in '.?!,;' and beats:
            phrases.append(beats)
            beats = []
    if beats:
        phrases.append(beats)

    blink, nod, yaw, roll, brow, cheeks, widen, shift, rise, glance = np.zeros((10, len(time)))
    def pulse(center, attack, release):
        dt = time-center
        return np.exp(-.5*(dt/np.where(dt < 0, attack, release))**2)
    def hold(start, end, attack, release):
        end = max(start, end)
        return np.where(time < start, pulse(start, attack, attack),
                        np.where(time > end, pulse(end, release, release), 1.))

    last_blink = 0
    for i, accents in enumerate(phrases):
        start, end = accents[0], accents[-1]
        direction = (1, -1, .65, -.55)[i % 4]
        strength = (.72, 1., .81, .60)[i % 4]
        # Prepare the emphasis before voicing. Keep the brows raised while
        # the mouth moves through multiple sounds, then settle the chin.
        look = hold(start-.08, min(start+.32, end), .18, .34)
        emphasis = pulse(start+.02, .19, .29)*strength
        settle = pulse(end+.14, .17, .24)
        posture = hold(start+.12, end, .38, .45)
        brow += 6.8*strength*look - 1.15*settle
        widen += 1.9*emphasis + .48*look
        nod += .066*emphasis - .044*settle
        rise += 3.1*emphasis - 1.9*settle
        yaw += .057*direction*posture
        roll += direction*(.033*posture - .016*settle)
        shift += 4.4*direction*hold(start+.33, end+.09, .42, .49)
        cheeks += .45*look + .75*pulse(end+.35, .28, .32)
        glance += 1.05*direction*hold(start-.24, start-.10, .037, .06)
        # One smaller beat in long phrases, chosen by voiced energy.
        middle = [a for a in accents if start+.58 < a < end-.48]
        if middle:
            peak = max(middle, key=lambda a: np.interp(a, t, env))
            lift = pulse(peak-.09, .17, .22)
            brow += 3.4*lift
            nod += .026*lift - .033*pulse(peak+.14, .10, .20)
            yaw -= .031*direction*pulse(peak+.09, .25, .31)
            cheeks += .34*pulse(peak+.15, .21, .26)
        if start-last_blink > 2.12 and start > .55:
            last_blink = start-.43
            blink = np.maximum(blink, pulse(last_blink, .038, .064))
    # Counter-rotate the eyes to keep attention near the camera.
    return [blink, nod, yaw, roll, brow, cheeks, widen, shift, rise, glance-13*yaw]



def plan(wav,meta,fps,lead=.04,still=False,max_duration=60):
    x,rate=audio(wav); duration=len(x)/rate
    if not 0 < duration <= max_duration or abs(meta['duration']-duration)>.001: raise ValueError('Duration mismatch')
    time=np.arange(math.ceil(len(x)*fps/rate))/fps+.5/fps
    ts=time+lead
    # Use a 1 ms control timeline, independently filtered for jaw, lips and rounding.
    t=np.arange(0,duration+.4,.001)
    rms=np.sqrt(np.maximum(0,np.interp(t,np.arange(0,len(x),max(1,rate//1000))/rate,
        np.add.reduceat(x*x,np.arange(0,len(x),max(1,rate//1000)))/max(1,rate//1000))))
    def blur(v,s):
        kernel=np.exp(-.5*(np.arange(-4*s,4*s+1)/s)**2)
        return np.convolve(v,kernel/kernel.sum(),mode='same')
    env=blur(rms,32)
    env=np.clip(env/max(np.percentile(env,90),.001),0,1.1)
    control = np.zeros((4, len(t)))
    contacts, gestures = [], []
    last, stress_start = -1, None
    for p in meta['phonemes']:
        a, b, s = p['start'], p['end'], p['ph']
        if not (0 <= a <= b <= duration+.03 and a >= last-.001):
            raise ValueError('Bad phoneme timing')
        last = a
        if s in ('ˈ', 'ˌ'):
            # Kokoro assigns actual voiced time to stress marks. Reserve this span
            # for the vowel onset so the jaw doesn't close inside a syllable.
            stress_start = a if stress_start is None else stress_start
            continue
        if s in '.?!,:;— ':
            stress_start = None
            continue
        if s == 'ː':
            if gestures:
                gestures[-1] = (gestures[-1][0], b, gestures[-1][2])
            continue
        if s not in SOUNDS and s not in GLIDES:
            raise ValueError('Unmapped phoneme '+ascii(s))
        start = a if stress_start is None else stress_start
        stress_start = None
        parts = GLIDES.get(s, s)
        for j, ch in enumerate(parts):
            # Give the stressed nucleus time to develop before the off-glide.
            split = start+.61*(b-start)
            gestures.append((start if j == 0 else split,
                             split if j+1 < len(parts) else b, SOUNDS[ch]))
        if s in 'mpbfvθðl':
            contacts.append((a, b, s, p['word']))
    if not gestures:
        raise ValueError('No gestures')
    for j, (a, b, v) in enumerate(gestures):
        if j+1 < len(gestures) and gestures[j+1][0]-b < .13:
            b = gestures[j+1][0]
        control[:, round(a*1000):round(b*1000)] = np.array(v)[:, None]

    # Long support for the mandible, shorter for lips. Quieter plosives can
    # briefly stop airflow without returning the entire jaw to its rest pose.
    activity = blur(np.clip((env-.018)/.135, 0, 1), 38)
    target = control[0]*(.82+.25*env)*activity
    jaw = blur(target, 48)
    jaw = np.interp(t-.009, t, jaw)
    part = blur(control[1]*(.84+.24*env)*activity, 32)
    gap = .53*part+.54*jaw
    rnd = blur(control[2]*activity, 40)
    teeth = blur(control[3]*activity, 31)

    bite, tongue, seal = np.zeros((3, len(t)))
    for a, b, s, word in contacts:
        mid = (a+b)*.5
        def strength(width, edge):
            dist = np.maximum(np.abs(t-mid)-max(width, .5*(b-a)-.014), 0)
            return np.exp(-.5*(dist/edge)**2)
        if s in 'mpb':
            seal = np.maximum(seal, strength(.021, .025))
        elif s in 'fv':
            bite = np.maximum(bite, strength(.015, .028))
        else:
            tongue = np.maximum(tongue, strength(.009, .026)*(.46 if s == 'l' else 1))
    # Lips can meet while the mass of the jaw is already on its next arc.
    jaw *= 1-.26*blur(seal, 23)-.13*blur(bite, 20)
    gap = (gap*(1-bite)+bite*4.2)*(1-seal)
    teeth = (teeth*(1-bite)+bite*3.7)*(1-seal)
    gap += 1.2*tongue*(1-bite)*(1-seal)
    rnd *= 1-.66*bite


    seq=[np.interp(ts,t,v) for v in [jaw,gap,rnd,teeth,bite,tongue,seal]]
    face = expression(time, meta['phonemes'], t, env)
    seq.extend(np.zeros_like(v) if still else v for v in face)
    poses=np.stack(seq,axis=1)
    if not np.isfinite(poses).all():raise ValueError('Nonfinite pose')
    events=[]
    for a,b,s,word in contacts:
        k=int(np.argmin(abs(ts-(a+b)*.5)))
        c=poses[k]
        events.append(dict(word=word,phone=s,frame=k,lead_adjusted_ms=round(1000*(ts[k]-(a+b)*.5),1),
                           gap_px=round(c[1],2),bite=round(c[4],2),tongue=round(c[5],2)))
    return poses,events,duration

