# SPDX-License-Identifier: Apache-2.0
"""Exercise an actual long reading with the prepared Windows runtime."""
import json,os,threading,sys,tempfile
from pathlib import Path

def run(folder):
    os.environ['OPENSTAGE_AVATAR_DATA']=str(folder)
    import runtime34,studio20 as studio,projects27,runner12
    os.chdir(runtime34.ROOT)
    assert runtime34.PACKAGED
    script='\n'.join([studio.SAMPLE]*9)
    job=studio.Job(script,presenter='Aisyah',cues=((41,'A teammate says, fine. I will do it myself.',1500,'Emphasized'),))
    def progress(msg,n):print(round(n),msg,flush=True)
    cancel=threading.Event()
    sound=studio.narration(job,progress,cancel)
    meta,_=runner12.validate(sound)
    print('Reading',meta['duration'],(sound/'voice.wav').stat().st_size,flush=True)
    assert 130<meta['duration']<=300 and len(meta['captions'])==45
    p=folder/'Long.osavatar'
    projects27.save(p,job)
    doc=projects27.open_project(p)
    assert doc.job.cues==job.cues and doc.job.recording.matches(job)
    take=studio.create(doc.job,folder/'Long.mp4',progress,cancel)
    manifest=json.loads((take/'manifest.json').read_text('utf8'))
    assert manifest['frames']>3900 and manifest['leaks']==[]
    print('PASS',manifest['frames'],'frames, 45 caption lines and editable recording',flush=True)

if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=Path(sys.argv[1]).resolve()) as folder:
        run(Path(folder))

