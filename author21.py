# SPDX-License-Identifier: Apache-2.0
"""Import an existing Author Kokoro WAV and its measured JSON sidecar, read-only."""
import bisect,hashlib,json,shutil,tempfile,wave
from pathlib import Path
from runner12 import validate,digest,write

def convert(data,seconds):
    if not data.get('exactTimings') or not data.get('words') or not data.get('cues'):
        raise ValueError('Select Author narration with exact Kokoro sound timings and captions.')
    if not abs(data['duration']-seconds)<.001:
        raise ValueError('The recording and the timing file have different durations.')
    cues=[]
    previous=0
    for q in data['cues']:
        a,b=q['start'],q['end']
        if not previous<=a<b<=seconds+.0005 or not q['text'].strip():
            raise ValueError('Invalid or overlapping caption times.')
        cues.append(dict(start=a,end=min(b,seconds),text=q['text'].strip()))
        previous=b
    phones=[]
    starts=[q['start'] for q in cues]
    previous=0
    for word in data['words']:
        symbols=word.get('phonemes','')
        if not symbols.strip():continue
        times=word.get('times')
        if not times or len(times)!=len(symbols):
            raise ValueError('This recording lacks individual sound times. Choose a timed Kokoro take.')
        line=max(0,bisect.bisect_right(starts,(word['start']+word['end'])/2)-1)
        for ph,(a,b) in zip(symbols,times):
            if not 0<=a<=b<=seconds+.001 or a<previous-.001:
                raise ValueError('Invalid sound times in the Author recording.')
            previous=a
            if ph.isspace():continue
            phones.append(dict(ph=ph,start=a,end=b,word=word.get('text',''),line=line))
    if not phones:raise ValueError('No usable sounds in the timing file.')
    return dict(duration=seconds,source='Author Kokoro',timing='provided phonemes',
                captions=cues,phonemes=phones)

def prepare(selected,cache):
    if selected.suffix.lower() not in ('.json','.wav'):
        raise ValueError('Select a narration WAV or its timing JSON.')
    wav=selected.with_suffix('.wav')
    side=selected.with_suffix('.json')
    if not wav.is_file() or not side.is_file():
        raise ValueError('Keep the WAV and the matching JSON together with the same filename.')
    if side.stat().st_size>4194304:raise ValueError('Timing file exceeds 4 MB.')
    raw=side.read_bytes()
    data=json.loads(raw.decode('utf-8-sig'))
    with wave.open(str(wav),'rb') as w:
        if (w.getframerate(),w.getnchannels(),w.getsampwidth())!=(24000,1,2):
            raise ValueError('Select a 24 kHz mono PCM16 Author narration WAV.')
        seconds=w.getnframes()/24000
        if not .1<=seconds<=130:raise ValueError('Select a clip between 0.1 and 130 seconds.')
    meta=convert(data,seconds)
    fingerprint=digest(wav)
    key=hashlib.sha256(raw+fingerprint.encode()+digest(__file__).encode()).hexdigest()
    dest=cache/'author'/key
    if not dest.exists():
        dest.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
            stage=Path(temp)/'take'
            stage.mkdir()
            shutil.copyfile(wav,stage/'voice.wav')
            write(stage/'timing.json',meta)
            validate(stage)
            if digest(stage/'voice.wav')!=fingerprint:raise ValueError('Audio changed during import.')
            stage.rename(dest)
    if digest(dest/'voice.wav')!=fingerprint or json.loads((dest/'timing.json').read_text('utf8'))!=meta:
        raise ValueError('The local copy has changed. Remove the affected cached take and retry.')
    return dest,meta
