# SPDX-License-Identifier: Apache-2.0
"""Generate Test B with the local OpenStage Author Kokoro installation (Python 3.12)."""
import os, sys, json, wave
from pathlib import Path
import voices34
base=voices34.home()
if (Path(__file__).resolve().parent/'Runtime').is_dir():
    # A machine-wide ML cache can point into another app's inaccessible profile.
    # Set these in the speech worker before torch or any of its backends load.
    from runtime34 import CACHE
    for key,folder in [('TORCHINDUCTOR_CACHE_DIR','Inductor'),('TORCH_HOME','Torch'),('TRITON_CACHE_DIR','Triton')]:
        os.environ[key]=str(CACHE/'SpeechRuntime'/folder)
os.environ.update(HF_HOME=str(base/'huggingface'), HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", OMP_NUM_THREADS="4")
sys.path.insert(0,str(base/'site-packages'))
import numpy as np
import torch
from kokoro import KPipeline

TEXT = "Please put the blue folder by the window. Five people will review the first draft. Then we’ll choose which changes to make."
def generate():
    dest=Path("fixtures")
    dest.mkdir(exist_ok=True)
    pipe=KPipeline(lang_code='a',repo_id='hexgrad/Kokoro-82M',device="cpu")
    voice='am_michael'
    speed=0.96
    for attempt in range(3):
        audio=[]; phones=[]; offset=0.
        torch.manual_seed(7)
        for res in pipe(TEXT,voice=voice,speed=speed,split_pattern=None):
            data=res.audio.detach().cpu().numpy().flatten()
            durations=res.pred_dur.tolist()
            pos=1
            for token in res.tokens or []:
                symbols=token.phonemes or ''
                if not symbols:
                    pos+=2 if token.whitespace else 0
                    continue
                start=token.start_ts+offset
                for ph in symbols:
                    end=start+durations[pos]/40
                    phones.append(dict(ph=ph,start=round(start,5),end=round(end,5),word=token.text))
                    start=end;pos+=1
                pos+=int(bool(token.whitespace))
            audio.append(data)
            offset+=data.size/24000
        print(voice,speed,offset,ascii(''.join(p['ph'] for p in phones)),flush=True)
        if 9<=offset<=11: break
        speed=round(speed*offset/10,3)
    if not 9<=offset<=11:raise RuntimeError("Test B duration outside target")
    with wave.open(str(dest/'B.wav'),'wb') as w:
        w.setparams((1,2,24000,0,'NONE','not compressed'))
        w.writeframes(np.rint(np.clip(np.concatenate(audio),-1,1)*32767).astype('<i2').tobytes())
    meta=dict(text=TEXT,phonemes=phones,voice=voice,speed=speed,duration=offset,model="hexgrad/Kokoro-82M",revision=next((base/'huggingface/hub/models--hexgrad--Kokoro-82M/snapshots').iterdir()).name)
    (dest/'B.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
if __name__=="__main__": generate()
