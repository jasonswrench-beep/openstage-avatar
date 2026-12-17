# SPDX-License-Identifier: Apache-2.0
"""Verify both native renders and the five local learner outputs."""
import hashlib,json,os,re,subprocess,sys,zipfile
from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parent
work=Path(sys.argv[1]).resolve()
assert work.parent==root/'build/v61'
project=work/'Lesson.osproj'
bundle=Path(sys.executable).resolve().parents[2]
assert (bundle/'OpenStage_Avatar.pyw').is_file() and (bundle/'Runtime/manifest.json').is_file()
os.environ['OPENSTAGE_AVATAR_DATA']=str(work/'Profile')
sys.path.insert(0,str(bundle))
os.chdir(bundle)
import projects27,runtime34
assert runtime34.PACKAGED
first,last=json.loads((work/'Lesson.json').read_bytes())
ff=runtime34.media('ffmpeg')
def timecode(value):
    h,m,s=map(float,value.split(':'))
    return h*3600+m*60+s
def inspect(clip,script):
    movie=project/clip['src']
    assert movie.suffix=='.webm'
    job=projects27.open_project(project/'avatar-sources'/(movie.stem+'.osavatar')).job
    assert job.presenter=='Aisyah' and job.voice=='Bella' and job.recording
    assert job.script()==clip['transcript']==script
    tracks=json.loads(subprocess.check_output([ff.with_name('ffprobe.exe'),'-v','error','-show_streams','-of','json',movie]))['streams']
    assert {s['codec_name'] for s in tracks}=={'vp9','opus','webvtt'}
    vid,sound=[next(s for s in tracks if s['codec_name']==n) for n in ['vp9','opus']]
    w,h=vid['width'],vid['height']
    assert (w,h)==(960,1192)
    duration=timecode(vid['tags']['DURATION'])
    fps=30
    assert vid['r_frame_rate']=='30/1'
    assert abs(duration-timecode(sound['tags']['DURATION']))<1/fps
    args=[ff,'-nostdin','-v','error','-xerror','-c:v','libvpx-vp9','-i',movie]
    audio=subprocess.check_output(args+['-map','0:a','-ac','1','-ar','16000','-f','s16le','-'])
    assert abs(len(audio)/32000-duration)<1/fps and max(memoryview(audio).cast('h'))>800
    external=(project/clip['captions']).read_text(encoding='utf8')
    embedded=subprocess.check_output(args+['-map','0:s','-f','webvtt','-']).decode()
    def cue(s):
        match=re.search(r'([0-9:.]+) --> ([0-9:.]+)\s+([^\r\n]+)',s)
        assert match and match[3].strip()==script
        start,end=[timecode(v if v.count(':')==2 else '00:'+v) for v in match.groups()[:2]]
        assert 0<=start<end<=duration
        return start,end
    ext=cue(external)
    sub=cue(embedded)
    assert max(abs(a-b) for a,b in zip(ext,sub))<1/fps,(ext,sub)
    frames=0
    margin=w
    with subprocess.Popen(args+['-map','0:v','-vf','alphaextract','-pix_fmt','gray','-fps_mode','passthrough','-f','rawvideo','-'],stdout=subprocess.PIPE) as p:
        while data:=p.stdout.read(w*h):
            alpha=Image.frombytes('L',(w,h),data)
            box=alpha.point([0]*32+[255]*224).getbbox()
            assert box and box[1]>0 and box[3]==h,(frames,box)
            margin=min(margin,box[0],w-box[2])
            frames+=1
        assert p.wait()==0
    assert abs(frames-duration*fps)<1 and margin>0,(frames,margin)
    print('PASS',script,frames,'frames, side clearance',margin,'pixels, caption',ext,'embedded',sub,flush=True)
    return hashlib.sha256(audio).digest()
a=inspect(first,'Our workshop starts on Monday.')
b=inspect(last,'Our workshop starts on Friday at noon.')
assert a!=b
def check(label,names,read):
    assert not any('avatar-sources' in n or n.endswith(('.osavatar','.wav')) for n in names)
    for k in ('src','captions'):
        matches=[n for n in names if n.endswith(Path(last[k]).suffix)]
        assert len(matches)==1 and matches[0].endswith(last[k]),(label,matches)
        assert read(matches[0])==(project/last[k]).read_bytes()
    html=read(next(n for n in names if n.endswith('index.html')))
    assert last['transcript'].encode() in html and last['description'].encode() in html
    assert first['transcript'].encode() not in html and first['src'].encode() not in html
    print('PASS',label,'only revised video, matching captions, description and transcript. No editable source.')
web=work/'LocalCourse'
check('web',[p.relative_to(web).as_posix() for p in web.rglob('*') if p.is_file()],lambda n:(web/n).read_bytes())
for kind in ['scorm12','scorm2004','xapi','cmi5']:
    with zipfile.ZipFile(work/('LocalCourse-'+kind+'.zip')) as z:
        assert z.testzip() is None
        check(kind,z.namelist(),z.read)
