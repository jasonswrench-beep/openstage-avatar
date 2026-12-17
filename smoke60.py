# SPDX-License-Identifier: Apache-2.0
"""Check compact and full-size pickers in the isolated Windows preview."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os,sys

def run(base):
    with TemporaryDirectory(dir=base) as temp:
        os.environ['OPENSTAGE_AVATAR_DATA']=temp
        import runtime34 as rt
        assert rt.PACKAGED
        os.chdir(rt.ROOT)
        import tkinter as tk
        from tkinter import ttk
        from ctypes import windll,wintypes
        from PIL import ImageGrab
        import gallery29,audition35,photos38,avatar20,workspace41
        assert workspace41.VERSION>=60
        handle=windll.user32.GetParent
        handle.argtypes=[wintypes.HWND]
        handle.restype=wintypes.HWND
        root=tk.Tk()
        root.attributes('-alpha',0)
        original=tk.Toplevel.__init__
        def hidden(win,*args,**kwargs):
            original(win,*args,**kwargs)
            win.attributes('-alpha',0)
        def descendants(win):
            for c in win.winfo_children():
                yield c
                yield from descendants(c)
        errors=[]
        root.report_callback_exception=lambda kind,error,tb:errors.append(error)
        def check(win,name):
            root.update()
            if errors:raise errors[0]
            ImageGrab.grab(window=handle(win.winfo_id())).save(base/(name+'.png'))
            for c in descendants(win):
                if isinstance(c,ttk.Button):
                    assert c.winfo_width()>=c.winfo_reqwidth()-2,(c['text'],c.winfo_width(),c.winfo_reqwidth())
            print(name,win.winfo_geometry(),flush=True)
        try:
            with patch.object(tk.Toplevel,'__init__',hidden):
                app=avatar20.Window(root)
                root.update()
                g=gallery29.Gallery(app,avatar20.portrait)
                check(g,'Presenters')
                assert len(g.tiles.winfo_children())==15 and g.columns==4
                g.geometry('460x410')
                check(g,'Compact')
                assert g.columns==2
                cards=g.tiles.winfo_children()
                assert cards[-1].grid_info()['row']==7
                assert cards[0].winfo_height()+12<=g.canvas.winfo_height()
                g.search.focus_force()
                root.update()
                for key,expected in [('Down',cards[0]),('Right',cards[1]),('Down',cards[3]),('Control-f',g.search)]:
                    root.focus_get().event_generate('<'+key+'>')
                    root.update()
                    assert root.focus_get()==expected,key
                    if expected!=g.search:
                        top=g.canvas.canvasy(0)
                        assert 0<=expected.winfo_y()-top<=g.canvas.winfo_height()-expected.winfo_height()
                g.query.set('missing')
                assert not g.tiles.winfo_children()
                g.query.set('Aisyah')
                g.tiles.winfo_children()[0].invoke()
                assert app.presenter.get()=='Aisyah'
                def click_upload():
                    win=next(c for c in root.winfo_children() if isinstance(c,gallery29.Gallery))
                    next(c for c in descendants(win) if isinstance(c,ttk.Button) and c['text']=='Add your photo').invoke()
                with patch.object(app,'add_portrait') as upload:
                    root.after(100,click_upload)
                    gallery29.browse(app,avatar20.portrait)
                    upload.assert_called_once_with()
                app.voice.set('Heart')
                b=audition35.Browser(app)
                check(b,'Voices')
                b.geometry('460x440')
                b.accent.set('UK')
                assert len(b.names)==8
                check(b,'CompactVoices')
                with patch('winsound.PlaySound') as audio:
                    b.preview()
                    assert audio.called and b.timer and app.voice.get()=='Heart'
                    previous=b.chosen
                    b.list.selection_clear(0,'end')
                    b.list.selection_set(1)
                    b.changed()
                    b.previous()
                    assert b.history[0]==previous and b.chosen!=previous
                    b.query.set('No such voice')
                    assert not b.timer and b.use['state']=='disabled'
                    b.close()
                assert app.voice.get()=='Heart'
                b=audition35.Browser(app)
                b.query.set('Bella')
                b.accept()
                assert app.voice.get()=='Bella'
                photos=photos38.Photos(app)
                check(photos,'Photos')
                assert not photos.entries
                photos.destroy()
                if errors:raise errors[0]
                print('Presenter selection and upload, audition, cancel, accept and photo management passed.')
        finally:root.destroy()
if __name__=='__main__':run(Path(sys.argv[1]).resolve())
