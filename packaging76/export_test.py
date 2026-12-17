# SPDX-License-Identifier: Apache-2.0
"""Disposable standalone checks. Only use the new distribution tree."""
from pathlib import Path
import sys,os,tempfile,threading,subprocess,json
base=Path(__file__).resolve().parent
app=base/'Trial/Avatar'
assert Path(sys.executable).resolve()==app/'Runtime/Python/python.exe'
assert sys.flags.isolated and sys.flags.dont_write_bytecode
os.chdir(app)
with tempfile.TemporaryDirectory(dir=base) as folder:
    root=Path(folder)
    os.environ.update(OPENSTAGE_AVATAR_DATA=str(root/'data'),MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='2')
    import studio20 as studio,gpu54,runtime34 as rt
    assert rt.DATA==root/'data' and rt.ROOT==app
    gpu54.save('CPU only')
    job=studio.Job('Review the 12 slides.',presenter=studio.FIRST_HEAD)
    assert not studio.available_audio(job)
    notify=lambda message,n:None
    cancel=threading.Event()
    video=root/'Review.mp4'
    studio.create(job,video,notify,cancel)
    def verify(file,v,a):
        info=json.loads(subprocess.check_output([rt.media('ffprobe'),'-v','error','-show_streams','-of','json',file]))
        streams={s['codec_type']:s for s in info['streams']}
        assert streams['video']['codec_name']==v and streams['audio']['codec_name']==a and 'subtitle' in streams
        print('PASS',v,a,streams['subtitle']['codec_name'],file.stat().st_size,flush=True)
    verify(video,'h264','aac')
    src=studio.narration(job,notify,cancel)
    studio.speaker(job,src,notify,cancel,alpha=True)
    webm,=list(root.rglob('*.webm'))
    verify(webm,'vp9','opus')
