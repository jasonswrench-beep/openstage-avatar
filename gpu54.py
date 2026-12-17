# SPDX-License-Identifier: Apache-2.0
"""Local render preferences and capability tests using the actual FFmpeg pipeline."""
import json,os,subprocess as sp,tempfile,time
from pathlib import Path
import runtime34 as rt

MODES=('Automatic','GPU preferred','CPU only')
LABELS={'cpu':'CPU','nvenc':'NVIDIA NVENC','qsv':'Intel Quick Sync','amf':'AMD AMF',
        'vulkan':'Vulkan GPU scaling + CPU VP9'}
H264={
    'nvenc':['-c:v','h264_nvenc','-preset','p4','-rc','constqp','-qp','16'],
    'qsv':['-c:v','h264_qsv','-preset','medium','-global_quality','16'],
    'amf':['-c:v','h264_amf','-quality','quality','-rc','cqp','-qp_i','16','-qp_p','16'],
}
VULKAN=['-init_hw_device','vulkan=vk:0','-filter_hw_device','vk']
SCALE=('hwupload,libplacebo=w=960:h=1192:downscaler=lanczos:format=rgba:dithering=none,'
       'hwdownload,format=rgba,format=yuva420p')
SIZES={'portrait':'960x1192','lesson':'1920x1080','alpha':'1200x1490'}
_available={}
_failed=set()

class DeviceError(RuntimeError):
    """A hardware encode or its output verification failed."""

def preference():
    try:
        path=rt.DATA/'rendering.json'
        if path.stat().st_size<=512:
            value=json.loads(path.read_text('utf8'))
            if value in MODES:return value
    except (ValueError,OSError):pass
    return MODES[0]

def save(mode):
    if mode not in MODES:raise ValueError('Choose a rendering mode.')
    rt.DATA.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=rt.DATA) as tmp:
        path=Path(tmp)/'rendering.json'
        path.write_text(json.dumps(mode),encoding='utf8')
        os.replace(path,rt.DATA/path.name)
    reset()

def reset():
    _available.clear()
    _failed.clear()

def h264(backend,threads):
    if backend=='cpu':
        if os.name=='nt':
            return ['-c:v','h264_mf','-hw_encoding','0','-rate_control','quality','-quality','86','-pix_fmt','yuv420p']
        return ['-c:v','libx264','-threads',str(threads),'-preset','veryfast','-crf','16']
    return [*H264[backend],'-pix_fmt','yuv420p']

def check(cancel):
    if cancel is not None and cancel.is_set():
        from runner12 import Cancelled
        raise Cancelled()

def probe(kind,backend,cancel):
    """Encode synthetic frames. A compiled-in encoder name alone proves nothing."""
    check(cancel)
    exe=rt.media('ffmpeg')
    args=[exe,'-nostdin','-hide_banner','-v','error','-xerror']
    if kind=='alpha':
        # Confirm intermediate opacity survives the whole GPU filter chain.
        args+=[*VULKAN,'-f','lavfi','-i','color=red@0.5:s=1200x1490:r=30,format=rgba',
               '-vf',SCALE+',alphaextract,scale=4:4:flags=neighbor,format=gray',
               '-frames:v','2','-f','rawvideo','-']
    else:
        args+=['-f','lavfi','-i',f'color=blue:s={SIZES[kind]}:r=30','-frames:v','3',
               *h264(backend,5),'-f','h264','-']
    try:
        with sp.Popen(args,stdout=sp.PIPE,stderr=sp.DEVNULL,
                      creationflags=getattr(sp,'CREATE_NO_WINDOW',0)) as proc:
            deadline=time.monotonic()+8
            try:
                while True:
                    check(cancel)
                    if time.monotonic()>=deadline:return False
                    try:
                        data,_=proc.communicate(timeout=.15)
                        break
                    except sp.TimeoutExpired:pass
                if proc.returncode:return False
                if kind=='alpha':return len(data)==32 and all(124<=x<=131 for x in data)
                return len(data)>100
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate()
    except OSError:return False

def choose(kind,cancel=None,*,mode=None):
    check(cancel)
    mode=preference() if mode is None else mode
    if mode=='CPU only' or (kind=='alpha' and mode!='GPU preferred'):return 'cpu'
    for backend in (('vulkan',) if kind=='alpha' else H264):
        key=(kind,backend)
        if key in _failed:continue
        if key not in _available:_available[key]=probe(kind,backend,cancel)
        if _available[key]:return backend
    return 'cpu'

def render(kind,cancel,notify,attempt):
    mode=preference()
    backend=choose(kind,cancel,mode=mode)
    check(cancel)
    label=LABELS[backend]
    if backend=='cpu' and mode!='CPU only' and (kind!='alpha' or mode=='GPU preferred'):
        label='CPU (GPU unavailable)'
    notify(label)
    check(cancel)
    try:return attempt(backend)
    except DeviceError:
        check(cancel)
        if backend=='cpu':raise
        _failed.add((kind,backend))
        notify(f'{label} failed. Retrying on CPU')
        check(cancel)
        return attempt('cpu')
