# SPDX-License-Identifier: Apache-2.0
"""Run the optimized native cancel test in a private Windows Job. Touch only that job's Avatar window."""
import ctypes as c,os,shutil,subprocess,tempfile,time
from ctypes import wintypes as w
from integration62 import QA,APP,AVATAR
kernel=c.WinDLL('kernel32',use_last_error=True)
ui=c.WinDLL('user32',use_last_error=True)
def api(dll,name,result,*types):
    fn=getattr(dll,name)
    fn.argtypes=types
    fn.restype=result
    return fn

def require(ok):
    if not ok:raise c.WinError(c.get_last_error())

new_job=api(kernel,'CreateJobObjectW',w.HANDLE,c.c_void_p,w.LPCWSTR)
join=api(kernel,'AssignProcessToJobObject',w.BOOL,w.HANDLE,w.HANDLE)
query=api(kernel,'QueryInformationJobObject',w.BOOL,w.HANDLE,c.c_int,c.c_void_p,w.DWORD,c.c_void_p)
close=api(kernel,'CloseHandle',w.BOOL,w.HANDLE)
stop=api(kernel,'TerminateJobObject',w.BOOL,w.HANDLE,w.UINT)
get_pid=api(ui,'GetWindowThreadProcessId',w.DWORD,w.HWND,c.POINTER(w.DWORD))
get_title=api(ui,'GetWindowTextW',c.c_int,w.HWND,w.LPWSTR,c.c_int)
visible=api(ui,'IsWindowVisible',w.BOOL,w.HWND)
post=api(ui,'PostMessageW',w.BOOL,w.HWND,w.UINT,w.WPARAM,w.LPARAM)
callback=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
windows=api(ui,'EnumWindows',w.BOOL,callback,w.LPARAM)
class Members(c.Structure):
    _fields_=[('count',w.DWORD),('listed',w.DWORD),('pids',c.c_size_t*64)]

def exercise(check,base):
    project=base/'Cancel.osproj'
    env=dict(os.environ,OSAVATAR_TEST_DIR=str(project),LOCALAPPDATA=str(base/'Local'),
             OPENSTAGE_AVATAR_DEV=str(base/'absent'),OPENSTAGE_AVATAR_PYTHON=str(base/'unused.exe'),
             OPENSTAGE_AVATAR_DATA=str(base/'override'),PYTHONPATH=str(base/'absent'))
    job=new_job(None,None)
    require(job)
    closed=[]
    try:
        with subprocess.Popen([check,'--exact','avatar::tests::installed_cancel','--ignored','--nocapture'],
                              cwd=base,env=env) as proc:
            try:
                require(join(job,int(proc._handle)))
                deadline=time.monotonic()+70
                while proc.poll() is None:
                    if time.monotonic()>deadline:raise TimeoutError('The native Avatar test did not close.')
                    if not closed:
                        members=Members()
                        require(query(job,3,c.byref(members),c.sizeof(members),None))
                        owned=set(members.pids[:members.listed])-{proc.pid}
                        @callback
                        def find(hwnd,_):
                            pid=w.DWORD()
                            get_pid(hwnd,c.byref(pid))
                            if pid.value in owned and visible(hwnd):
                                title=c.create_unicode_buffer(512)
                                get_title(hwnd,title,512)
                                if ' /   OpenStage Avatar   /   Preview ' in title.value and not closed:
                                    if post(hwnd,0x0010,0,0):closed.append(title.value)
                            return True
                        if owned:require(windows(find,0))
                    time.sleep(.1)
                assert proc.returncode==0 and len(closed)==1,closed
                assert not (base/'override').exists()
                print('PASS native release launch and cancel',closed[0])
            finally:
                if proc.poll() is None:
                    stop(job,1)
                    if proc.poll() is None:proc.kill()
    finally:close(job)

if __name__=='__main__':
    assert (APP/'openstage-editor.exe').is_file() and (AVATAR/'AuthorBridge.json').is_file()
    with tempfile.TemporaryDirectory(dir=QA) as tmp:
        base=__import__('pathlib').Path(tmp)
        check=APP/(base.name+'-test.exe')
        with check.open('xb') as out,(QA/'check62.exe').open('rb') as src:
            shutil.copyfileobj(src,out)
        try:exercise(check,base)
        finally:
            # Windows may retain the executable mapping briefly after the test exits.
            for attempt in range(60):
                try:
                    check.unlink(missing_ok=True)
                    break
                except PermissionError:
                    if attempt==59:raise
                    time.sleep(.2)
