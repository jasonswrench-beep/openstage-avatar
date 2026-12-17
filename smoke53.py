# SPDX-License-Identifier: Apache-2.0
"""Exercise a fresh packaged batch and its repeat. Supply a new scratch folder."""
import os,sys,json,threading,time
from pathlib import Path

def run(root):
    root.mkdir()
    os.environ['OPENSTAGE_AVATAR_DATA']=str(root)
    import studio20 as studio,clips46,projects27,runtime34
    assert runtime34.PACKAGED
    os.chdir(runtime34.ROOT)
    lines=["Welcome to today's course.","Let's review the lesson together.","This is the final slide."]
    job=studio.Job('\n\n'.join(lines),presenter='Aisyah',voice='Bella')
    for label in ('first','repeat'):
        start=time.monotonic()
        def report(message,n):
            print(round(time.monotonic()-start,2),round(n),message,flush=True)
        dest=root/label
        clips46.export(job,'At blank lines','webm',dest,report,threading.Event())
        elapsed=time.monotonic()-start
        entries=json.loads((dest/'Keep private/Clips.json').read_text())
        assert len(entries)==len(lines)
        for line,entry in zip(lines,entries):
            doc=projects27.open_project(dest/entry['project'])
            assert doc.presenter_ok and doc.job.recording.matches(doc.job) and doc.job.script()==line
            movie=dest/entry['video']
            assert movie.stat().st_size>10000 and line in (dest/'Share with learners/Captions'/(movie.stem+'.vtt')).read_text()
            if label=='repeat':assert movie.read_bytes()==(root/'first'/'Share with learners'/movie.name).read_bytes()
        print('PASS', label,round(elapsed,2),'seconds',flush=True)

if __name__=='__main__':run(Path(sys.argv[1]).resolve())
