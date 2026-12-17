# SPDX-License-Identifier: Apache-2.0
"""Resolve components relative to the application. A packaged app never invokes a compiler."""
from pathlib import Path
import hashlib,json,os,sys,subprocess,re
from functools import lru_cache

ROOT=Path(__file__).resolve().parent
RUNTIME=ROOT/'Runtime'
PACKAGED=RUNTIME.is_dir()
DATA=Path(os.environ.get('OPENSTAGE_AVATAR_DATA') or
          (Path(os.environ.get('LOCALAPPDATA') or Path.home()/'AppData/Local')/'OpenStage/Avatar' if PACKAGED else ROOT)).resolve()
CACHE=DATA/'Cache' if PACKAGED else DATA/'build/studio20'

if PACKAGED:
    for env in ('TCL_LIBRARY','TK_LIBRARY','PYTHONHOME','PYTHONPATH'):os.environ.pop(env,None)
    sys.dont_write_bytecode=True

def speech_python():
    if PACKAGED:return RUNTIME/'Speech/python.exe'
    if os.environ.get('OPENSTAGE_NARRATION_PYTHON'):return Path(os.environ['OPENSTAGE_NARRATION_PYTHON'])
    local=Path(os.environ.get('LOCALAPPDATA') or Path.home()/'AppData/Local')
    options=[Path(sys.executable).parent/'python-narration/python.exe',
             local/'Programs/OpenStage Author/python-narration/python.exe',
             Path(os.environ.get('ProgramFiles','C:/Program Files'))/'OpenStage Author/python-narration/python.exe',
             ROOT.parent/'openstage-author/dist/installer-staging/payload/python-narration/python.exe']
    return next((p for p in options if p.is_file()),options[-1])

def manifest():
    try:
        data=json.loads((RUNTIME/'manifest.json').read_text('utf8'))
        if data['schema']!=2:raise ValueError()
        for group,names in [('workers',('standard','soft-neutral')),('tools',('ffmpeg','ffprobe'))]:
            for name in names:
                if not re.fullmatch('[a-f0-9]{64}',data[group][name]):raise ValueError()
        if not re.fullmatch('[a-f0-9]{64}',data['source']):raise ValueError()
        return data
    except (ValueError,OSError,KeyError,TypeError) as exc:
        raise RuntimeError('Avatar runtime is incomplete. Restore the application files.') from exc

@lru_cache(maxsize=96)
def _hash(path,size,mtime,ctime,identity):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def verified(path,expected):
    try:
        info=path.stat()
        if _hash(path,info.st_size,info.st_mtime_ns,info.st_ctime_ns,info.st_ino)==expected:return path
    except OSError:pass
    raise RuntimeError(f'Avatar component {path.name} is missing or changed. Restore the application files.')

def external_media(config):
    """Use one matched, pre-approved pair. Never search PATH or a project folder."""
    home=Path.home()/'AppData/Local/Microsoft/WinGet/Packages'
    folder=home/'Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-8.1.1-full_build/bin'
    if not folder.is_dir():
        raise RuntimeError('This private preview needs the separately installed WinGet FFmpeg 8.1.1 full build. No media tools were downloaded.')
    return {n:verified(folder/(n+'.exe'),config['tools'][n]) for n in ('ffmpeg','ffprobe')}

def media(name):
    """Only use media binaries that match this build's catalog."""
    if name not in ('ffmpeg','ffprobe'):raise ValueError('Unknown media tool.')
    if not PACKAGED:return name
    data=manifest()
    provider=data.get('media_provider','bundled')
    if provider=='external-winget-8.1.1':return external_media(data)[name]
    if provider=='external-verified-8.1.1':
        import media68
        return media68.find(data)[name]
    if provider!='bundled':raise RuntimeError('Unrecognized media configuration. Restore the application files.')
    return verified(RUNTIME/'Media'/(name+'.exe'),data['tools'][name])

def verify_speech(voices):
    """Check the selected weights before launching either narration worker."""
    if not PACKAGED:return
    import voices34
    try:
        data=manifest()['speech']
        folder=voices34.snapshot(RUNTIME/'Voice')
        if folder.name!=data['revision']:
            raise RuntimeError('The speech model version has changed. Restore the offline voice pack.')
        files=data['files']
        verified(RUNTIME/'Speech/python.exe',files['python.exe'])
        for part in ('config.json','kokoro-v1_0.pth'):
            verified(folder/part,files[part])
        for voice in voices:
            path=voices34.voice_file(folder,voice)
            verified(path,files[path.name])
    except (KeyError,TypeError) as exc:
        raise RuntimeError('Incomplete narration checks. Restore the application files.') from exc

def worker(actor,motion,source):
    data=manifest()
    if actor!='man' or motion not in ('standard','soft-neutral') or data['source']!=source:
        raise RuntimeError('The installed renderer does not match this portrait or application version.')
    return verified(RUNTIME/'Engines'/(motion+'.exe'),data['workers'][motion])

def tools(actor,motion,source):
    if PACKAGED:
        data=manifest()
        worker(actor,motion,source)
        for tool in ('ffmpeg','ffprobe'):media(tool)
        return dict(renderer=data['workers'][motion],**data['tools'])
    return {t:subprocess.check_output([t,opt],text=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).splitlines()[0]
            for t,opt in [('rustc','--version'),('ffmpeg','-version')]}
