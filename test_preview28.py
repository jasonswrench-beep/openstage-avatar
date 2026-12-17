# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from threading import Event
import os,unittest,json
import studio20 as studio, projects27, project_ui27, avatar20, lesson_editor26, lessons26
from compare_v8 import audio_hash
from runner12 import digest

@unittest.skipUnless(os.name=='nt','local Windows app')
class Recovery(unittest.TestCase):
    def setUp(self):
        self.base=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(studio,'CACHE',self.base/'cache'))
        self.enterContext(patch.object(project_ui27.messagebox,'showerror',side_effect=AssertionError))
        self.project=self.base/'named.osavatar'

    def app(self):
        root=avatar20.tk.Tk()
        root.withdraw()
        app=avatar20.Window(root)
        root.update()
        self.addCleanup(lambda:root.destroy() if not getattr(app,'destroyed',False) else None)
        return app

    def checkpoint(self,w):
        with patch.object(w.w,'state',return_value='normal'):
            w.checkpoint()
        return w.recovery_file

    def test_interrupted_edit_and_restore(self):
        app=self.app()
        app.text.replace('1.0','end','What do you think?\nPause to listen.')
        with patch.object(project_ui27.filedialog,'asksaveasfilename',return_value=str(self.project)):
            self.assertTrue(app.save_project())
        original=digest(self.project)
        app.text.insert('end','\nFollow up.')
        app.w.update()
        self.assertIsNotNone(app.recovery_timer)
        captions=lessons26.lines(app.current_job().text)
        editor=lesson_editor26.Editor(app,captions,avatar20.portrait('Studio 01'))
        editor.win.withdraw()
        editor.title.set('A new, unsaved headline')
        editor.render()
        first=self.checkpoint(app)
        self.assertTrue(first.is_file())
        editor.section.set('Updated section')
        editor.render()
        self.assertEqual(self.checkpoint(app),first)
        self.assertEqual(len(list(app.recovery_dir.glob('*.osavatar'))),1)
        app.w.destroy()
        app.destroyed=True
        self.assertEqual(original,digest(self.project))
        restored=self.app()
        with patch.object(project_ui27.filedialog,'askopenfilename',return_value=str(first)):
            restored.recover_project()
        self.assertIsNone(restored.project_file)
        self.assertIn('Follow up.',restored.current_job().text)
        card=restored.current_cards(captions)['cards'][0]
        self.assertEqual(card['title'],'A new, unsaved headline')
        self.assertEqual(card['section'],'Updated section')
        self.assertTrue(first.exists())
        out=self.base/'recovered.osavatar'
        with patch.object(project_ui27.filedialog,'asksaveasfilename',return_value=str(out)):
            self.assertTrue(restored.save_project())
        self.assertEqual(projects27.open_project(out).deck['cards'][0],card)
        self.assertEqual(original,digest(self.project))

    def test_cleanup_and_disable(self):
        app=self.app()
        app.voice.set('Michael')
        path=self.checkpoint(app)
        self.assertTrue(path.exists())
        app.voice.set('Heart')
        self.assertFalse(path.exists())
        app.recovery_enabled.set(False)
        app.voice.set('Michael')
        self.assertIsNone(self.checkpoint(app))
        app.recovery_enabled.set(True)
        path=self.checkpoint(app)
        with patch.object(project_ui27.filedialog,'asksaveasfilename',return_value=str(self.project)):
            self.assertTrue(app.save_project())
        self.assertFalse(path.exists())
        self.assertTrue(self.project.exists())

    def test_never_delete_an_external_change(self):
        app=self.app()
        app.voice.set('Michael')
        path=self.checkpoint(app)
        path.write_bytes(b'new owner')
        app.clear_checkpoint()
        self.assertEqual(path.read_bytes(),b'new owner')

    def test_close_with_busy_job(self):
        app=self.app()
        app.text.insert('end','+')
        app.set_busy(True)
        app.close()
        self.assertTrue(app.cancel.is_set())
        app.events.put(('cancelled',None,None))
        app.w.after_cancel(app.timer)
        with patch.object(project_ui27.messagebox,'askyesnocancel',return_value=None):
            app.pump()
        self.assertFalse(app.closing or app.busy)
        self.assertTrue(app.current_job().text.endswith('+'))

    @unittest.skipUnless(Path('OpenStage_27_Listening.osavatar').exists() and 'Studio 09' in studio.PRESENTERS,
                         'local Studio 09 sample')
    def test_full_render_after_reopen(self):
        sample=projects27.open_project('OpenStage_27_Listening.osavatar')
        self.assertTrue(sample.presenter_ok)
        self.assertEqual(sample.job.presenter,'Studio 09')
        self.assertEqual(sample.job.style,'Expressive')
        target=self.base/'reopened.mp4'
        with patch.object(studio,'narration_dir',side_effect=AssertionError('did not use project audio')):
            src=studio.create(sample.job,target,lambda *args:None,Event(),sample.deck)
        self.assertEqual(audio_hash(target),audio_hash('OpenStage_26_Listening.mp4'))
        self.assertEqual(digest(src/'timing.json'),sample.job.recording.hashes[1])
        self.assertEqual(json.loads((src/'contacts.json').read_text())['flags'],[])

if __name__=='__main__':unittest.main()
