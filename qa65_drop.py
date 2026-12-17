# SPDX-License-Identifier: Apache-2.0
"""Private Windows shell drop regression. Only close uniquely titled synthetic projects."""
import ctypes as c,os,tempfile,time,uuid,shutil,sys
from pathlib import Path
from ctypes import wintypes as w
from qa62_native import callback,windows,get_title,visible,post
base=Path(__file__).resolve().parent/('build/v66' if '--candidate66' in sys.argv else 'build/v65')
if '--candidate67' in sys.argv:base=base.with_name('v67')
bundle=base/'OpenStage Author/Avatar'
if '--review67' in sys.argv:bundle=base.with_name('v67')/'Review67/Avatar'
if '--msi68' in sys.argv:bundle=base.with_name('v68')/'Inspected/Avatar'
if '--trial77' in sys.argv:bundle=base.with_name('v77')/'Trial/Avatar'
ole=c.OleDLL('ole32')
shell=c.OleDLL('shell32')
P=c.c_void_p
def method(obj,slot,*args):
    ptr=c.cast(obj,c.POINTER(c.POINTER(P)))[0][slot]
    return c.WINFUNCTYPE(c.c_long,P,*args)(ptr)
def guid(s):return c.create_string_buffer(uuid.UUID(s).bytes_le)
def shell_item(path,iid):
    full=P()
    shell.SHParseDisplayName(str(path),None,c.byref(full),0,None)
    parent,child,result=P(),P(),P()
    try:
        shell.SHBindToParent(full,guid('000214e6-0000-0000-c000-000000000046'),c.byref(parent),c.byref(child))
        hr=method(parent,10,P,c.c_uint,P,P,P,P)(parent,None,1,c.byref(child),guid(iid),None,c.byref(result))
        if hr<0:raise OSError(hex(hr&0xffffffff))
        return result
    finally:
        if parent:method(parent,2)(parent)
        ole.CoTaskMemFree(full)
def drop(target,source):
    dest=shell_item(target,'00000122-0000-0000-c000-000000000046')
    src=shell_item(source,'0000010e-0000-0000-c000-000000000046')
    try:
        for slot,key in ((3,1),(6,0)):
            effect=w.DWORD(7)
            hr=method(dest,slot,P,w.DWORD,c.c_int64,P)(dest,src,key,0,c.byref(effect))
            if hr<0:raise OSError(hex(hr&0xffffffff))
    finally:
        for ptr in (src,dest):method(ptr,2)(ptr)
def close_project(stem):
    done=[]
    @callback
    def inspect(hwnd,_):
        if visible(hwnd):
            title=c.create_unicode_buffer(512)
            get_title(hwnd,title,512)
            if title.value.startswith(stem+'   /   OpenStage Avatar   /   Preview '):
                if post(hwnd,0x0010,0,0):done.append(title.value)
        return True
    end=time.monotonic()+55
    while time.monotonic()<end:
        windows(inspect,0)
        if done:return done[0]
        time.sleep(.2)
    raise TimeoutError('No exact title for '+stem)
if __name__=='__main__':
    ole.OleInitialize(None)
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        assert ' ' not in str(folder)
        os.environ['OPENSTAGE_AVATAR_DATA']=str(folder/'Profile')
        os.environ['PATH']=str(folder)+os.pathsep+os.environ['PATH']
        os.environ['QA65']='UnwantedExpansion'
        os.chdir(bundle)
        sys.path.insert(0,str(bundle))
        import projects27,studio20 as s
        path=folder/'sample.osavatar'
        projects27.save(path,s.Job('A private launch check.',presenter=s.FIRST_HEAD))
        token='Check'+uuid.uuid4().hex[:9]
        probe=folder/'BluePaper65.osavatar.cmd'
        probe.write_text('@echo off\n@echo unexpected > "%~dp0marker.txt"\n')
        found=shutil.which('BluePaper65.osavatar',path=str(folder))
        if not found or not probe.samefile(found):
            raise RuntimeError('The filename probe is not discoverable')
        print('PASS filename probe resolution',flush=True)
        for suffix in ('&BluePaper65','^Autumn','%QA65%','!Fall!','(2026),',' project & notes','_café'):
            file=folder/(token+suffix+'.osavatar')
            shutil.copyfile(path,file)
            drop(bundle/'OpenStage Avatar.exe',file)
            title=close_project(file.stem)
            assert not (folder/'marker.txt').exists()
            print('PASS shell drop',ascii(title),'marker absent',flush=True)
        time.sleep(2)
        assert (folder/'Profile/Cache').exists()
    ole.OleUninitialize()
