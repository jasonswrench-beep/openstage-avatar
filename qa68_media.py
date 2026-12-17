# SPDX-License-Identifier: Apache-2.0
"""Exercise missing and manually chosen media tools with an isolated user profile and a real linked edit."""
import tempfile,os,sys,shutil,time,subprocess
from pathlib import Path
from unittest.mock import patch
base=Path(__file__).resolve().parent/('build/v70' if '--candidate70' in sys.argv else 'build/v68')
app=base/'OpenStage Author/Avatar'
assert Path(sys.executable).resolve().is_relative_to(app)
def walk(w):
    for c in w.winfo_children():
        yield c
        yield from walk(c)
def button(w,label):
    return next(b for b in walk(w) if isinstance(b,ttk.Button) and b.cget('text')==label)
def wait(w):
    end=time.monotonic()+35
    while time.monotonic()<end:
        root.update()
        if not button(w,'Done').instate(['disabled']):return
        time.sleep(.08)
    raise TimeoutError('Media dialog timeout')
def fail(fn):
    try:fn()
    except media68.MediaError:return
    raise AssertionError('Expected media rejection')
with tempfile.TemporaryDirectory(dir=base) as d:
    tmp=Path(d)
    os.environ['OPENSTAGE_AVATAR_DATA']=str(tmp/'Profile')
    import media68,runtime34 as rt,tkinter as tk,avatar20,workspace41,setup57
    from tkinter import ttk
    config=rt.manifest()
    original=media68.find(config)
    folder=tmp/'Local tools & media'
    if '--candidate70' in sys.argv:folder=folder/'bin'
    folder.mkdir(parents=True)
    for name,f in original.items():shutil.copyfile(f,folder/f.name)
    root=tk.Tk()
    root.withdraw()
    root.attributes('-alpha',0)
    errors=[]
    root.report_callback_exception=lambda *args:errors.append(args[1])
    editor=avatar20.Window(root)
    assert any(item[1]=='Media setup...' for item in workspace41.commands(editor))
    welcome=setup57.welcome(editor)
    assert button(welcome,'Media setup...')
    welcome.destroy()
    print('PASS welcome and Project shortcuts',flush=True)
    with patch.object(media68,'automatic',return_value=()):
        fail(lambda:rt.media('ffmpeg'))
        w=media68.show(editor)
        wait(w)
        assert any('No compatible' in l.cget('text') for l in walk(w) if isinstance(l,tk.Label))
        chosen=folder
        if '--candidate70' in sys.argv:
            chosen=folder.parent
            with patch.object(os,'startfile') as browser:
                button(w,'How to get FFmpeg').invoke()
                root.update()
                browser.assert_not_called()
                button(w,'Open release page').invoke()
                browser.assert_called_once_with(media68.DOWNLOAD)
                button(w,'Back to setup').invoke()
                root.update()
                assert w.grab_current()==w
            assert w.winfo_reqwidth()<=900 and w.winfo_reqheight()<=620
            print('PASS setup help and opt-in link with browser mocked, restored focus and minimum layout')
        with patch('tkinter.filedialog.askdirectory',return_value=str(chosen)):
            button(w,'Choose folder...').invoke()
            wait(w)
        assert rt.media('ffprobe')==folder/'ffprobe.exe'
        assert any('Both programs verified' in l.cget('text') for l in walk(w) if isinstance(l,tk.Label))
        print('PASS missing pair to verified selection in desktop UI',flush=True)
        bad=tmp/'bad'
        bad.mkdir()
        (bad/'ffmpeg.exe').write_bytes(b'wrong')
        (bad/'ffprobe.exe').write_bytes(b'bad')
        with patch('tkinter.filedialog.askdirectory',return_value=str(bad)):
            button(w,'Choose folder...').invoke()
            wait(w)
        assert media68.selected()==folder and rt.media('ffmpeg').parent==folder
        fail(lambda:media68.choose(Path('relative')))
        extra=folder/'extra.txt'
        extra.write_text('fixture')
        fail(lambda:rt.media('ffmpeg'))
        extra.unlink()
        assert rt.media('ffmpeg').parent==folder
        print('PASS invalid folder kept previous setting, relative path and unexpected sibling refused',flush=True)
    button(w,'Use automatic').invoke()
    wait(w)
    assert rt.media('ffmpeg')==original['ffmpeg'] and not media68.preference().exists()
    button(w,'Done').invoke()
    root.destroy()
    assert not errors,errors
    print('PASS automatic detection restored',flush=True)
    if '--roundtrip' in sys.argv and '--candidate70' not in sys.argv:
        env=dict(os.environ,AVATAR_QA_BIN=str(folder),PYTHONDONTWRITEBYTECODE='1',PYTHONPYCACHEPREFIX=str(tmp/'cache'))
        env.pop('OPENSTAGE_AVATAR_DATA')
        with (base/'roundtrip.log').open('w') as log:
            subprocess.run([os.environ['AVATAR_QA_SHELL'],'-NoProfile','-File',str(base.parent.parent/'qa61.ps1'),'-Staged','-Candidate68'],
                           cwd=base.parent.parent,check=True,env=env,stdout=log,stderr=subprocess.STDOUT)
        report=(base/'roundtrip.log').read_text('utf8',errors='replace')
        assert report.count('PASS alternate bin verified')>=2 and report.count('No editable source.')==5
        print('PASS paired Author edits and five learner exports with alternate tools')
