# SPDX-License-Identifier: Apache-2.0
"""Standalone, transactional OpenStage Avatar speaker jobs. Run from project root."""
import argparse,hashlib,json,os,shutil,subprocess as sp,sys,tempfile,time,wave
from pathlib import Path
from functools import lru_cache
if __name__=='__main__' and sys.flags.isolated:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import scipy
import bench,delivery11,runtime34,stage44,speech45,gpu54,motion55
from present09 import stamp
from render_v8 import ACTORS

ENGINE='portrait10.rs'
DELIVERIES={'conversational':0.,'expressive':1.}
DEFAULT_PROJECTION=DELIVERIES['expressive']
SOURCES=[ENGINE,'stage44.py','motion55.py','expressive16.py','delivery11.py','runner12.py','present09.py','timing05.py','motion.py','acting08.py','bench.py','render_v8.py']
def digest(path):
    with open(path,'rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def write(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False),encoding='utf8')

def describe(actor,src,profile,intensity,projection=DEFAULT_PROJECTION,*,alpha=False,backend='cpu'):
    if not 0<=projection<=1.5:raise ValueError('Projection must be between 0 and 1.5')
    mode=next((name for name,value in DELIVERIES.items() if value==projection),'custom')
    skin=Path(ACTORS[actor][0])
    files={'voice':src/'voice.wav','timing':src/'timing.json'}
    if profile:
        if actor!='man':raise ValueError('Custom fitting uses the neutral man template')
        skin=profile/'skin.rgb'
        stage=stage44.find(profile)
        if stage:files['stage']=stage
        files.update(profile=profile/'profile.txt',fit=profile/'fit.json')
    files['skin']=skin
    if skin.stat().st_size!=1200*1490*3:raise ValueError('Invalid texture dimensions')
    motion=json.loads(files['fit'].read_text(encoding='utf8')).get('motion','standard') if profile else 'standard'
    if motion not in ('standard','soft-neutral'):raise ValueError('Unknown portrait motion')
    spec=dict(schema=1,engine='OpenStage Avatar 25',actor=actor,motion=motion,intensity=float(intensity),projection=float(projection),delivery=mode,
              fps=30,width=960,height=1192,clock='PCM samples',timing='provided phonemes',
              inputs={k:digest(v) for k,v in files.items()},code={k:digest(k) for k in SOURCES},
              tools=runtime34.tools(actor,motion,digest(ENGINE)),
              scipy=scipy.__version__,numpy=np.__version__,python=sys.version.split()[0])
    if backend!='cpu':
        if backend not in (('vulkan',) if alpha else gpu54.H264):raise ValueError('Incompatible render device.')
        spec['code']['gpu54.py']=digest('gpu54.py')
        spec['backend']=backend
    if alpha:
        if 'stage' not in files:raise ValueError('A full transparent portrait is required.')
        spec['format']='webm-alpha'
        spec['code']['transparent43.py']=digest('transparent43.py')
    key=hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()
    return key,spec,files

def validate(src):
    meta=json.loads((src/'timing.json').read_text(encoding='utf-8-sig'))
    with wave.open(str(src/'voice.wav'),'rb') as w:
        if (w.getframerate(),w.getnchannels(),w.getsampwidth())!=(24000,1,2):
            raise ValueError('Expected 24 kHz mono PCM16 audio')
        samples=w.getnframes()
        if len(w.readframes(samples))!=2*samples:raise ValueError('Truncated audio')
    if not 2400<=samples<=speech45.MAX_SECONDS*24000 or not abs(meta['duration']*24000-samples)<=.5:
        raise ValueError('Timing must match 0.1 to 300 seconds of audio')
    if not meta.get('captions') or not meta.get('phonemes'):
        raise ValueError('Timed captions and phonemes are required')
    previous=0
    for c in meta['captions']:
        if not (previous<=c['start']<c['end']<=samples/24000 and c['text'].strip()):
            raise ValueError('Invalid or overlapping captions')
        previous=c['end']
    return meta,samples

class Cancelled(Exception):pass

@lru_cache(maxsize=4)
def compile_worker(actor,source_hash,motion='standard'):
    # Keep executable files out of the transaction. Windows may still have
    # them open for scanning after a successful exit. Reuse only binaries
    # that were compiled by this process, never a stale one from disk.
    root=Path('build/engines')
    root.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix=actor+'-',dir=root))
    exe=folder/'worker.exe'
    flags=['--cfg','second_portrait'] if actor=='woman' else []
    if motion=='soft-neutral':
        if actor!='man':raise ValueError('A neutral base mesh is required')
        flags=['--cfg','soft_neutral']
    sp.run(['rustc','--edition=2021','-O',*flags,ENGINE,'-o',exe],check=True)
    if digest(ENGINE)!=source_hash:raise ValueError('Renderer changed during compilation')
    return exe.resolve()

def encode(folder,files,frames,emit,check,exe=None,alpha=None,backend='cpu'):
    profile=files.get('profile')
    graph='split=2[b][p];[p]crop=344:192:420:702,gblur=sigma=1.04[l];[b][l]overlay=420:702:format=rgb'
    stage=files.get('stage')
    if stage:
        sx,sy,ox,oy=stage44.layout(json.loads(files['fit'].read_text()))[1]
        mx,my=round(589*sx+ox),round(796*sy+oy)
        # Soften only the registered mouth area. Preserve the native silhouette.
        w,h=2*round(172*sx),2*round(96*sy)
        x,y=mx-w//2,my-h//2
        graph=f'split=2[b][p];[p]crop={w}:{h}:{x}:{y},gblur=sigma={1.04*sx}[l];[b][l]overlay={x}:{y}:format=rgb'
    elif profile:
        w,h,x,y=json.loads(files['fit'].read_text())['crop']
        if not all(type(i)==int for i in (w,h,x,y)) or not (0<=x<x+w<=1200 and 0<=y<y+h<=1490 and abs(w/h-960/1192)<.005):
            raise ValueError('Invalid fitted crop')
        graph+=f',crop={w}:{h}:{x}:{y}'
    graph+=',scale=960:1192:flags=lanczos,format=yuv420p'
    trace=folder/'visible.csv'
    render=[exe or folder/'worker.exe',files['skin'],folder/'poses.txt']+([profile] if profile else [])
    ff=[runtime34.media('ffmpeg'),'-nostdin','-v','error','-xerror','-f','rawvideo','-pix_fmt','rgb24',
        '-s','1200x1490','-framerate','30','-i','pipe:0','-i',files['voice'],'-vf',graph,
        *(gpu54.h264(backend,5) if not alpha else []),'-c:a','aac',
        '-b:a','160k','-movflags','+faststart',folder/'speaker.mp4']
    if stage:
        render=[exe,stage,folder/'poses.txt',profile,*map(str,(sx,sy,ox,oy)),'alpha' if alpha else 'solid']
    if alpha:
        if not stage:raise ValueError('Missing stock cutout')
        scale=gpu54.SCALE if backend=='vulkan' else 'scale=960:1192:flags=lanczos,format=yuva420p'
        ff=[runtime34.media('ffmpeg'),'-nostdin','-v','error','-xerror',*(gpu54.VULKAN if backend=='vulkan' else []),
            '-f','rawvideo','-pix_fmt','rgba',
            '-s','1200x1490','-framerate','30','-i','pipe:0','-i',files['voice'],'-i',folder/'speaker.srt',
            '-map','0:v','-map','1:a','-map','2:s','-vf',scale,
            '-c:v','libvpx-vp9','-pix_fmt','yuva420p','-auto-alt-ref','0','-row-mt','1',
            '-threads','4','-deadline','realtime','-cpu-used','5','-b:v','0','-crf','22',
            '-c:a','libopus','-b:a','96k','-c:s','webvtt','-metadata:s:s:0','language=eng',alpha]
    start=time.monotonic()
    last=-2
    last_frame=-1
    last_change=0
    flags=getattr(sp,'CREATE_NO_WINDOW',0)
    with sp.Popen(render,stdout=sp.PIPE,env=dict(os.environ,AVATAR_TRACE=str(trace)),creationflags=flags) as worker:
        encoder=None
        try:
            encoder=sp.Popen(ff,stdin=worker.stdout,creationflags=flags)
            worker.stdout.close()
            while encoder.poll() is None:
                check()
                elapsed=time.monotonic()-start
                if backend!='cpu' and elapsed-last_change>60:
                    raise gpu54.DeviceError('GPU stopped producing frames.')
                if elapsed-last>=2 and trace.exists():
                    count=trace.read_bytes().count(b'\n')
                    if count!=last_frame:last_frame,last_change=count,elapsed
                    emit('rendering',count,eta_seconds=round(elapsed*(frames-count)/count,1) if count else None)
                    last=elapsed
                time.sleep(.15)
            if encoder.returncode or worker.wait(timeout=10):
                raise RuntimeError('Video pipeline failed. See encoder diagnostics.')
        finally:
            for task in (encoder,worker):
                if task and task.poll() is None:
                    task.kill()
                    task.wait()
    return round(time.monotonic()-start,3)

def verified(dest,key,*,alpha=False):
    report=json.loads((dest/'manifest.json').read_text())
    expected={'speaker.webm' if alpha else 'speaker.mp4','speaker.srt','poses.txt','visible.csv','motion.json','contacts.json','timing.json'}
    return (report.get('key')==key and set(report['outputs'])==expected and
            all(digest(dest/f)==report['outputs'][f] for f in expected))

def run(actor,src,dest,profile=None,intensity=1.,cancel=None,projection=DEFAULT_PROJECTION,alpha=False,
        *,on_event=None,check_active=None,backend='cpu'):
    dest=dest.resolve()
    start=time.monotonic()
    done=0
    def emit(event,frames=None,**extra):
        nonlocal done
        if frames is not None:done=frames
        record=dict(event=event,job=dest.name,seconds=round(time.monotonic()-start,2),frames=done,**extra)
        if on_event:on_event(record)
        else:print(json.dumps(record),flush=True)
    def check():
        if check_active:check_active()
        if cancel and cancel.exists():raise Cancelled('Cancellation requested')
    tmp=None
    try:
        emit('preparing')
        check()
        key,spec,files=describe(actor,src,profile,intensity,projection,alpha=alpha,backend=backend)
        movie='speaker.webm' if alpha else 'speaker.mp4'
        meta,samples=validate(src)
        frames=(samples+799)//800
        if dest.exists():
            if verified(dest,key,alpha=alpha):
                emit('cached',frames,path=str(dest/movie))
                return
            raise FileExistsError('Settings changed or outputs damaged. Choose a fresh output folder.')
        dest.parent.mkdir(exist_ok=True,parents=True)
        tmp=Path(tempfile.mkdtemp(prefix='.avatar-',dir=dest.parent))
        poses,report=delivery11.performance(files['voice'],meta,intensity)
        report.update(delivery=spec['delivery'],projection=projection)
        if projection:
            import expressive16
            poses=expressive16.project(poses,meta,files['voice'],projection)
            report['projected_peak_step']=float(abs(np.diff(poses[:,1])).max())
        poses=motion55.refine(poses,report)
        if poses.shape!=(frames,18) or not np.isfinite(poses).all():raise ValueError('Invalid motion')
        np.savetxt(tmp/'poses.txt',poses,fmt='%.7f')
        write(tmp/'motion.json',report)
        shutil.copyfile(files['timing'],tmp/'timing.json')
        subs='\n\n'.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i,c in enumerate(meta['captions']))
        (tmp/'speaker.srt').write_text(subs+'\n',encoding='utf8')
        check()
        exe=(runtime34.worker(actor,spec['motion'],spec['code'][ENGINE]) if runtime34.PACKAGED
             else compile_worker(actor,spec['code'][ENGINE],spec['motion']))
        check()
        try:
            seconds=encode(tmp,files,frames,emit,check,exe,alpha=tmp/movie if alpha else None,backend=backend)
            emit('verifying',frames)
            check()
            if alpha:
                from transparent43 import probe
                streams=probe(tmp/movie,frames,meta['captions'],samples)
            else:streams=bench.check(tmp/movie,samples/24000,30,frames)
        except (RuntimeError,ValueError,sp.SubprocessError) as exc:
            check()
            if backend=='cpu':raise
            raise gpu54.DeviceError(str(exc)) from exc
        vis=np.loadtxt(tmp/'visible.csv',delimiter=',',dtype=int)
        audit=delivery11.audit(meta,poses,vis)
        if audit['leaks']:
            raise ValueError(f"Exposed interior at full closure on frames {audit['leaks'][:8]}")
        write(tmp/'contacts.json',audit)
        if key!=describe(actor,src,profile,intensity,projection,alpha=alpha,backend=backend)[0]:raise ValueError('Inputs changed during render')
        manifest=dict(key=key,spec=spec,samples=samples,frames=frames,streams=streams,
                      paths={k:str(v) for k,v in files.items()},render_seconds=seconds,
                      times_realtime=round(seconds*24000/samples,3),flags=len(audit['flags']),leaks=audit['leaks'],
                      outputs={f.name:digest(f) for f in tmp.iterdir() if f.is_file()})
        write(tmp/'manifest.json',manifest)
        if not verified(tmp,key,alpha=alpha):raise ValueError('Output verification failed')
        check()
        tmp.rename(dest)
        tmp=None
        emit('complete',frames,path=str(dest/movie),flags=len(audit['flags']),leaks=audit['leaks'],
             audio=streams['audio']['duration'],video=streams['video']['duration'])
    except (KeyboardInterrupt,Cancelled):
        emit('cancelled')
        raise Cancelled() from None
    except Exception as e:
        emit('failed',reason=str(e),device_error=isinstance(e,gpu54.DeviceError))
        raise
    finally:
        if tmp is not None:shutil.rmtree(tmp)

def arguments(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('actor',choices=ACTORS)
    p.add_argument('src',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('--profile',type=Path)
    p.add_argument('--intensity',type=float,default=1.)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--delivery',choices=DELIVERIES,help='Default is expressive')
    mode.add_argument('--projection',type=float,default=DEFAULT_PROJECTION,help='Custom strength from 0 to 1.5')
    p.add_argument('--cancel',type=Path)
    p.add_argument('--alpha',action='store_true',help='Render a transparent WebM directly.')
    p.add_argument('--backend',choices=gpu54.LABELS,default='cpu')
    args=vars(p.parse_args(argv))
    delivery=args.pop('delivery')
    if delivery:args['projection']=DELIVERIES[delivery]
    return args

if __name__=='__main__':
    try:run(**arguments())
    except Cancelled:sys.exit(130)
    except Exception:sys.exit(1)
