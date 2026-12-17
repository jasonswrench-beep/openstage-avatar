# SPDX-License-Identifier: Apache-2.0
"""For the ignored Rust native_round_trip test only. Use a fresh OSAVATAR_TEST_DIR."""
import os,sys,runpy,traceback,tkinter as tk
from pathlib import Path
project=Path(os.environ['OSAVATAR_TEST_DIR']).resolve()
base=project.parent
root=Path(os.environ['OSAVATAR_QA_ROOT']).resolve()
assert project.name=='Lesson.osproj' and project.is_relative_to(root/'build/v61')
bundle=Path(sys.executable).resolve().parents[2]
assert (bundle/'OpenStage_Avatar.pyw').is_file() and (bundle/'Runtime/manifest.json').is_file()
os.environ['OPENSTAGE_AVATAR_DATA']=str(base/'Profile')
os.environ['PATH']=str(Path(os.environ['WINDIR'])/'System32')
sys.path.insert(0,str(bundle))
os.chdir(bundle)
import avatar20,bridge32,runtime34,workspace41
assert runtime34.PACKAGED and workspace41.VERSION>=60
if 'v68' in bundle.parts:
    import media68
    # Only the disposable test profile sees the alternate, preverified media pair.
    alt=Path(os.environ['AVATAR_QA_BIN'])
    assert alt.parent.parent==root/'build/v68'
    media68.choose(alt)
    assert runtime34.media('ffmpeg').parent==alt
    print('PASS alternate bin verified in linked session',flush=True)
def fail(*args,**kwargs):
    print('Unexpected dialog or error:',args,flush=True)
    os._exit(1)
def error(self,*args):
    traceback.print_exception(*args)
    fail(args[1])
tk.Tk.report_callback_exception=error
tk.Tk.deiconify=lambda self:None
avatar20.messagebox.showerror=avatar20.messagebox.showinfo=fail
original=bridge32.attach
def exercise(app,folder):
    original(app,folder)
    if (Path(folder)/'input.osavatar').is_file():
        assert app.current_job().script()=='Our workshop starts on Monday.'
        assert app.presenter.get()=='Aisyah' and app.voice.get()=='Bella'
        assert app.description.get()=='Aisyah presents the lesson.'
        app.text.replace('1.0','end','Our workshop starts on Friday at noon.')
        print('Reopened first take, retained Aisyah, Bella and Author description. Revising script.',flush=True)
    else:
        assert app.current_job().text=='Selected slide text'
        app.presenter.set('Aisyah')
        app.voice.set('Bella')
        app.description.set('Aisyah presents the lesson.')
        app.text.replace('1.0','end','Our workshop starts on Monday.')
        print('Rendering first take from selected text.',flush=True)
    app.w.after(210000,lambda:fail('timeout'))
    app.w.after_idle(app.make.invoke)
bridge32.attach=exercise
runpy.run_path(str(bundle/'OpenStage_Avatar.pyw'),run_name='__main__')
