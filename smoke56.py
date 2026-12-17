from pathlib import Path
import os,sys,threading,zipfile,json
dest=Path(sys.argv[1]).resolve()
os.environ['OPENSTAGE_AVATAR_DATA']=str(dest.parent/'SmokeData')
import runtime34 as rt, studio20 as s, scroll56, projects27
os.chdir(rt.ROOT)
assert rt.PACKAGED and Path(scroll56.__file__).is_relative_to(rt.ROOT)
job=s.Job(s.SAMPLE.replace('\nBefore','\n\nBefore'),'Aisyah')
def notify(msg,n):print(round(n,1),msg,flush=True)
scroll56.export(job,'At blank lines','Listening with care',dest,notify,threading.Event())
assert projects27.open_project(dest/'Editable/Full script.osavatar').job.text==job.text
with zipfile.ZipFile(dest/'Course.openscroll') as z:
    assert sorted(z.namelist())==['assets/video-1.mp4','assets/video-2.mp4','course.json']
    doc=json.loads(z.read('course.json'))
    for i,lesson in enumerate(doc['course']['sections'][0]['lessons'],1):
        source=projects27.open_project(dest/f'Editable/Clip {i:02}.osavatar').job
        block=lesson['blocks'][0]['content']
        assert source.script()==block['transcript']
        assert len(block['captions'])==i+1
        assert abs(block['captions'][0]['start']-.3)<.001
print('Packaged Avatar course and editables passed.')
