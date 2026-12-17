# SPDX-License-Identifier: Apache-2.0
"""Drive the installed System Check without changing the user's profile or clipboard."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os,sys,time

def run(parent):
    with TemporaryDirectory(dir=parent) as tmp:
        os.environ['OPENSTAGE_AVATAR_DATA']=tmp
        import runtime34 as rt
        assert rt.PACKAGED
        os.chdir(rt.ROOT)
        import tkinter as tk
        from tkinter import ttk
        from ctypes import windll,wintypes
        from PIL import ImageGrab
        import avatar20,check34,workspace41,audition35
        assert workspace41.VERSION>=58
        original=tk.Toplevel.__init__
        def hidden(win,*args,**kwargs):
            original(win,*args,**kwargs)
            win.attributes('-alpha',0)
        def children(widget):
            for child in widget.winfo_children():
                yield child
                yield from children(child)
        w=tk.Tk()
        w.withdraw()
        w.attributes('-alpha',0)
        failures=[]
        report=[]
        state=[]
        start=time.monotonic()
        try:
            app=avatar20.Window(w)
            w.deiconify()
            w.update()
            def visit():
                dlg=next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel) and c.title()=='Avatar system check')
                try:
                    assert time.monotonic()-start<90
                    buttons={c['text']:c for c in children(dlg) if isinstance(c,(tk.Button,ttk.Button))}
                    if str(buttons['Copy summary']['state'])!='normal':
                        w.after(80,visit)
                        return
                    dlg.update_idletasks()
                    for label,c in buttons.items():
                        assert c.winfo_width()>=c.winfo_reqwidth()-2,label
                    buttons['Copy summary'].invoke()
                    assert tmp not in report[-1] and f'Version {workspace41.RELEASE}' in report[-1]
                    if not state:
                        assert report[-1].count('| OK')==4
                        get_parent=windll.user32.GetParent
                        get_parent.argtypes=[wintypes.HWND]
                        get_parent.restype=wintypes.HWND
                        ImageGrab.grab(window=get_parent(dlg.winfo_id())).save(parent/'system-check.png')
                        state.append('repeat')
                        audition35.SAMPLES=Path(tmp)/'missing'
                        buttons['Check again'].invoke()
                        w.after(100,visit)
                        return
                    assert 'Narration | Check required' in report[-1] and report[-1].count('| OK')==3
                    buttons['Close'].invoke()
                except BaseException as exc:
                    failures.append(exc)
                    dlg.destroy()
            with patch.object(tk.Toplevel,'__init__',hidden),patch.object(tk.Toplevel,'clipboard_clear'),patch.object(tk.Toplevel,'clipboard_append',side_effect=report.append),patch.object(audition35,'SAMPLES',audition35.SAMPLES):
                w.after(150,visit)
                check34.show(app)
            if failures:raise failures[0]
            assert len(report)==2
            print(*report,sep='\n')
        finally:w.destroy()
if __name__=='__main__':run(Path(sys.argv[1]).resolve())
