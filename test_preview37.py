# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
from tempfile import TemporaryDirectory
import threading,unittest,sys,subprocess,os,json
from unittest.mock import patch
import studio20 as studio,queue37,runner12,voices34,runtime34,audition35

class WindowsPreview(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)

    def test_wait_cancel_and_release(self):
        stop=threading.Event()
        calls=[]
        def notify(text,n):
            calls.append(text)
            stop.set()
        with queue37.slot(self.base,None,stop):
            with self.assertRaises(runner12.Cancelled),queue37.slot(self.base,notify,stop):
                self.fail('The second render entered an occupied slot')
        self.assertEqual(len(calls),1)
        stop.clear()
        with queue37.slot(self.base,None,stop):pass

    def test_process_crash_releases_slot(self):
        command="import os,sys,queue37,threading;from pathlib import Path;lock=queue37.slot(Path(sys.argv[1]),None,threading.Event());lock.__enter__();os._exit(7)"
        self.assertEqual(subprocess.run([sys.executable,'-c',command,self.base],timeout=30).returncode,7)
        with (self.base/'render.lock').open('a+b') as lock:self.assertTrue(queue37.acquire(lock))

    def test_replacement_rollback(self):
        path=self.base/'current'
        path.mkdir()
        (path/'data').write_text('old')
        with self.assertRaises(OSError):queue37.commit(self.base/'absent',path)
        self.assertEqual((path/'data').read_text(),'old')
        new=self.base/'fresh'
        new.mkdir()
        (new/'data').write_text('new')
        queue37.commit(new,path)
        self.assertEqual((path/'data').read_text(),'new')
        self.assertEqual((next(self.base.glob('damaged-*'))/'data').read_text(),'old')

    def test_missing_or_changed_components(self):
        with self.assertRaises(ValueError):voices34.snapshot(self.base)
        for name in ['../escape','af_other','af_heart/../foo','']:
            with self.assertRaises(ValueError):voices34.voice_file(self.base,name)
        f=self.base/'test.exe'
        f.write_bytes(b'test')
        expected=runner12.digest(f)
        self.assertEqual(runtime34.verified(f,expected),f)
        f.write_bytes(b'changed')
        with self.assertRaises(RuntimeError):runtime34.verified(f,expected)

    def test_samples(self):
        self.assertEqual(len(audition35.choices('US','')),20)
        self.assertEqual(len(audition35.choices('UK','')),8)
        self.assertEqual(audition35.choices('All','GEORGE'),['George (UK)'])
        for name in studio.VOICES:
            self.assertTrue(1<audition35.sample(name)[1]<10)

    def test_bad_cached_recording(self):
        with patch.object(studio,'CACHE',self.base):
            job=studio.Job('New text to test a missing audio file')
            folder=studio.narration_dir(job)
            folder.mkdir(parents=True)
            (folder/'hashes.json').write_text('{')
            self.assertIsNone(studio.available_audio(job))
            self.assertTrue(folder.exists())

    @unittest.skipUnless('Aisyah' in studio.PRESENTERS,'requires the named stock pack')
    def test_preloaded_text_and_alt(self):
        import tkinter as tk
        import avatar20,bridge32
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app=avatar20.Window(root)
        d=self.base/'avatar-24-17'
        d.mkdir()
        (d/'seed.txt').write_text('Initial words')
        (d/'description.txt').write_text('First description')
        bridge32.attach(app,d)
        self.assertEqual(app.current_job().text,'Initial words')
        self.assertEqual(app.description.get(),'First description')
        self.assertEqual(app.saved_state,app.project_state())
        app.description.set('Revised description')
        self.assertNotEqual(app.saved_state,app.project_state())
