# SPDX-License-Identifier: Apache-2.0
"""Run the packaged Windows preview with a new scratch directory and an editable clip."""
from pathlib import Path
import sys,os,threading,json,time,subprocess as sp
from unittest.mock import patch

def run(root,project):
    root.mkdir(parents=True)
    os.environ['OPENSTAGE_AVATAR_DATA']=str(root)
    import runtime34 as rt,studio20 as studio,transparent43,runner12,gpu54,projects27,lessons26
    assert rt.PACKAGED
    os.chdir(rt.ROOT)
    job=projects27.open_project(project).job
    assert job.recording and job.recording.matches(job)
    cancel=threading.Event()
    messages=[]
    def notify(msg,n):
        print(round(n),msg,flush=True)
        messages.append(msg)
    def render(tag,alpha=False,deck=None):
        dest=root/(tag+('.webm' if alpha else '.mp4'))
        t=time.monotonic()
        if alpha:take=transparent43.create(job,dest,notify,cancel)
        else:take=studio.create(job,dest,notify,cancel,deck)
        info=json.loads((take/'manifest.json').read_bytes())
        backend=info['spec'].get('backend','cpu')
        assert runner12.verified(take,info['key'],alpha=alpha)
        assert not info['leaks'] and dest.stat().st_size>10000
        print('PASS',tag,backend,info['frames'],'frames',info['render_seconds'],'encode',round(time.monotonic()-t,2),'total',flush=True)
        return take,backend
    auto,device=render('automatic')
    render('lesson',deck=lessons26.initial(lessons26.lines(job.text)))
    autoalpha,kind=render('automatic-alpha',True)
    assert kind=='cpu'
    gpu54.save('GPU preferred')
    alternate,kind=render('preferred-alpha',True)
    assert (autoalpha/'poses.txt').read_bytes()==(alternate/'poses.txt').read_bytes()
    assert (autoalpha/'timing.json').read_bytes()==(alternate/'timing.json').read_bytes()
    gpu54.save('CPU only')
    with patch('gpu54.probe',side_effect=AssertionError('Unexpected device probe')):
        cpu,backend=render('processor')
        assert backend=='cpu'
        assert (auto/'poses.txt').read_bytes()==(cpu/'poses.txt').read_bytes()
        assert (auto/'timing.json').read_bytes()==(cpu/'timing.json').read_bytes()
        assert render('processor-alpha',True)[0]==autoalpha
    if device!='cpu':assert auto!=cpu
    gpu54.save('Automatic')
    # Simulate a passed preflight for an unavailable encoder. The child tries it for real.
    unavailable=next((b for b in gpu54.H264 if b!=device and not gpu54.probe('portrait',b,cancel)),None)
    if unavailable:
        gpu54._available.update({('portrait',b):b==unavailable for b in gpu54.H264})
        assert render('recovered')[0]==cpu
        assert ('portrait',unavailable) in gpu54._failed
        assert any('Retrying on CPU' in msg for msg in messages)
        assert (root/'processor.mp4').read_bytes()==(root/'recovered.mp4').read_bytes()
        print('PASS failed hardware fallback',unavailable,flush=True)

if __name__=='__main__':run(*(Path(a).resolve() for a in sys.argv[1:]))
