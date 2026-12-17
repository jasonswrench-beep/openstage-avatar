# SPDX-License-Identifier: Apache-2.0
"""Local authoring preview. Jobs stay on this computer."""
from pathlib import Path
from dataclasses import dataclass
import hashlib,json,os,subprocess as sp,sys,tempfile,time
import runner12,bench
from compare_v8 import audio_hash

ROOT=Path(__file__).resolve().parent
import runtime34,queue37,speech45,batch53,gpu54
CACHE=runtime34.CACHE
LAUNCH=runtime34.speech_python()
PRESENTERS={name:(actor,None) for name,actor in [('Studio 01','woman'),('Studio 02','man')]
            if (ROOT/runner12.ACTORS[actor][0]).is_file()}
for k,n in enumerate((11,25,49,54,56,60),3):
    folder=ROOT/f'build/v18/face{n}'
    if all((folder/name).exists() for name in ['skin.rgb','profile.txt','fit.json']):
        PRESENTERS[f'Studio {k:02}']=('man',folder)
neutral=ROOT/'build/v23/neutral'
if all((neutral/name).is_file() for name in ('skin.rgb','profile.txt','fit.json')):
    PRESENTERS['Studio 09']=('man',neutral)
import portraits24
PERSONAL=runtime34.DATA/'Presenters'
for name,entry in portraits24.catalog(PERSONAL).items():
    PRESENTERS.setdefault(name,entry)
import stock29
STOCK_ALIASES={}
labels=stock29.read(ROOT/'presenters32.json')
for name,entry in stock29.entries().items():
    folder=entry[1]
    label=labels.get(folder.name)
    if label and folder.parent==stock29.ROOT/'Catalog' and runner12.digest(folder/'fit.json')==label['fit']:
        STOCK_ALIASES[name]=stock29.register(PRESENTERS,label['name'],entry)
    else:stock29.register(PRESENTERS,name,entry)
DEFAULT_PRESENTER=next(iter(PRESENTERS),'')
named=sorted(STOCK_ALIASES.values())
FIRST_HEAD=named[0] if named else DEFAULT_PRESENTER
PRESENTERS={**{k:PRESENTERS[k] for k in named},**PRESENTERS}
ENGLISH=('af_alloy af_aoede af_bella af_heart af_jessica af_kore af_nicole af_nova af_river af_sarah af_sky '
         'am_adam am_echo am_eric am_fenrir am_liam am_michael am_onyx am_puck am_santa '
         'bf_alice bf_emma bf_isabella bf_lily bm_daniel bm_fable bm_george bm_lewis').split()
VOICES={key[3:].title()+(' (UK)' if key.startswith('b') else ''):key for key in ENGLISH}
MODES={'Expressive':1.,'Conversational':0.}
SAMPLE=(ROOT/'Listening.txt').read_text(encoding='utf-8-sig').strip()
FLAGS=getattr(sp,'CREATE_NO_WINDOW',0)
SPEEDS=('0.80','0.90','0.95','1.00','1.10','1.20')

@dataclass(frozen=True)
class Recording:
    folder:Path
    script:str
    voice:str
    speed:float
    author:bool
    hashes:tuple
    cues:tuple=()
    def matches(self,job):
        return (self.author==(job.imported is not None) and self.script==job.script() and self.cues==job.cues and
                (self.author or (self.voice,self.speed)==(job.voice,job.speed)))

    def verify(self):
        if tuple(runner12.digest(self.folder/f) for f in ('voice.wav','timing.json'))!=self.hashes:
            raise ValueError('The local project recording changed. Reopen the saved project.')
        return self.folder

@dataclass(frozen=True)
class Job:
    text:str
    presenter:str=DEFAULT_PRESENTER
    voice:str='Heart'
    style:str='Expressive'
    speed:float=.95
    imported:Path|None=None
    recording:Recording|None=None
    include_portrait:bool=False
    cues:tuple=()
    def script(self):
        return '\n'.join(t.strip() for t in self.text.splitlines() if t.strip())

def ensure_active(cancel):
    if cancel.is_set():raise runner12.Cancelled()

def narration_dir(job):
    key=hashlib.sha256(json.dumps([VOICES[job.voice],job.speed,job.script(),job.cues,runner12.digest(ROOT/'speech45.py'),runner12.digest(ROOT/'narrate09.py'),
                                     runner12.digest(ROOT/'make_reading.py'),runner12.digest(ROOT/'voices34.py')]).encode()).hexdigest()
    return CACHE/'narration'/key

def available_audio(job):
    speech45.checked(job.cues,job.text,job.imported is not None)
    if job.recording is not None and job.recording.matches(job):
        return job.recording.verify()
    if job.imported is not None:
        import author21
        folder,meta=author21.prepare(job.imported,CACHE)
        if '\n'.join(q['text'] for q in meta['captions'])!=job.text:
            raise ValueError('The source captions changed. Reload the recording.')
        return folder
    for sub in ('v9/listen','v9/listen_b','v12/feedback'):
        folder=ROOT/'build'/sub
        if not (folder/'timing.json').exists() or not (folder/'voice.wav').exists():continue
        m=json.loads((folder/'timing.json').read_text('utf8'))
        if not job.cues and m['voice']==VOICES[job.voice] and m['speed']==job.speed and '\n'.join(c['text'] for c in m['captions'])==job.script():
            return folder
    dest=narration_dir(job)
    if dest.exists():
        try:
            hashes=json.loads((dest/'hashes.json').read_text())
            if all(runner12.digest(dest/f)==hashes[f] for f in ('voice.wav','timing.json')):
                return dest
        except (TypeError,ValueError,KeyError,OSError):pass
    return None

def narration(job,notify,cancel):
    with queue37.slot(CACHE,notify,cancel):
        return _narration(job,notify,cancel)

def _narration(job,notify,cancel):
    text=job.script()
    if not text:raise ValueError('Write at least one line of narration.')
    if not .65<=job.speed<=1.5:raise ValueError('Select a speed from 0.65 to 1.5.')
    voice=VOICES[job.voice]
    cached=available_audio(job)
    if cached:
        notify('Using recorded narration',8)
        return cached
    dest=narration_dir(job)
    if not LAUNCH.is_file():raise FileNotFoundError('Install local narration or set OPENSTAGE_NARRATION_PYTHON. The included samples work offline.')
    runtime34.verify_speech([voice])
    ensure_active(cancel)
    notify('Repairing cached audio' if dest.exists() else 'Recording your script locally',4)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        d=Path(temp)
        script=d/'lines.txt'
        script.write_text(text,encoding='utf8')
        if job.cues:runner12.write(d/'reading.json',job.cues)
        batch=batch53.active.get()
        if batch:
            batch.record(LAUNCH,d,voice,job.speed,cancel)
        else:
            with (d/'voice.log').open('wb') as log:
                with sp.Popen([LAUNCH,'-I','-B',ROOT/'narrate09.py',script,d/'voice','--voice',voice,
                               '--speed',str(job.speed),*(['--reading',d/'reading.json'] if job.cues else [])],cwd=ROOT,stdout=log,stderr=sp.STDOUT,creationflags=FLAGS) as proc:
                    while proc.poll() is None:
                        if cancel.wait(.15):
                            proc.kill();proc.wait()
                            raise runner12.Cancelled()
            if proc.returncode:
                lines=(d/'voice.log').read_text('utf8',errors='replace').splitlines()
                reason=next((x for x in lines if x.startswith(('ValueError:','RuntimeError:','FileNotFoundError:'))),'Check that the selected voice is installed.')
                raise ValueError('Narration failed. '+reason)
        runner12.validate(d/'voice')
        runner12.write(d/'voice/hashes.json',{f:runner12.digest(d/'voice'/f) for f in ['voice.wav','timing.json']})
        ensure_active(cancel)
        queue37.commit(d/'voice',dest)
    return dest

def speaker(job,src,notify,cancel,*,alpha=False):
    with queue37.slot(CACHE,notify,cancel):
        return gpu54.render('alpha' if alpha else 'portrait',cancel,
            lambda label:notify('Rendering  /  '+label,10),
            lambda backend:_speaker(job,src,notify,cancel,alpha=alpha,backend=backend))

def _speaker(job,src,notify,cancel,*,alpha=False,backend='cpu'):
    actor,profile=PRESENTERS[job.presenter]
    mode=MODES[job.style]
    key,_,_=runner12.describe(actor,src,profile,1,mode,alpha=alpha,backend=backend)
    _,samples=runner12.validate(src)
    frames=(samples+799)//800
    dest=CACHE/'takes'/key
    if dest.exists():
        try:valid=runner12.verified(dest,key,alpha=alpha)
        except (TypeError,KeyError,ValueError,AttributeError,OSError):valid=False
        if valid:
            notify(('Reusing verified WebM' if alpha else 'Reusing verified presenter video')+'  /  '+gpu54.LABELS[backend],90)
            return dest
    ensure_active(cancel)
    dest.parent.mkdir(parents=True,exist_ok=True)
    notify('Rebuilding damaged video' if dest.exists() else 'Preparing the presenter',12)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        d=Path(temp)
        def update(event):
            if event['event']=='rendering':
                n=event['frames']
                eta=event.get('eta_seconds')
                left=f' · about {max(1,round(eta))}s left' if eta and n>20 and eta>0 else ''
                notify(f'{gpu54.LABELS[backend]}  /  Frame {n:,} of {frames:,}'+left,12+76*n/frames)
            elif event['event']=='verifying':notify('Checking transparency and captions' if alpha else 'Checking speech and playback',89)
        # A batch already runs off the UI thread. Reuse the loaded motion code
        # for full portraits, keeping the native renderer and encoder isolated.
        if alpha and batch53.active.get() is not None:
            runner12.run(actor,src,d/'take',profile,projection=mode,alpha=True,
                         on_event=update,check_active=lambda:ensure_active(cancel),backend=backend)
        else:
            _isolated(d,actor,src,profile,job.style,alpha,update,cancel,backend)
        if not runner12.verified(d/'take',key,alpha=alpha):raise ValueError('Render integrity check failed.')
        ensure_active(cancel)
        queue37.commit(d/'take',dest)
    return dest

def _isolated(d,actor,src,profile,style,alpha,update,cancel,backend):
    stop=d/'cancel'
    py=Path(sys.executable)
    if not runtime34.PACKAGED:
        # Developer Python may only have per-user NumPy. Keep the worker isolated.
        desktop=ROOT/'build/WindowsPreview/Runtime/Python/python.exe'
        if desktop.is_file():py=desktop
    if py.name.lower()=='pythonw.exe':py=py.with_name('python.exe')
    args=[py,'-I','-B','-u',ROOT/'runner12.py',actor,src,d/'take','--delivery',style.lower(),'--cancel',stop]
    if profile:args+=['--profile',profile]
    if alpha:args+=['--alpha']
    args+=['--backend',backend]
    failure='Render failed. Check the portrait and local renderer in System check.'
    with (d/'events').open('wb') as out,(d/'diagnostics').open('wb') as err:
        with sp.Popen(args,cwd=ROOT,stdout=out,stderr=err,creationflags=FLAGS) as proc:
            last=0
            while proc.poll() is None:
                if cancel.is_set() and not stop.exists():stop.touch()
                for line in (d/'events').read_bytes().splitlines()[last:]:
                    try:event=json.loads(line)
                    except ValueError:break
                    last+=1
                    update(event)
                time.sleep(.2)
    ensure_active(cancel)
    if proc.returncode:
        for line in (d/'events').read_bytes().splitlines():
            try:event=json.loads(line)
            except ValueError:continue
            if event['event']=='failed':
                failure=event.get('reason',failure)
                if event.get('device_error'):raise gpu54.DeviceError(failure)
                raise RuntimeError(failure)
        if backend!='cpu':raise gpu54.DeviceError(failure)
        raise RuntimeError(failure)

def verify_captions(movie,expected):
    # Each local mov_text sample starts with a two-byte length and UTF-8 text.
    # Decoding back to SRT can invent font tags, so compare the actual samples.
    packets=json.loads(sp.check_output([runtime34.media('ffprobe'),'-v','error','-select_streams','s:0',
        '-show_entries','packet=pts_time,duration_time,pos,size','-of','json',movie],
        creationflags=FLAGS)).get('packets',[])
    actual=[]
    with Path(movie).open('rb') as stream:
        for p in packets:
            stream.seek(int(p['pos']))
            header=stream.read(2)
            size=int.from_bytes(header,'big')
            if len(header)!=2 or size+2>int(p['size']):raise ValueError('Invalid MP4 caption sample.')
            if not size:continue  # Blank sample between spoken lines.
            raw=stream.read(size)
            if len(raw)!=size:raise ValueError('Incomplete MP4 caption sample.')
            start=round(float(p['pts_time'])*1000)
            actual.append((start,start+round(float(p['duration_time'])*1000),raw.decode('utf8')))
    wanted=[(round(c['start']*1000),round(c['end']*1000),c['text']) for c in expected]
    if not wanted or actual!=wanted:raise ValueError('Caption timing or text changed.')

def create(job,out,notify,cancel,lesson=None):
    ensure_active(cancel)
    if out.suffix.lower()!='.mp4':raise ValueError('Choose an MP4 filename.')
    if out.exists():raise FileExistsError('Choose a new filename to keep your existing video.')
    if not out.parent.is_dir():raise ValueError('Select an existing destination folder.')
    if lesson is not None:
        import lesson13,lessons26
        captions=lessons26.lines(job.text)
        lessons26.validate(lesson,captions)
    CACHE.mkdir(parents=True,exist_ok=True)
    src=narration(job,notify,cancel)
    ensure_active(cancel)
    if lesson is not None:
        lessons26.check_timing(lesson,captions,runner12.validate(src)[0])
    take=speaker(job,src,notify,cancel)
    ensure_active(cancel)
    data=json.loads((take/'manifest.json').read_text())
    if lesson is not None:
        lesson13.export(take,lesson,out,cancel,notify)
        notify('Lesson ready' if not data['flags'] else f"Review {data['flags']} possible contact issues",100)
        return take
    notify('Embedding selectable captions',93)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        movie=Path(temp)/'preview.mp4'
        sp.run([runtime34.media('ffmpeg'),'-nostdin','-v','error','-xerror','-i',take/'speaker.mp4','-i',take/'speaker.srt',
                '-map','0:v:0','-map','0:a:0','-map','1:s:0','-c:v','copy','-c:a','copy','-c:s','mov_text',
                '-metadata:s:s:0','language=eng','-metadata','comment=AI presenter | OpenStage Avatar',
                '-movflags','+faststart',movie],check=True,creationflags=FLAGS)
        streams=bench.check(movie,data['samples']/24000,30,data['frames'])
        if 'subtitle' not in streams or audio_hash(take/'speaker.mp4')!=audio_hash(movie):
            raise ValueError('Final soundtrack or caption check failed.')
        verify_captions(movie,json.loads((take/'timing.json').read_text(encoding='utf-8-sig'))['captions'])
        ensure_active(cancel)
        if out.exists():raise FileExistsError(out)
        movie.rename(out)
    notify('Ready to play' if not data['flags'] else f"Ready • Review {data['flags']} possible contact issues",100)
    return take
