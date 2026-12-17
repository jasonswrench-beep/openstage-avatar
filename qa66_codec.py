# SPDX-License-Identifier: Apache-2.0
"""Disposable CPU encoder experiment. Never alter the build under review or its caches."""
from pathlib import Path
import os,sys,tempfile,threading,time,subprocess,json
from unittest.mock import patch
base=Path(__file__).resolve().parent/'build/v66'
app=base/'OpenStage Author/Avatar'
assert Path(sys.executable).resolve().is_relative_to(app)
os.chdir(app)
with tempfile.TemporaryDirectory(dir=base) as tmp:
    work=Path(tmp)
    os.environ['OPENSTAGE_AVATAR_DATA']=str(work/'profile')
    import studio20 as studio,runner12,gpu54,runtime34,lessons26
    from compare_v8 import audio_hash
    gpu54.save('CPU only')
    def encode(backend,threads):
        assert backend=='cpu'
        return ['-c:v','h264_mf','-hw_encoding','0','-rate_control','quality','-quality','86','-pix_fmt','yuv420p']
    def isolated(d,actor,src,profile,style,alpha,update,cancel,backend):
        assert not alpha and backend=='cpu'
        runner12.run(actor,src,d/'take',profile,projection=studio.MODES[style],on_event=update,backend=backend)
    def notify(message,value):
        if 'Frame ' not in message:print(message,flush=True)
    job=studio.Job(studio.SAMPLE,studio.FIRST_HEAD)
    assert studio.available_audio(job)
    deck=lessons26.initial(lessons26.lines(job.text))
    with patch.object(gpu54,'h264',encode),patch.object(studio,'_isolated',isolated):
        for name,size,lesson in [('portrait',(960,1192),None),('lesson',(1920,1080),deck)]:
            movie=work/(name+'.mp4')
            start=time.monotonic()
            take=studio.create(job,movie,notify,threading.Event(),lesson=lesson)
            info=json.loads(subprocess.check_output([runtime34.media('ffprobe'),'-v','error','-show_streams','-of','json',movie]))
            streams={s['codec_type']:s for s in info['streams']}
            video=streams['video']
            assert video['codec_name']=='h264' and (video['width'],video['height'])==size
            assert streams['audio']['codec_name']=='aac' and 'subtitle' in streams
            assert audio_hash(movie)==audio_hash(take/'speaker.mp4')
            print('PASS h264_mf software',name,size,video['nb_frames'],'frames, captions, audio hash,',movie.stat().st_size,'bytes,',round(time.monotonic()-start,1),'s',flush=True)
