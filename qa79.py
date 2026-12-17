# SPDX-License-Identifier: Apache-2.0
"""Acceptance checks on the finished companion, run with its own Python and a disposable profile.

  Runtime/Speech/python.exe -I -B qa79.py voices
  Runtime/Python/python.exe -I -B qa79.py media FFMPEG_BIN_FOLDER"""
from pathlib import Path
import hashlib,importlib.util,json,os,subprocess,sys,tempfile,threading

APP=Path(sys.executable).resolve().parents[2]
WORK=APP.parent
assert APP.name=='Avatar' and sys.flags.isolated and sys.flags.dont_write_bytecode
os.chdir(APP)
sys.path.insert(0,str(APP))

def voices(tmp):
    os.environ.update(OPENSTAGE_AVATAR_DATA=str(tmp),MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',HF_HUB_OFFLINE='1')
    for name in ('soundfile','_soundfile','autocommand','espeakng_loader','phonemizer'):
        assert importlib.util.find_spec(name) is None,name
    import samples35,make_reading
    make_reading.torch.set_num_threads(2)
    for lang in 'ab':
        p=make_reading.KPipeline(lang_code=lang,repo_id='hexgrad/Kokoro-82M',model=False)
        for line in ('Show me 12 slides in 2026.','The 3rd visit cost $12.50.','Qzivvarko'):assert p.g2p(line)[0]
        assert p.g2p('12')[0]==p.g2p('twelve')[0] and p.g2p('3rd')[0]==p.g2p('third')[0]
    print('PASS numbers, ordinals and unknown names, US and UK',flush=True)
    saved=json.loads((APP/'Runtime/Samples/index.json').read_bytes())
    assert saved['text']==samples35.LINE and len(saved['samples'])==28
    for voice,h in saved['samples'].items():
        assert hashlib.sha256((APP/'Runtime/Samples'/(voice+'.wav')).read_bytes()).hexdigest()==h,voice
    samples35.build(sorted(saved['samples']),tmp/'samples')
    fresh=json.loads((tmp/'samples/index.json').read_bytes())['samples']
    reference=json.loads((WORK.parents[1]/'redistribution76/reference-voice-hashes.json').read_bytes())
    assert fresh==reference,[k for k in reference if fresh.get(k)!=reference[k]]
    print('PASS 28 voices, identical to the Phase 76 reference run. Shipped previews unchanged',flush=True)

def media(tmp,folder):
    os.environ.update(OPENSTAGE_AVATAR_DATA=str(tmp/'data'),MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='2')
    import gpu54,media68,runtime34 as rt,studio20 as s,transparent43
    from unittest.mock import patch
    assert rt.PACKAGED and rt.ROOT==APP and rt.DATA==tmp/'data'
    none=patch.object(media68,'automatic',return_value=())
    with none:
        try:rt.media('ffmpeg')
        except media68.MediaError as e:print('PASS no media tools is refused:',e,flush=True)
        else:raise AssertionError('Expected a refusal')
    try:media68.choose(Path(os.environ['LOCALAPPDATA'])/'Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-8.1.1-full_build')
    except media68.MediaError:print('PASS the older 8.1.1 pair is refused',flush=True)
    else:raise AssertionError('Expected a refusal')
    assert media68.selected() is None
    media68.choose(folder.parent)
    assert media68.selected()==folder and rt.media('ffprobe')==folder/'ffprobe.exe'
    print('PASS chosen FFmpeg',subprocess.check_output([rt.media('ffmpeg'),'-version'],text=True).splitlines()[0],flush=True)
    cancel=threading.Event()
    log=[]
    def notify(message,n):
        if 'Frame ' not in message:log.append(message)
    def streams(path):
        data=json.loads(subprocess.check_output([rt.media('ffprobe'),'-v','error','-show_streams','-of','json',path]))['streams']
        return {x['codec_type']:x for x in data}
    gpu54.save('CPU only')
    job=s.Job('Review the 12 slides. The 3rd one needs a title.',presenter=s.FIRST_HEAD)
    movie=tmp/'Review.mp4'
    s.create(job,movie,notify,cancel)
    found=streams(movie)
    assert (found['video']['codec_name'],found['audio']['codec_name'],found['subtitle']['codec_name'])==('h264','aac','mov_text')
    print('PASS CPU MP4 with sound and selectable captions',movie.stat().st_size,flush=True)
    clear=tmp/'Review.webm'
    transparent43.create(job,clear,notify,cancel)
    found=streams(clear)
    assert (found['video']['codec_name'],found['audio']['codec_name'],found['subtitle']['codec_name'])==('vp9','opus','webvtt')
    alpha=subprocess.check_output([rt.media('ffmpeg'),'-v','error','-c:v','libvpx-vp9','-i',clear,'-frames:v','1',
                                   '-vf','alphaextract','-pix_fmt','gray','-f','rawvideo','-'])
    share=sum(a<10 for a in alpha)/len(alpha)
    assert alpha[0]<10 and .1<share<.9 and max(alpha)>245
    print('PASS transparent WebM with captions. Clear background',round(share*100),'percent',flush=True)
    # A real hardware encoder that this computer does not have must fail, then finish on the CPU.
    gpu54.save('GPU preferred')
    real={b:gpu54.probe('portrait',b,cancel) for b in gpu54.H264}
    print('Encoders that work here',real,flush=True)
    missing=next((b for b,works in real.items() if not works),None)
    if missing:
        gpu54.reset()
        gpu54._available.update({('portrait',b):b==missing for b in gpu54.H264})
        log.clear()
        other=s.Job('The blue paper waits here.',presenter=s.FIRST_HEAD)
        s.create(other,tmp/'Fallback.mp4',notify,cancel)
        assert any('Retrying on CPU' in m for m in log),log
        assert streams(tmp/'Fallback.mp4')['video']['codec_name']=='h264'
        print('PASS failed',missing,'encode retried on the CPU',flush=True)
    working=next((b for b,works in real.items() if works),None)
    if working:
        gpu54.reset()
        log.clear()
        s.create(s.Job('The green paper is ready.',presenter=s.FIRST_HEAD),tmp/'Gpu.mp4',notify,cancel)
        assert not any('Retrying' in m for m in log) and any(gpu54.LABELS[working] in m for m in log),log
        print('PASS GPU MP4 with',working,flush=True)

with tempfile.TemporaryDirectory(dir=WORK,ignore_cleanup_errors=True) as tmp:
    if sys.argv[1]=='voices':voices(Path(tmp))
    else:media(Path(tmp),Path(sys.argv[2]).resolve())
assert not list(APP.rglob('*.pyc'))
