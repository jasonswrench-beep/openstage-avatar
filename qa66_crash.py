# SPDX-License-Identifier: Apache-2.0
"""End only the synthetic parent and its own packaged child, under a new test directory."""
import json,os,sys,tempfile,subprocess as sp,time,shutil
from pathlib import Path
from qa62_native import callback,windows,get_title,get_pid,visible,w,c
base=Path(__file__).resolve().parent/'build/v66'
exe=base/'qa66_sessions.exe'
app=base/'OpenStage Author/Avatar'
def wait_ui(proc):
    found=[]
    @callback
    def visit(hwnd,_):
        pid=w.DWORD()
        get_pid(hwnd,c.byref(pid))
        if pid.value==proc.pid and visible(hwnd):
            buf=c.create_unicode_buffer(512)
            get_title(hwnd,buf,512)
            if ' /   OpenStage Avatar   /   Preview' in buf.value or buf.value.startswith('Edit avatar scripts |'):
                found.append(buf.value)
        return True
    deadline=time.monotonic()+80
    while time.monotonic()<deadline and proc.poll() is None:
        windows(visit,0)
        if found:return found[0]
        time.sleep(.15)
    raise RuntimeError('Packaged window did not appear')
def stop(p):
    if p is not None and p.poll() is None:
        p.kill()
        p.wait(timeout=15)
with tempfile.TemporaryDirectory(dir=base) as tmp:
    folder=Path(tmp)
    (folder/'.qa66').touch()
    os.environ['OPENSTAGE_AVATAR_DATA']=str(folder/'Profile')
    sys.path.insert(0,str(app))
    os.chdir(app)
    import projects27,studio20 as s
    job=s.Job('Test caption from a private slide.',s.FIRST_HEAD)
    project=folder/'source.osavatar'
    projects27.save(project,job)
    def sweep():sp.run([exe,folder],check=True,timeout=15)
    for i,kind in enumerate(('new','edit','batch','scripts')):
        stem='avatar-662-'+str(i)
        session=folder/'OpenStage-Avatar-Sessions'/stem
        host=sp.Popen([exe,folder,stem],stdout=sp.PIPE,text=True)
        child=None
        try:
            assert host.stdout.readline().strip()=='ready'
            (session/'scripts.json').unlink()
            (session/'supports-webm').write_text('1')
            if kind=='scripts':
                shutil.copyfile(project,session/'input-0.osavatar')
                (session/'scripts.json').write_text(json.dumps([dict(number=1,title='Test',src='avatar-1-2.webm',
                    selected=True,description='Test description')]))
            elif kind=='edit':shutil.copyfile(project,session/'input.osavatar')
            elif kind=='batch':
                (session/'slides.json').write_text(json.dumps([dict(number=n,title='Test',occupied=False) for n in (1,2)]))
            else:(session/'seed.txt').write_text(job.text)
            child=sp.Popen([app/'Runtime/Python/pythonw.exe','-I','-B',app/'OpenStage_Avatar.pyw','--author',session],cwd=app)
            title=wait_ui(child)
            stop(host)
            sweep()
            assert session.is_dir() and child.poll() is None
            stop(child)
            sweep()
            assert not session.exists()
            print('PASS',kind,title,'retained while active, removed on sweep',flush=True)
        finally:
            stop(child)
            stop(host)
            host.stdout.close()
