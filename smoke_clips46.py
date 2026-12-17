# SPDX-License-Identifier: Apache-2.0
"""Check a packaged export in both formats without relying on speech synthesis."""
from pathlib import Path
import json,os,sys,tempfile,threading
from unittest.mock import patch

def run(directory):
    os.environ['OPENSTAGE_AVATAR_DATA']=str(directory)
    import runtime34,clips46,studio20 as studio,projects27
    assert runtime34.PACKAGED
    os.chdir(runtime34.ROOT)
    lines=studio.SAMPLE.splitlines()
    lines.insert(2,'')
    job=studio.Job('\n'.join(lines),presenter='Aisyah')
    cancel=threading.Event()
    def progress(msg,n):print(round(n),msg,flush=True)
    with patch.object(studio,'LAUNCH',directory/'unavailable.exe'):
        for kind in ('mp4','webm'):
            dest=directory/kind
            clips46.export(job,'At blank lines',kind,dest,progress,cancel)
            entries=json.loads((dest/'Keep private/Clips.json').read_text('utf8'))
            assert len(entries)==2
            read=[]
            for entry in entries:
                movie=dest/entry['video']
                project=projects27.open_project(dest/entry['project'])
                assert movie.suffix=='.'+kind and movie.stat().st_size>10000
                assert project.presenter_ok and project.job.recording.matches(project.job)
                track=(dest/'Share with learners/Captions'/(movie.stem+'.vtt')).read_text('utf8')
                assert track.startswith('WEBVTT') and '00:00:00.300' in track
                read.append(project.job.script())
            assert '\n'.join(read)==job.script()
            print('PASS',kind,'two movies and editable projects, preserved narration, caption times and transcript',flush=True)

if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=Path(sys.argv[1]).resolve()) as d:run(Path(d))

