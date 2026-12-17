# SPDX-License-Identifier: Apache-2.0
"""Review the linked editor at its minimum window size with a disposable project."""
import os,sys,json,shutil,tkinter as tk
from pathlib import Path
from tempfile import TemporaryDirectory
from ctypes import windll,wintypes
from PIL import ImageGrab
from tkinter import ttk
run=Path(sys.argv[1]).resolve()
bundle=Path(sys.executable).resolve().parents[2]
assert (bundle/'OpenStage_Avatar.pyw').is_file() and (bundle/'Runtime/manifest.json').is_file()
sys.path.insert(0,str(bundle))
os.chdir(bundle)
os.environ['OPENSTAGE_AVATAR_DATA']=str(run/'UIProfile')
import avatar20,bridge32,runtime34
assert runtime34.PACKAGED
handle=windll.user32.GetParent
handle.argtypes=[wintypes.HWND]
handle.restype=wintypes.HWND
def walk(w):
    for c in w.winfo_children():
        yield c
        yield from walk(c)
def review(new):
    root=tk.Tk()
    root.withdraw()
    root.attributes('-alpha',0)
    errors=[]
    root.report_callback_exception=lambda kind,err,tb:errors.append(err)
    try:
        with TemporaryDirectory(dir=run) as tmp:
            folder=Path(tmp)/'avatar-61-1'
            folder.mkdir()
            (folder/'supports-webm').write_text('1')
            if new:
                (folder/'slides.json').write_text(json.dumps([dict(number=n,title='Slide '+str(n),occupied=False) for n in [1,2]]))
                (folder/'seed.txt').write_text('Our workshop starts on Monday.')
            else:
                last=json.loads((run/'Lesson.json').read_bytes())[1]
                shutil.copyfile(run/'Lesson.osproj/avatar-sources'/(Path(last['src']).stem+'.osavatar'),folder/'input.osavatar')
            a=avatar20.Window(root)
            bridge32.attach(a,folder)
            root.deiconify()
            root.update()
            for menu in (a.project_menu,a.export_menu,a.narration_menu):
                print([menu.entrycget(i,'label') for i in range(menu.index('end')+1) if menu.type(i)=='command'])
            print('Minimum size',root.minsize())
            root.geometry('%dx%d'%root.minsize())
            root.update()
            name='Insert' if new else 'Edit'
            ImageGrab.grab(window=handle(root.winfo_id())).save(run/(name+'.png'))
            for c in walk(root):
                if isinstance(c,(ttk.Button,tk.Button)) and c.winfo_ismapped() and c.winfo_width()<c.winfo_reqwidth()-2:
                    raise AssertionError((c['text'],c.winfo_width(),c.winfo_reqwidth()))
            if errors:raise errors[0]
            assert a.make.winfo_ismapped() and a.make['text']=='Save to Author'
            assert a.text.winfo_ismapped()
            if new:assert a.send_slides.winfo_ismapped()
            else:assert a.description.get()==last['description'] and a.current_job().script()==last['transcript']
    finally:root.destroy()
review(True)
review(False)

