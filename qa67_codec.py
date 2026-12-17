# SPDX-License-Identifier: Apache-2.0
"""Run the actual installed CPU path with a blank profile, without test substitutions."""
from pathlib import Path
import os,sys,tempfile,threading,time,subprocess,json
base=Path(__file__).resolve().parent/'build/v67'
app=base/'Review67/Avatar'
if '--msi68' in sys.argv:
    base=base.with_name('v68')
    app=base/'Inspected/Avatar'
if '--installed71' in sys.argv:
    base=base.with_name('v74')
    app=Path(os.environ['ProgramFiles'])/'OpenStage Avatar Review 71/Avatar'
    base.mkdir(exist_ok=True)
assert Path(sys.executable).resolve().is_relative_to(app)
os.chdir(app)
with tempfile.TemporaryDirectory(dir=base) as tmp:
    work=Path(tmp)
    os.environ['OPENSTAGE_AVATAR_DATA']=str(work/'profile')
    import studio20 as studio,runner12,gpu54,runtime34,lessons26
    assert runtime34.ROOT==app.resolve() and runtime34.DATA==work/'profile'
    from compare_v8 import audio_hash
    gpu54.save('CPU only')
    assert gpu54.h264('cpu',5)[1]=='h264_mf'
    assert not (app/'Runtime/Media').exists()
    os.environ['PATH']=str(Path(os.environ['WINDIR'])/'System32')
    def notify(message,value):
        if 'Frame ' not in message:print(message,flush=True)
    job=studio.Job(studio.SAMPLE,studio.FIRST_HEAD)
    assert studio.available_audio(job)
    deck=lessons26.initial(lessons26.lines(job.text))
    for name,size,lesson in [('portrait',(960,1192),None),('lesson',(1920,1080),deck)]:
        movie=work/(name+'.mp4')
        start=time.monotonic()
        take=studio.create(job,movie,notify,threading.Event(),lesson=lesson)
        info=json.loads(subprocess.check_output([runtime34.media('ffprobe'),'-v','error','-show_streams','-of','json',movie]))
        streams={s['codec_type']:s for s in info['streams']}
        video=streams['video']
        assert int(video['nb_frames'])==563
        assert video['codec_name']=='h264' and (video['width'],video['height'])==size
        assert streams['audio']['codec_name']=='aac' and 'subtitle' in streams
        assert audio_hash(movie)==audio_hash(take/'speaker.mp4')
        print('PASS h264_mf software',name,size,video['nb_frames'],'frames, captions, audio hash,',movie.stat().st_size,'bytes,',round(time.monotonic()-start,1),'s',flush=True)
