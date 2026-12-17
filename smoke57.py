# SPDX-License-Identifier: Apache-2.0
"""Exercise the bundled Windows editor against a clean, temporary profile."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


def run(folder):
    os.environ['OPENSTAGE_AVATAR_DATA']=str(folder)
    import runtime34 as rt
    os.chdir(rt.ROOT)
    assert rt.PACKAGED
    import tkinter as tk
    from tkinter import ttk
    import avatar20, bridge32, check34, clips_ui46, gpu54, preferences57 as prefs
    import projects27, setup57, studio20 as studio, workspace41
    assert workspace41.VERSION>=57
    w=tk.Tk()
    w.withdraw()
    w.attributes('-alpha',0.0)
    original=tk.Toplevel.__init__
    def hidden(window,*args,**kwargs):
        original(window,*args,**kwargs)
        window.attributes('-alpha',0.0)
    tk.Toplevel.__init__=hidden
    failures=[]
    def unexpected(*args,**kwargs):
        raise AssertionError(args)
    for method in ('showwarning','showerror','showinfo','askyesnocancel'):
        setattr(avatar20.messagebox,method,unexpected)
    w.report_callback_exception=lambda kind,error,tb: failures.append(error)
    def children(window):
        for widget in window.winfo_children():
            yield widget
            yield from children(widget)
    def click(window,text):
        item=next(c for c in children(window) if isinstance(c,(tk.Button,ttk.Button)) and c['text']==text)
        assert item['state']=='normal',text
        item.invoke()
        if failures:raise failures[0]
    def choice(window,values):
        return next(c for c in children(window) if isinstance(c,ttk.Combobox) and tuple(c['values'])==tuple(values))
    def check_layout(window):
        w.update()
        print(window.title(),window.winfo_reqwidth(),window.winfo_reqheight(),flush=True)
        assert window.winfo_reqheight()<w.winfo_screenheight()-40
        for c in children(window):
            if isinstance(c,(tk.Button,ttk.Button)):
                assert c.winfo_width()>=c.winfo_reqwidth()-2, (c['text'],c.winfo_width(),c.winfo_reqwidth())
    try:
        app=avatar20.Window(w)
        w.deiconify()
        setup57.launch(app)
        w.update()
        welcome=next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel))
        assert abs((welcome.winfo_rootx()*2+welcome.winfo_width())-(w.winfo_rootx()*2+w.winfo_width()))<40, (welcome.winfo_geometry(),w.winfo_geometry())
        assert not app.current_job().text and not (folder/'preferences.json').exists()
        check_layout(welcome)
        print('First launch',flush=True)
        click(welcome,'Try the sample script')
        assert app.current_job().text==studio.SAMPLE
        assert app.project_state()==app.saved_state
        app.text.insert('end','\nMy unsaved changes')
        app.voice.set('Michael')
        before=app.project_state()
        win=setup57.preferences(app)
        check_layout(win)
        style=ttk.Style(w)
        state=('focus','readonly')
        assert style.lookup('TCombobox','foreground',state)!=style.lookup('TCombobox','fieldbackground',state)
        click(win,'Use current presenter and narration')
        assert choice(win,studio.VOICES).get()=='Michael'
        choice(win,studio.PRESENTERS).set('Harold')
        choice(win,prefs.STARTS).set('Blank project')
        choice(win,studio.SPEEDS).set('1.10')
        choice(win,studio.MODES).set('Conversational')
        with patch('tkinter.filedialog.askdirectory',return_value=str(folder)):
            click(win,'Choose...')
        click(win,'Save preferences')
        assert app.dir==folder and before==app.project_state() and before!=app.saved_state
        assert prefs.load()[0]==prefs.Defaults('Blank project','Harold','Michael','Conversational','1.10',str(folder))
        assert gpu54.preference()=='Automatic'
        with patch('tkinter.messagebox.askyesnocancel',return_value=None):
            app.new_project()
        assert app.project_state()==before
        with patch('tkinter.messagebox.askyesnocancel',return_value=False):
            app.new_project()
        assert app.current_job()==prefs.load()[0].job()
        assert app.project_state()==app.saved_state
        assert setup57.start(app) is None and app.current_job()==prefs.load()[0].job()
        win=setup57.preferences(app)
        click(win,'Reset defaults')
        click(win,'Cancel')
        assert prefs.load()[0].presenter=='Harold'
        print('New project, dirty edits, cancel and saved preferences passed',flush=True)

        path=folder/'saved.osavatar'
        job=studio.Job('Already saved.',presenter='Aisyah',voice='Heart')
        projects27.save(path,job)
        with patch.object(setup57,'welcome',side_effect=AssertionError('Unexpected welcome')):
            setup57.start(app,path)
        assert app.project_file==path and app.current_job()==job and app.project_state()==app.saved_state
        win=setup57.preferences(app)
        click(win,'Reset defaults')
        click(win,'Save preferences')
        assert app.current_job()==job and prefs.load()[0]==prefs.Defaults()
        app.recovery_dir.mkdir(parents=True,exist_ok=True)
        draft=app.recovery_dir/'Draft_example.osavatar'
        projects27.save(draft,studio.Job('Unfinished.',presenter='Harold'))
        with patch('tkinter.filedialog.askopenfilename',return_value=str(draft)):
            welcome=setup57.welcome(app)
            check_layout(welcome)
            click(welcome,'Recover a draft...')
        assert app.current_job().text=='Unfinished.' and app.project_file is None
        assert app.project_state()!=app.saved_state and draft.exists()
        print('Explicit file and draft recovery passed',flush=True)

        checks=list(check34.inspect())
        for check in checks:print(check,flush=True)
        assert len(checks)==4 and all(ok for _,ok,_ in checks)
        session=folder/'avatar-57-1'
        session.mkdir()
        (session/'seed.txt').write_text('Author slide')
        (session/'slides.json').write_text('[{"number":1,"occupied":false,"title":"Example"}]')
        prefs.save(prefs.Defaults('Sample script','Harold','Michael'))
        bridge32.attach(app,session)
        assert app.current_job().text=='Author slide' and app.voice.get()=='Heart'
        assert setup57.start(app) is None and setup57.preferences(app) is None
        labels=[name for _,name,*_ in workspace41.commands(app)]
        assert 'Preferences...' not in labels and 'Welcome to Avatar...' not in labels
        assert 'Send to slides...' in labels and 'Rendering settings...' in labels
        assert 'OpenScroll course...' not in labels
        dlg=clips_ui46.show(app,linked=True)
        assert len(dlg.groups)==1
        dlg.win.destroy()
        if failures:raise failures[0]
        print('Author handoff, shared rendering settings and slide dialog passed',flush=True)
    finally:
        w.destroy()
        tk.Toplevel.__init__=original


if __name__=='__main__':
    with TemporaryDirectory(dir=Path(sys.argv[1]).resolve()) as tmp:
        run(Path(tmp))
