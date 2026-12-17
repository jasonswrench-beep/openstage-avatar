# SPDX-License-Identifier: Apache-2.0
"""Generate timing and voice locally with OpenStage Author's Python 3.12."""
import argparse,sys,wave,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))

def synthesize(script,folder,voice,speed,reading=None):
    import speech45
    import voices34
    from make_reading import torch,np
    if not .65<=speed<=1.5:raise ValueError('Supported speeds are 0.65 to 1.5')
    lines=[s.strip() for s in script.read_text(encoding='utf-8-sig').splitlines() if s.strip()]
    if not lines:raise ValueError('No text')
    folder.mkdir(exist_ok=True,parents=True)
    if any((folder/name).exists() for name in ('voice.wav','timing.json')):raise FileExistsError('Use a new folder')
    cues=speech45.checked(json.loads(reading.read_text('utf8')) if reading else [],'\n'.join(lines))
    table={i:(say,pause,style) for i,say,pause,style in cues}
    pipe=voices34.pipeline(voice)
    torch.manual_seed(74)
    audio=[np.zeros(7200)]
    phones=[]
    captions=[]
    elapsed=7200
    for i,line in enumerate(lines):
        start=elapsed/24000
        spoken,pause,style=table.get(i+1,speech45.DEFAULT)
        factor,gain=speech45.STYLES[style]
        rate=max(.65,min(1.5,speed*factor))
        for res in pipe(spoken or line,voice=voice,speed=rate,split_pattern=None):
            y=res.audio.detach().cpu().numpy().flatten()
            dur=res.pred_dur.tolist()
            if len(dur)!=len(res.phonemes)+2:raise ValueError('Unexpected duration vector')
            at=elapsed/24000 + max(0,dur[0]-3)/40
            words=[]
            for tok in res.tokens or []:
                words.extend([tok.text]*len(tok.phonemes or ''))
                if tok.whitespace:words.append(' ')
            for j,symbol in enumerate(res.phonemes):
                end=at+dur[j+1]/40
                if symbol!=' ':
                    word=words[j] if j<len(words) else line
                    phones.append(dict(ph=symbol,start=round(at,6),end=round(end,6),line=i,word=word))
                at=end
            if gain!=1. and len(y):y=y*min(gain,.995/max(.001,float(np.abs(y).max())))
            audio.append(y)
            elapsed+=len(y)
        if elapsed/24000==start:raise ValueError(f'No voice for line {i+1}')
        captions.append(dict(text=line,start=start,end=elapsed/24000))
        audio.append(np.zeros(pause*24))
        elapsed+=pause*24
        if elapsed>speech45.MAX_SECONDS*24000:raise ValueError('This reading exceeds five minutes. Use Export > Split into clips, or shorten the script.')
    meta=dict(reading=cues,voice=voice,speed=speed,phonemes=phones,duration=elapsed/24000,captions=captions)
    with wave.open(str(folder/'voice.wav'),'wb') as w:
        w.setparams((1,2,24000,0,'NONE','not compressed'))
        w.writeframes(np.rint(np.clip(np.concatenate(audio),-1,1)*32767).astype('<i2').tobytes())
    (folder/'timing.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
    print(len(phones),'phones',meta['duration'],'seconds',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('script',type=Path)
    p.add_argument('folder',type=Path)
    p.add_argument('--voice',default='af_heart')
    p.add_argument('--speed',type=float,default=.95)
    p.add_argument('--reading',type=Path)
    a=p.parse_args()
    synthesize(a.script,a.folder,a.voice,a.speed,a.reading)

