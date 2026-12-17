# SPDX-License-Identifier: Apache-2.0
"""Build the second portrait test from timed local Kokoro segments."""
import json,wave
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicSpline
import motion

ROOT=Path('build/visual_speech')
RATE=24000
FPS=30
def mix():
    clips=[]; lines=[]; phones=[]; samples=0
    for i in range(13):
        m=json.loads((ROOT/f'{i}.json').read_text(encoding='utf8'))
        x=np.load(ROOT/f'{i}.npy').astype(float)
        # Preserve room before the first plosive and after the final consonant.
        trim=round([.23,.19,.05,.21,.19,.05,.20,.20,.19,.29,.27,.16,0][i]*RATE)
        if trim:x=x[:-trim]
        offset=samples/RATE
        lines.append(dict(text=m['text'],start=offset,speed=m['speed']))
        for p in m['phonemes']:
            if p['ph']=='T':p['ph']='ɾ'
            if i==10:p['word']='pa-ta-ka' if p['word'].startswith('p') else 'ooh-ee'
            p.update(start=round(offset+p['start'],5),end=round(offset+p['end'],5),line=i)
            phones.append(p)
        if i==2:
            a,b=[next(p['start'] for p in phones if p['word']==w) for w in ('quiet','booming')]
            timeline=offset+np.arange(len(x))/RATE
            x*=np.interp(timeline,[a-.15,a,a+.52,b-.18,b+.04,b+.94],[1,.54,.54,.93,1.47,1.27])
        ramp=np.linspace(0,1,192)**2
        x[:192]*=ramp;x[-192:]*=ramp[::-1]
        clips.append(x)
        samples+=len(x)
    y=.95*np.tanh(1.94*np.concatenate(clips))
    with wave.open('Visual_Speech.wav','wb') as w:
        w.setparams((1,2,RATE,0,'NONE','not compressed'))
        w.writeframes(np.rint(y*32767).astype('<i2').tobytes())
    meta=dict(duration=len(y)/RATE,voice=m['voice'],lines=lines,phonemes=phones)
    (ROOT/'speech.json').write_text(json.dumps(meta,indent=1),encoding='utf8')
    return meta

def animate(meta):
    p,contacts,d=motion.plan('Visual_Speech.wav',meta,FPS,lead=.035,max_duration=100)
    t=(np.arange(len(p))+.5)/FPS
    jaw,gap,rnd,show,bite,tongue,seal,blink,nod,yaw,roll,brow,cheek,wide,shift,rise,gaze=p.T
    def bell(x,w):return np.exp(-.5*((t-x)/w)**2)
    def pulse(a,b,w):return np.exp(-.5*(np.maximum(0,np.maximum(a-t,t-b))/w)**2)
    def word(s):return next(ph['start'] for ph in meta['phonemes'] if ph['word']==s)
    # Support contact during quiet fricatives. Keep dental tongue separate from L.
    dental=np.zeros_like(t)
    flare=np.zeros_like(t)
    for ph in meta['phonemes']:
        a,b=ph['start']-.035,ph['end']-.035
        if ph['ph'] in 'θð':
            dental=np.maximum(dental,pulse(a+.009,b-.009,.024))
        if ph['ph'] in 'ʃʒʧʤ':
            flare=np.maximum(flare,pulse(a+.008,b-.008,.035))
        if ph['line']==10 and ph['ph'] in 'tk':
            beat=bell((a+b)/2,.022)
            gap*=1-.34*beat
            jaw*=1-.13*beat
    gap[:]=np.maximum(gap,10.6*dental*(1-bite)*(1-seal))
    show[:]=np.maximum(show,3.9*dental*(1-seal))
    tongue[:]=np.maximum(tongue,dental)*(1-bite)*(1-seal)
    rnd[:]=np.clip(rnd+.18*flare,-.26,1.)
    # Maintain rounded vowels across low-energy transitions.
    rnd[:]=np.where(rnd>0,np.minimum(1,rnd*1.09),rnd)
    rnd*=1-.82*seal
    # Keep the head quieter for the fast articulation test.
    fast=pulse(word('pa-ta-ka'),word('market')+.35,.26)
    nod*=.77-.25*fast;yaw*=.77-.22*fast;roll*=.84-.26*fast
    brow[:]=np.clip(brow,-1.4,7.6)
    cheek[:]=np.clip(cheek,0,1)
    wide[:]=np.clip(wide,0,2.4)
    rng=np.random.default_rng(57)
    knots=np.arange(-1,d+4,2.65)
    def drift():return CubicSpline(knots,rng.uniform(-1,1,len(knots)))(t)
    shift*=1.46;shift+=5*drift()
    yaw+=.027*drift();roll+=.02*drift();nod+=.023*drift()
    rise*=1.31;gaze*=1.4
    for line in meta['lines'][1:]:
        gaze+=rng.uniform(-1.9,1.9)*bell(line['start']+.13,.109)
    smile=bell(word('Thank')+.24,.41)+.94*bell(d-.35,.45)
    cheek+=.57*smile
    chest=1.9*np.sin(t*1.42)+sum(2.15*bell(line['start']+.09,.278) for line in meta['lines'][1:])
    poses=np.column_stack((p,chest))
    np.savetxt(ROOT/'poses.txt',poses,fmt='%.7f')
    for contact in contacts:
        row=poses[contact['frame']]
        contact.update(gap_px=round(float(row[1]),3),tongue=round(float(row[5]),3))
    (ROOT/'contacts.json').write_text(json.dumps(contacts,indent=1),encoding='utf8')
    print(d,len(p),len(contacts),np.round([m['start'] for m in meta['lines']],3))
    print([(s,round(word(s),3)) for s in ['five','these','three','threads','blue','moon','father','judge','toy','pa-ta-ka','ooh-ee','Bob']])
if __name__=='__main__':animate(mix())

