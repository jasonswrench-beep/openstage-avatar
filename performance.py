# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import json, wave
import numpy as np
from scipy import signal
import motion

root=Path("build/phrases")
rate=24000
fps=30
rng=np.random.default_rng(103)
def sec(d):return round(rate*d)
def clock(d):return np.arange(sec(d))/rate
def read(i):return np.load(root/f'{i}.npy').astype(float)
def noise(t,lo,hi):
    y=signal.sosfilt(signal.butter(3,(lo,hi),'bandpass',fs=rate,output='sos'),rng.standard_normal(len(t)))
    return y/y.std()
def breath(duration,opening):
    t=clock(duration);u=t/duration
    y=noise(t,280,4100)*.21+noise(t,opening*.8,opening*1.18)*.56+noise(t,1400,2000)*.29+noise(t,3300,5100)*.1
    return y*np.sin(np.pi*u)**1.3*(.7+.6*u)
def clip(i,a,b,factor):
    q=read(i)[sec(a):sec(b)]
    q=signal.resample(q,round(len(q)*factor))
    n=sec(.022);r=np.linspace(0,1,n)**2
    q[:n]*=r;q[-n:]*=r[::-1]
    return q
def click(j):
    t=clock(.081)
    x=noise(t,800,6500)*.22
    for f,g in [(1230,.53),(2210,.65),(3350,.41),(5400,.09)]:
        x+=g*np.sin(2*np.pi*f*(1+j*.06)*t*(1-.17*np.exp(-300*t)))
    y=x*np.exp(-t*183)+.27*np.roll(x,165)*np.exp(-abs(t-.007)*225)
    return y*.112 + noise(t,600,2200)*.027*np.exp(-t*70)
def perform():
    mix=np.zeros(rate*60); events=[];phones=[]
    def place(name,t,y):
        n=sec(t)
        mix[n:n+len(y)]+=y
        events.append(dict(action=name,start=t,end=round((n+len(y))/rate,5)))
    place("inhale",.18,.039*breath(.38,1120))
    sigh=.021*breath(.87,735)
    voice=clip(6,.36,.86,1.17)
    sigh[800:800+len(voice)]+=.16*voice*np.linspace(1,.03,len(voice))
    place("sigh",.69,sigh)
    def speak(i,when):
        obj=json.loads((root/f'{i}.json').read_text(encoding='utf8'))
        wav=read(i)
        if i<5:wav=wav[:-sec(.20)]
        place(obj['text'],when,wav)
        for p in obj['phonemes']:
            p.update(start=round(p['start']+when,5),end=round(p['end']+when,5))
            if p['ph']=='T':p['ph']='\u027e'
            phones.append(p)
        return round(when+len(wav)/rate,5)
    at=1.43
    for i in range(5): at=speak(i,at)
    throat=clip(9,.35,.98,.94)
    u=np.arange(len(throat))/rate
    gruff=np.sin(2*np.pi*(29*u+6*u*u))*.42+.72
    throat=.31*throat*gruff+.024*noise(u,300,2600)*gruff*np.sin(np.pi*u/u[-1])**2
    throat *= .42+.88*np.exp(-((u-.236)/.116)**2)
    place('throat clear',at+.23,throat)
    giggle=clip(7,.32,1.00,.88)
    u=np.arange(len(giggle))/rate
    giggle= .42* giggle + .025*noise(u,460,2400)*(np.exp(-((u-.09)/.07)**2)+.75*np.exp(-((u-.28)/.08)**2))
    giggle*= (.91*np.exp(-((u-.107)/.09)**2)+np.exp(-((u-.29)/.09)**2)+.25*np.exp(-((u-.443)/.066)**2))
    place('chuckle',at+1.09,giggle)
    for j in range(2):place('tongue click',at+2.05+.265*j,click(j))
    end=speak(5,at+2.36)+.27
    y=mix[:sec(end)]
    y=.95*np.tanh(2.25*y)
    with wave.open('OpenStage_Diction.wav','wb') as w:
        w.setparams((1,2,rate,0,'NONE','not compressed'));w.writeframes(np.rint(y*32767).astype('<i2').tobytes())
    meta=dict(duration=len(y)/rate,phonemes=phones,events=events,voice="am_michael")
    Path('build/diction.json').write_text(json.dumps(meta,indent=1),encoding='utf8')
    return meta,at

def controls(meta,at):
    p,c,d=motion.plan('OpenStage_Diction.wav',meta,fps,lead=.04)
    t=(np.arange(len(p))+.5)/fps
    def beat(a,b,c=None):
        return np.exp(-.5*((t-a)/np.where(t<a,b,c or b))**2)
    def ramp(x):
        a=np.clip(x,0,1)
        return a*a*(3-2*a)
    # Trim the motion of closely grouped accents and relax through silence.
    p[:,8:12]*=[.83,.84,.94,1.]
    p[:,11]=np.clip(p[:,11],-1.8,8)
    p[:,12]=np.minimum(p[:,12],1.)
    p[:,13]=np.minimum(p[:,13],2.65)
    p[:,14]*=1.61
    p[:,15]*=1.35
    p[:,16]*=1.55
    jaw,gap,rnd,show,bite,tongue,seal,blink,nod,yaw,roll,brow,cheek,eye,shift,rise,gaze=p.T
    # Do not superimpose breath gestures on the start of speech.
    inhale=beat(.43,.119,.19)
    sigh=beat(.90,.16,.31)*ramp((1.70-t)/.22)
    jaw+=11*inhale+14*sigh;gap+=12*inhale+16*sigh
    rnd+=.38*inhale+.57*sigh
    show+=1.4*inhale+1.6*sigh
    nod+=.045*inhale-.038*sigh;brow+=3.8*inhale
    blink[:]=np.maximum(blink,beat(.98,.05,.095))
    rise+=5.7*inhale-2.2*sigh
    cough=beat(at+.31,.052,.065)+.86*beat(at+.46,.049,.074)
    laugh=beat(at+1.205,.052,.066)+.91*beat(at+1.415,.057,.088)
    jaw+=7*cough+13* laugh;gap+=7*cough+15* laugh
    show+=1.6*cough+5* laugh
    smile=beat(at+1.36,.23,.42)
    cheek+=1.37*smile;eye-=1.15*smile;rnd-=.2*smile
    blink[:]=np.maximum(blink,beat(at+.354,.044,.07))
    nod+=-.064*beat(at+.41,.119,.2)+.038*smile-.033*laugh
    yaw+=.041*beat(at+.56,.27,.5)
    rise+=-3*cough+2.7*laugh
    for center in (at+2.05,at+2.315):
        a=beat(center-.03,.045,.023)
        b=beat(center+.031,.044,.055)
        tongue+=.98*a; jaw+=4*a+7.1*b;gap+=5*a+8*b;show+=2.8*b
    # Gentle carriage changes in addition to the emphasis track.
    points=np.arange(-1,d+4,2.3)
    def drift():
        from scipy.interpolate import CubicSpline
        return CubicSpline(points,rng.uniform(-1,1,len(points)))(t)
    shift+=6*drift();yaw+=.026*drift();roll+=.022*drift();nod+=.023*drift()
    for i in range(6):
        gaze+=rng.uniform(-2,2)*beat(3.5+7*i,.05,.19)
    chest=7*beat(.57,.18,.42)+1.2*np.sin(1.62*t)+1.6*laugh
    p=np.column_stack((p,chest))
    np.savetxt('build/performance.txt',p,fmt='%.7f')
    print(len(p),d,len(c),np.round(p.min(0),2),np.round(p.max(0),2))
    print([(e['action'][:8],e['start'],e['end']) for e in meta['events']])
if __name__=='__main__':controls(*perform())

