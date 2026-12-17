# SPDX-License-Identifier: Apache-2.0
"""Exercise the bundled app with a disposable profile and a native two-take test result."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json, os, sys, shutil, subprocess, threading

def main(native):
    root=native.parent
    entries=json.loads(native.read_text(encoding='utf8'))
    assert len(entries)==2
    with TemporaryDirectory(dir=root) as folder:
        profile=Path(folder)
        os.environ['OPENSTAGE_AVATAR_DATA']=str(profile)
        import tkinter as tk
        import avatar20, runtime34 as rt, returns40, studio20, bridge32, projects27
        assert rt.PACKAGED and rt.DATA==profile
        os.chdir(rt.ROOT)
        # Use the real copies made before the host accepted either take.
        folder=profile/'Cache/recovery/Returns'
        shutil.copytree(root/'Tester/Cache/recovery/Returns',folder)
        copies=returns40.recent(folder)
        assert len(copies)==2
        for entry,clip in zip(copies,reversed(entries)):
            doc=projects27.open_project(entry.path)
            assert doc.description==clip['description'] and doc.job.script()==clip['transcript']
            assert doc.presenter_ok and doc.job.recording is not None
        session=profile/'avatar-21-40'
        session.mkdir()
        w=tk.Tk()
        w.withdraw()
        try:
            app=avatar20.Window(w)
            bridge32.attach(app,session)
            w.update_idletasks()
            assert app.current_job().text==''
            dialog=returns40.browse(app)
            dialog.withdraw()
            buttons=[button for frame in dialog.winfo_children() for button in frame.winfo_children()
                     if isinstance(button,tk.Button) and button['text']=='Load into Avatar']
            assert len(buttons)==1
            buttons[0].invoke()
            assert app.description.get()==entries[1]['description']
            assert app.current_job().script()==entries[1]['transcript']
            assert app.presenter.get()=='Aisyah' and app.voice.get()=='George (UK)'
            app.description.set('A revised description after recovery.')
            with patch.object(studio20,'narration_dir',side_effect=AssertionError('Repeat synthesis')):
                bridge32.render(session,app.current_job(),lambda *args:None,threading.Event(),app.description.get(),history=folder)
            result=session/'result'
            out=projects27.open_project(result/'source.osavatar')
            assert out.description==app.description.get() and out.job.script()==entries[1]['transcript']
            assert (result/'description.txt').read_text(encoding='utf8')==out.description
            assert out.job.script() in (result/'clip.vtt').read_text(encoding='utf8')
            assert len(returns40.recent(folder))==3
            streams=json.loads(subprocess.check_output([str(rt.RUNTIME/'Media/ffprobe.exe'),'-v','error','-show_entries','stream=codec_type,width,height','-of','json',str(result/'clip.mp4')],creationflags=subprocess.CREATE_NO_WINDOW))['streams']
            assert {s['codec_type'] for s in streams}=={'video','audio','subtitle'}
            print('PASS restored through the recent returns dialog, reused audio, changed alt text and exported again.',streams,flush=True)
        finally:w.destroy()

if __name__=='__main__':main(Path(sys.argv[1]).resolve())
