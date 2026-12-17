# SPDX-License-Identifier: Apache-2.0
"""Drive the installed Windows UI silently through a scripted profile. Test files only."""
from pathlib import Path
import sys,os,runpy,traceback,tempfile

def main():
    import runtime34 as rt
    import avatar20,studio20 as studio,tkinter as tk
    from unittest.mock import patch
    import audition35,check34,photos38
    assert rt.PACKAGED
    assert all(Path(p).resolve().is_relative_to(rt.ROOT) for p in sys.path)
    original=avatar20.Window
    class Exercise(original):
        def __init__(self,win):
            super().__init__(win)
            win.update_idletasks()
            assert len(studio.PRESENTERS)==15 and self.presenter.get()=='Aisyah'
            assert not (rt.DATA/'Presenters').exists()
            self.presenter.set('Mei')
            voices=audition35.Browser(self)
            voices.withdraw()
            voices.query.set('heart')
            with patch('winsound.PlaySound') as audio:
                voices.preview()
                assert audio.called
                voices.accept()
            assert self.voice.get()=='Heart'
            assert all(ok for _,ok,_ in check34.inspect())
            assert not self.portable.winfo_manager()
            photos=photos38.Photos(self)
            photos.withdraw()
            assert not photos.entries
            photos.destroy()
            assert self.project_menu.index('My photos...') is not None
            status.write_text('PASS 15 heads, voice comparison, personal gallery and installed component checks.',encoding='utf8')
            win.after_idle(win.destroy)
    def fail(*args,**kwargs):
        raise RuntimeError(str(args))
    avatar20.Window=Exercise
    avatar20.messagebox.showerror=fail
    tk.Tk.deiconify=lambda root:None
    sys.argv=[str(rt.ROOT/'OpenStage_Avatar.pyw')]
    os.chdir(rt.ROOT)
    runpy.run_path(sys.argv[0],run_name='__main__')

if __name__=='__main__':
    status=Path(sys.argv[1]).absolute()
    try:
        with tempfile.TemporaryDirectory(dir=status.parent) as folder:
            os.environ['OPENSTAGE_AVATAR_DATA']=folder
            main()
    except BaseException:
        status.write_text(traceback.format_exc(),encoding='utf8')
        raise
