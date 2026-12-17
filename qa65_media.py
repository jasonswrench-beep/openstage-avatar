# SPDX-License-Identifier: Apache-2.0
"""Run with the private packaged desktop Python and a disposable profile."""
from pathlib import Path
import os,sys,tempfile,threading,shutil,subprocess,json,hashlib
from contextlib import ExitStack
bundle=Path(sys.executable).resolve().parents[2]
phase='v66' if '--candidate66' in sys.argv else 'v65'
if '--candidate67' in sys.argv:phase='v67'
if '--msi68' in sys.argv:phase='v68'
if '--trial77' in sys.argv:phase='v77'
if '--installed71' in sys.argv:
    phase='v74'
    assert bundle==(Path(os.environ['ProgramFiles'])/'OpenStage Avatar Review 71/Avatar').resolve()
    (Path(__file__).resolve().parent/'build'/phase).mkdir(exist_ok=True)
else:
    assert bundle.name in ('WindowsPreview','Avatar') and phase in bundle.parts
os.chdir(bundle)
with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent/'build'/phase) as tmp, ExitStack() as resources:
    work=Path(tmp)
    data=work/'Profile'
    os.environ.update(OPENSTAGE_AVATAR_DATA=str(data),PYTHONUSERBASE=str(work/'site'),
                      APPDATA=str(work/'appdata'),PYTHONPATH=str(work/'extra'))
    marker=work/'user-site-loaded'
    for folder in [work/'site'/v/'site-packages' for v in ('Python312','Python315')]+[work/'extra',work/'appdata/Python/Python312/site-packages']:
        folder.mkdir(parents=True)
        (folder/'usercustomize.py').write_text(f'open({str(marker)!r},"w").close()\n')
        (folder/'probe.pth').write_text(f'import pathlib; pathlib.Path({str(marker)!r}).touch()\n')
    import studio20 as s,batch53,media65,gpu54,projects27,lessons26
    assert s.CACHE==data/'Cache'
    for name in ('Speech','Python'):
        exe=bundle/'Runtime'/name/'python.exe'
        subprocess.run([exe,'-I','-B','-c','import sys; assert sys.flags.isolated and sys.flags.no_user_site; print(sys.flags)'],check=True)
    assert not marker.exists()
    media65.startup(s.CACHE)
    resources.callback(media65._LEASE[1].close)
    gpu54.save('CPU only')
    cancel=threading.Event()
    def notify(msg,n):
        if not msg.startswith('CPU'):print(msg,flush=True)
    synthetic=data/'Presenters'/('portrait-'+'a'*32)
    synthetic.mkdir(parents=True)
    stock=s.PRESENTERS[s.FIRST_HEAD][1]
    for name in ('profile.txt','fit.json'):shutil.copyfile(stock/name,synthetic/name)
    (synthetic/'skin.rgb').write_bytes(bytes([126,158,202])*((stock/'skin.rgb').stat().st_size//3))
    s.PRESENTERS['Fixture']=('man',synthetic)
    before={p:hashlib.sha256(p.read_bytes()).digest() for p in synthetic.iterdir()}
    flag=s.CACHE/'recovery/author-recovery-off'
    flag.parent.mkdir()
    for off in (True,False):
        if off:flag.write_bytes(b'off\n')
        else:flag.unlink()
        saved=work/f'Project-{off}.osavatar'
        first=s.Job('Blue paper waits here.',presenter=s.FIRST_HEAD)
        other=s.Job('The green paper is ready.',presenter='Fixture')
        sample=s.narration(first,notify,cancel)
        projects27.save(saved,first,lessons26.initial(lessons26.lines(first.text)))
        projects27.open_project(saved)
        export=work/f'Saved-{off}.mp4'
        s.create(first,export,notify,cancel)
        with batch53.Batch([1,1],notify):audio=s.narration(other,notify,cancel)
        s.speaker(other,audio,notify,cancel)
        s.speaker(first,sample,notify,cancel,alpha=True)
        protected={**before,**{p:hashlib.sha256(p.read_bytes()).digest() for p in (saved,export)}}
        def listing():return sorted(p.relative_to(data).as_posix() for p in data.rglob('*') if p.is_file())
        print('recovery',not off,'before',json.dumps(listing()),flush=True)
        assert media65.clear(s.CACHE,lambda size:size>0)
        print('after',json.dumps(listing()),flush=True)
        assert flag.exists()==off
        for p in data.rglob('*'):
            if p.is_file():
                assert p.suffix.lower() not in ('.mp4','.webm','.wav')
                if p.suffix=='.lock':
                    assert p.stat().st_size==0
                    continue
                b=p.read_bytes()
                assert all(job.text.encode() not in b for job in (first,other))
        assert all(hashlib.sha256(p.read_bytes()).digest()==h for p,h in protected.items())
        assert not marker.exists()
    print('PASS isolated single and batch speech, CPU MP4, WebM alpha, synthetic and stock cache checks, recovery on and off')
