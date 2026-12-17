# SPDX-License-Identifier: Apache-2.0
"""Create one neutral offline audition for each installed English voice in a single process."""
import sys,os,json,hashlib,wave,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
LINE="Welcome to OpenStage. Let's walk through an example together."

def build(keys,dest):
    import voices34
    from make_reading import np,torch
    folder=voices34.snapshot()
    dest.mkdir(exist_ok=True,parents=True)
    manifest={}
    for accent in ('a','b'):
        group=[k for k in keys if k[0]==accent]
        if not group:continue
        pipe=voices34.pipeline(group[0])
        for key in group:
            torch.manual_seed(74)
            pipe.voices[key]=torch.load(voices34.voice_file(folder,key),map_location='cpu',weights_only=True)
            audio=[r.audio.detach().cpu().numpy().flatten() for r in pipe(LINE,voice=key,speed=.95,split_pattern=None)]
            samples=np.concatenate(audio)
            if not 24000<len(samples)<240000 or not np.isfinite(samples).all() or np.max(abs(samples))<.05:
                raise ValueError('Unusable voice sample for '+key)
            with tempfile.TemporaryDirectory(dir=dest) as tmp:
                path=Path(tmp)/(key+'.wav')
                with wave.open(str(path),'wb') as wav:
                    wav.setparams((1,2,24000,0,'NONE','not compressed'))
                    wav.writeframes(np.rint(np.clip(samples,-1,1)*32767).astype('<i2').tobytes())
                manifest[key]=hashlib.sha256(path.read_bytes()).hexdigest()
                path.replace(dest/path.name)
            print('PASS',key,round(len(samples)/24000,2),flush=True)
        del pipe
    if len(manifest)!=len(keys):raise ValueError('Incomplete samples')
    (dest/'index.json').write_text(json.dumps(dict(text=LINE,samples=manifest),indent=2),encoding='utf8')

if __name__=='__main__':build(sys.argv[2:],Path(sys.argv[1]))
