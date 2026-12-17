# SPDX-License-Identifier: Apache-2.0
import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import studio20 as studio,portraits24,photos38,projects27
from test_preview24 import MARKS

class Photos(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name)
        self.enterContext(patch.object(studio,'PERSONAL',base/'Presenters'))
        self.enterContext(patch.object(studio,'CACHE',base/'Cache'))
        self.enterContext(patch.dict(studio.PRESENTERS))
        subject=portraits24.fit(Image.new('RGB',(1792,2688),(133,139,148)),MARKS)
        name,self.path=portraits24.save(studio.PERSONAL,'Local demo',subject,studio.PRESENTERS)
        studio.PRESENTERS[name]=('man',self.path)
        self.project=base/'editable.osavatar'
        projects27.save(self.project,studio.Job('Short introduction',name))

    def test_hide_restore(self):
        original=projects27.fingerprint('Local demo')
        photos38.toggle('Local demo',False,'')
        self.assertNotIn('Local demo',studio.PRESENTERS)
        self.assertEqual(photos38.names(True),['Local demo'])
        self.assertFalse(projects27.open_project(self.project).presenter_ok)
        photos38.toggle('Local demo',True,'')
        self.assertEqual(original,projects27.fingerprint('Local demo'))
        self.assertTrue(projects27.open_project(self.project).presenter_ok)

    def test_reject_unrelated_files(self):
        with self.assertRaises(ValueError):photos38.toggle('Local demo',False,'Local demo')
        with self.assertRaises(ValueError):photos38.toggle('Aisyah',False,'')
        (self.path/'unrelated.txt').write_text('keep')
        with self.assertRaises(ValueError):photos38.toggle('Local demo',False,'')
        self.assertEqual((self.path/'unrelated.txt').read_text(),'keep')

    def test_dialog(self):
        import avatar20,tkinter as tk
        w=tk.Tk()
        w.withdraw()
        self.addCleanup(w.destroy)
        app=avatar20.Window(w)
        app.presenter.set('')
        dialog=photos38.Photos(app)
        dialog.withdraw()
        self.assertEqual(dialog.current,'Local demo')
        dialog.change()
        self.assertFalse(dialog.entries)
        dialog.section.set('Hidden')
        self.assertEqual(dialog.current,'Local demo')
        dialog.change()
        self.assertIn('Local demo',app.choices['values'])
        dialog.destroy()
