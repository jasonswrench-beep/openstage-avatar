# SPDX-License-Identifier: Apache-2.0
"""Packaged notice browser smoke test with a temporary user profile."""
import os,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

def run(parent):
    with TemporaryDirectory(dir=parent) as temp:
        os.environ['OPENSTAGE_AVATAR_DATA']=temp
        import runtime34 as rt
        assert rt.PACKAGED
        os.chdir(rt.ROOT)
        import tkinter as tk
        from tkinter import ttk
        import avatar20,workspace41 as ui,about59,bridge32
        from PIL import ImageGrab
        from ctypes import windll,wintypes
        entries=about59.load()
        print('Verified',len(entries),'entries',flush=True)
        assert not any(str(Path.home()).casefold() in row['text'].casefold() for row in entries)
        w=tk.Tk()
        w.attributes('-alpha',0)
        original=tk.Toplevel.__init__
        def hidden(win,*args,**kwargs):
            original(win,*args,**kwargs)
            win.attributes('-alpha',0)
        def children(win):
            for c in win.winfo_children():
                yield c
                yield from children(c)
        def launch():
            _,_,menu,i=next(c for c in ui.commands(app) if c[1]=='About and licenses...')
            menu.invoke(i)
            w.update()
            win=next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel) and c.title()=='About OpenStage Avatar')
            def widget(kind):return next(c for c in children(win) if isinstance(c,kind))
            return win,widget(ttk.Entry),widget(tk.Listbox),widget(tk.Text)
        failures=[]
        w.report_callback_exception=lambda kind,error,tb:failures.append(error)
        try:
            app=avatar20.Window(w)
            w.update()
            with patch.object(tk.Toplevel,'__init__',hidden):
                dlg,field,listing,view=launch()
                assert listing.size()==len(entries)
                assert 'Apache License' in view.get('1.0','end')
                def search(q):
                    field.delete(0,'end')
                    field.insert(0,q)
                    w.update()
                    return view.get('1.0','end')
                assert 'MIT License' in search('espeakng-loader')
                assert 'GNU GENERAL PUBLIC LICENSE' in search('eSpeak NG')
                assert 'Apache License' in search('tokenizers 0.23.3')
                assert 'Try another' in search('unmatched query') and not listing.size()
                search('numpy')
                assert listing.size()==2
                assert 'Desktop' in listing.get(0) and 'Narration' in listing.get(1)
                listing.selection_clear(0,'end')
                listing.selection_set(1)
                listing.event_generate('<<ListboxSelect>>')
                w.update()
                search('')
                parent_id=windll.user32.GetParent
                parent_id.argtypes=[wintypes.HWND]
                parent_id.restype=wintypes.HWND
                ImageGrab.grab(window=parent_id(dlg.winfo_id())).save(parent/'about.png')
                dlg.geometry('640x395')
                w.update()
                print('Reading area',view.winfo_width(),view.winfo_height(),flush=True)
                assert view.winfo_width()>190 and view.winfo_height()>120
                dlg.geometry('880x570')
                w.update()
                assert view.winfo_height()>250
                field.focus_force()
                field.event_generate('<Down>')
                w.update()
                assert w.focus_get()==listing
                listing.event_generate('<Control-f>')
                w.update()
                assert w.focus_get()==field
                dlg.destroy()
                session=Path(temp)/'avatar-59-1'
                session.mkdir()
                (session/'seed.txt').write_text('Sample text')
                (session/'slides.json').write_text('[{"number":1,"occupied":false,"title":"Example"}]')
                bridge32.attach(app,session)
                with patch.object(about59,'load',side_effect=ValueError('Local notices unavailable')):
                    dlg,field,listing,view=launch()
                    assert field.instate(['disabled']) and not listing.size()
                    assert 'Local notices unavailable' in view.get('1.0','end')
                    dlg.destroy()
                if failures:raise failures[0]
                print('Search, selection, small window and Author companion passed.')
        finally:w.destroy()
if __name__=='__main__':run(Path(sys.argv[1]).resolve())
