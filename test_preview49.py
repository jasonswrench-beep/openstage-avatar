# SPDX-License-Identifier: Apache-2.0
import os,tempfile,time,unittest,json,shutil
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
import drafts49 as drafts,projects27,scripts48 as scripts,studio20 as studio

@unittest.skipUnless(os.name=='nt','Local Windows recovery')
class Recovery(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(studio,'CACHE',self.root/'cache'))
        self.folder=studio.CACHE/'recovery'
        self.session=self.root/'avatar-49-7'
        self.session.mkdir()
        self.project='c'*64
        self.key=self.session/'project.key'
        self.key.write_text(self.project)
        self.metadata=self.session/'scripts.json'
        self.items=[dict(number=i+1,title='Slide',src='avatar-12-9.mp4',description='Example',
                         identity=f'video-{i}',selected=i==0) for i in range(3)]
        self.metadata.write_text(json.dumps(self.items))
        job=studio.Job('This is the original.',presenter=studio.FIRST_HEAD)
        projects27.save(self.session/'input-0.osavatar',job)
        for i in (1,2):shutil.copyfile(self.session/'input-0.osavatar',self.session/f'input-{i}.osavatar')
        self.rows=scripts.load(self.session)
    def start(self,project=None):
        draft=drafts.Draft(self.folder,project or self.project)
        self.addCleanup(draft.close)
        return draft,draft.open(self.rows)
    def window(self):
        w=tk.Tk()
        w.withdraw()
        self.addCleanup(self.cleanup_window,w)
        return scripts.Editor(w,self.session)
    def cleanup_window(self,w):
        try:w.destroy()
        except tk.TclError:pass

    def test_crash_reorder_and_restore(self):
        app=self.window()
        app.pick(2)
        app.text.replace('1.0','end','Unfinished script.')
        app.w.update()
        self.assertIsNotNone(app.pending)
        app.w.after(900,app.w.quit)
        app.w.mainloop()
        path=app.draft.path
        self.assertNotIn(b'Unfinished script.',path.read_bytes())
        app.w.destroy()   # No close handler, like an interruption
        self.metadata.write_text(json.dumps(self.items[::-1]))
        with patch.object(scripts.messagebox,'askyesnocancel',return_value=True):
            app=self.window()
            app.w.update()
        self.assertEqual(app.index,0)
        self.assertEqual(app.rows[0].text,'Unfinished script.')
        self.assertFalse(app.rows[2].changed)
        self.assertTrue(app.only.get())
        app.revert()
        app.w.update()
        app.close()
        self.assertFalse(path.exists())

    def test_separate_project_source_and_account_protection(self):
        draft,_=self.start()
        self.rows[0].text='Private narration'
        draft.flush(self.rows)
        raw=draft.path.read_bytes()
        draft.close()
        with self.assertRaises(OSError):drafts.protect(raw,'d'*64,read=True)
        other,saved=self.start('d'*64)
        self.assertFalse(saved)
        self.items[0]['src']='avatar-12-11.mp4'
        self.metadata.write_text(json.dumps(self.items))
        self.rows=scripts.load(self.session)
        recovered,saved=self.start()
        self.assertFalse(saved)
        self.assertEqual(len(recovered.unmatched),1)

    def test_second_writer_cannot_overwrite(self):
        owner,_=self.start()
        with self.assertRaises(OSError):self.start()
        self.rows[0].text='First draft.'
        owner.flush(self.rows)
        with patch.object(drafts.os,'replace',side_effect=OSError('No space')):
            self.rows[0].text='Second draft.'
            with self.assertRaises(OSError):owner.flush(self.rows)
        owner.close()
        _,saved=self.start()
        self.assertEqual(saved[self.rows[0].key],'First draft.')

    def test_off_flag_and_old_companion(self):
        self.folder.mkdir(parents=True,exist_ok=True)
        flag=self.folder/'author-recovery-off'
        flag.touch()
        app=self.window()
        self.assertIsNone(app.draft)
        self.assertFalse((self.folder/'Scripts').exists())
        app.w.destroy()
        flag.unlink()
        self.key.unlink()
        app=self.window()
        self.assertIsNone(app.draft)

    def test_expire_and_reject_tampering(self):
        draft,_=self.start()
        self.rows[0].text='Draft.'
        draft.flush(self.rows)
        draft.close()
        draft.path.write_bytes(b'corrupted')
        with self.assertRaises(OSError):self.start()
        then=time.time()-drafts.WEEK-60
        os.utime(draft.path,(then,then))
        _,saved=self.start()
        self.assertFalse(saved)
        self.assertFalse(draft.path.exists())

    def test_keep_and_discard(self):
        app=self.window()
        app.text.replace('1.0','end','Keep these words.')
        app.w.update()
        path=app.draft.path
        with patch.object(scripts.messagebox,'askyesnocancel',return_value=True):
            app.close()
        self.assertTrue(path.is_file())
        with patch.object(scripts.messagebox,'askyesnocancel',return_value=False):
            app=self.window()
            app.w.update()
        self.assertFalse(path.exists())
        self.assertFalse(any(r.changed for r in app.rows))
