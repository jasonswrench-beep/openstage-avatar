# SPDX-License-Identifier: Apache-2.0
"""Render a transparent slide take and reopen it in the packaged companion."""
import os,sys,tempfile,threading,json
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch

def run(root):
    import runtime34,studio20 as st,bridge32,projects27,avatar20,reading_ui45
    import tkinter as tk
    os.chdir(runtime34.ROOT)
    assert runtime34.PACKAGED and runtime34.DATA==root
    a=root/'avatar-45-1'
    a.mkdir()
    (a/'supports-webm').write_text('1')
    (a/'seed.txt').write_text('Welcome to OpenStage.\nTry it now.')
    w=tk.Tk()
    w.withdraw()
    try:
        app=avatar20.Window(w)
        bridge32.attach(app,a)
        app.text.mark_set('insert','1.0')
        dialog=reading_ui45.edit(app)
        dialog.win.withdraw()
        dialog.say.insert('1.0','Welcome to Open Stage.')
        dialog.pause.set('1 second')
        dialog.style.set('Emphasized')
        dialog.apply()
        job=app.current_job()
        assert job.cues==((1,'Welcome to Open Stage.',1000,'Emphasized'),)
        bridge32.render(a,job,lambda *m:print(*m,flush=True),threading.Event(),'Aisyah gives a welcome.')
        out=a/'result'
        assert (out/'clip.webm').is_file()
        doc=projects27.open_project(out/'source.osavatar')
        assert doc.job.cues==job.cues and doc.job.recording.matches(doc.job)
        assert (out/'transcript.txt').read_text()==job.script()
        assert 'OpenStage.' in (out/'clip.vtt').read_text()
        folder=doc.job.recording.verify()
        meta=json.loads((folder/'timing.json').read_text('utf8'))
        first,second=meta['captions']
        assert first['text']=='Welcome to OpenStage.'
        assert abs(second['start']-first['end']-1)<.00001
        assert not doc.job.recording.matches(replace(doc.job,cues=()))
        with patch.object(st,'narration_dir',side_effect=AssertionError('Unexpected synthesis')):
            assert st.available_audio(doc.job)==folder
        b=root/'avatar-45-2'
        b.mkdir()
        (b/'input.osavatar').write_bytes((out/'source.osavatar').read_bytes())
        other=tk.Toplevel(w)
        other.withdraw()
        again=avatar20.Window(other)
        bridge32.attach(again,b)
        assert again.current_job().cues==job.cues
        assert again.current_job().script()==job.script()
        assert again.current_job().recording.matches(again.current_job())
        print('PASS original text, altered pronunciation, pause, WebM, editable source and saved audio.')
    finally:w.destroy()

if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=Path(sys.argv[1]).resolve()) as d:
        os.environ['OPENSTAGE_AVATAR_DATA']=d
        run(Path(d))

