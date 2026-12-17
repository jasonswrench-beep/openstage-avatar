# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch
import json, unittest, tkinter as tk
from zipfile import ZipFile
import avatar20, bridge32, projects27, returns40, studio20 as studio

class Returns(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(studio,'CACHE',self.root/'cache'))
        self.history=studio.CACHE/'recovery'/'Returns'
        self.session=self.root/'avatar-88-44'
        self.session.mkdir()
        self.source=self.root/'saved.osavatar'
        self.job=studio.Job('A new script.',studio.FIRST_HEAD,'Bella')
        self.alt='A presenter in a blue shirt.'
        self.revision=projects27.save(self.source,self.job,description=self.alt)
        self.enterContext(patch.object(avatar20.messagebox,'showerror',side_effect=AssertionError))
    def window(self):
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app=avatar20.Window(root)
        bridge32.attach(app,self.session)
        root.update()
        return app
    def remember(self):
        returns40.remember(self.history,self.source,self.revision)
        return returns40.recent(self.history)[0]
    def test_raw_caption_times_and_text(self):
        path=self.root/'clip.mp4'
        text='Caf'+chr(233)+' & tea'
        data=text.encode()
        path.write_bytes(bytes(2)+len(data).to_bytes(2,'big')+data+b'style')
        sample={'start':.305,'end':1.735,'text':text}
        packets=[dict(pos=0,size=2),dict(pos=2,size=len(data)+7,pts_time='0.305',duration_time='1.430')]
        with patch.object(studio.sp,'check_output',return_value=json.dumps({'packets':packets}).encode()):
            studio.verify_captions(path,[sample])
            for bad in [dict(text='Cafe'),dict(start=.306),dict(end=1.734)]:
                with self.assertRaises(ValueError):studio.verify_captions(path,[sample|bad])
            path.write_bytes(bytes(2)+b'xx')
            with self.assertRaises(ValueError):studio.verify_captions(path,[sample])

    def test_round_trip_and_empty_alt(self):
        self.assertEqual(projects27.open_project(self.source).description,self.alt)
        projects27.save(self.session/'input.osavatar',self.job,description=self.alt)
        (self.session/'description.txt').write_text('')
        self.assertEqual(self.window().description.get(),'')
        with self.assertRaises(ValueError):
            projects27.save(self.root/'x.osavatar',self.job,description='a'*32001)
    def test_checkpoint_and_restore(self):
        app=self.window()
        app.description.set(self.alt)
        app.text.replace('1.0','end','An interrupted edit.')
        app.save_checkpoint()
        self.assertEqual(projects27.open_project(app.recovery_file).description,self.alt)
        app2=self.window()
        with patch.object(avatar20.filedialog,'askopenfilename',return_value=str(app.recovery_file)):
            app2.recover_project()
        self.assertEqual(app2.description.get(),self.alt)
        self.assertEqual(app2.current_job().script(),'An interrupted edit.')
        self.assertTrue(app2.author_session)
    def test_retention(self):
        now=1800000000000000000
        with patch.object(returns40.time,'time_ns',return_value=now) as clock:
            for n in range(7):
                clock.return_value=now+n
                self.remember()
            entries=returns40.recent(self.history)
            self.assertEqual([e.stamp-now for e in entries],[6,5,4,3,2])
            unrelated=self.history/'Personal.osavatar'
            unrelated.write_bytes(b'keep')
            entries[0].path.write_bytes(b'changed')
            with self.assertRaises(ValueError):entries[0].remove()
            self.assertEqual(returns40.recent(self.history,now+returns40.WEEK+10),[])
            self.assertEqual(unrelated.read_bytes(),b'keep')
            self.assertEqual(entries[0].path.read_bytes(),b'changed')
    def test_browse_and_open(self):
        app=self.window()
        item=self.remember()
        self.assertEqual(item.summary()['description'],self.alt)
        dialog=returns40.browse(app)
        dialog.update()
        table=next(c for c in dialog.winfo_children() if isinstance(c,returns40.ttk.Treeview))
        self.assertEqual(len(table.get_children()),1)
        self.assertEqual(table.item(table.selection()[0])['values'][2],'Bella')
        self.assertTrue(returns40.restore(app,item))
        self.assertEqual(app.current_job().script(),self.job.script())
        self.assertEqual(app.description.get(),self.alt)
        self.assertEqual(app.voice.get(),'Bella')
        self.assertIsNone(app.project_file)
        self.assertNotEqual(app.saved_state,app.project_state())
        self.assertEqual(app.author_session,self.session)
        item.remove()
        self.assertTrue(self.source.exists())
        self.assertEqual(returns40.recent(self.history),[])
    def test_author_import_is_a_copy(self):
        app=self.window()
        app.open_project(self.source)
        self.assertIsNone(app.project_file)
        self.assertEqual(app.description.get(),self.alt)
        app.description.set('A newer description')
        copy=self.root/'copy.osavatar'
        with patch.object(avatar20.filedialog,'asksaveasfilename',return_value=str(copy)):
            self.assertTrue(app.save_project())
        self.assertEqual(projects27.open_project(self.source).description,self.alt)
        self.assertEqual(projects27.open_project(copy).description,'A newer description')
    def test_cancel_keeps_current_edits(self):
        app=self.window()
        app.text.replace('1.0','end','My notes')
        with patch.object(app,'can_leave',return_value=False):
            self.assertFalse(returns40.restore(app,self.remember()))
        self.assertEqual(app.current_job().script(),'My notes')
    def test_opt_out_persists(self):
        app=self.window()
        app.project_menu.invoke('Keep drafts and recent returns locally')
        self.assertFalse(app.recovery_enabled.get())
        second=self.window()
        self.assertFalse(second.recovery_enabled.get())
        second.project_menu.invoke('Keep drafts and recent returns locally')
        self.assertTrue(self.window().recovery_enabled.get())
    def test_return_survives_host_cleanup(self):
        self.render(self.history)
        result=self.session/'result'
        self.assertTrue((result/'clip.mp4').exists())
        archive=returns40.recent(self.history)[0]
        (result/'source.osavatar').unlink()
        restored=projects27.open_project(archive.path)
        self.assertEqual(restored.description,self.alt)
        self.assertEqual(restored.job.script(),studio.Job(studio.SAMPLE).script())
        self.assertIsNotNone(restored.job.recording)
        import recovery66,zipfile
        self.assertFalse(zipfile.is_zipfile(archive.path))
        with ZipFile(recovery66.reader(archive.path)) as z:self.assertNotIn('clip.mp4',z.namelist())
    def render(self,folder):
        # Use the installed sample recording. No synthesis or media export is needed.
        job=studio.Job(studio.SAMPLE,studio.FIRST_HEAD)
        audio=studio.available_audio(job)
        if audio is None:self.skipTest('No matching sample audio')
        def create(job,out,*args):
            out.write_bytes(b'demo')
            return audio
        with patch.object(studio,'create',side_effect=create):
            return bridge32.render(self.session,job,None,Event(),self.alt,history=folder)
    def test_optional_history(self):
        self.assertIsNone(self.render(None))
        self.assertFalse(self.history.exists())
    def test_full_history_disk_does_not_block_author(self):
        with patch.object(returns40,'remember',side_effect=OSError('No space')):
            self.assertIn('No space',self.render(self.history))
        self.assertTrue((self.session/'result'/'source.osavatar').exists())

if __name__=='__main__':unittest.main()
