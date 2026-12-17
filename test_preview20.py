# SPDX-License-Identifier: Apache-2.0
import io,json,os,threading,time,tempfile,unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch
import numpy as np
import runner12,studio20 as studio
from compare_v8 import audio_hash

class Preview20(unittest.TestCase):
    def test_default_and_legacy_switches(self):
        args=['woman','input','output']
        self.assertEqual(runner12.arguments(args)['projection'],1.)
        self.assertEqual(runner12.arguments(args+['--delivery','expressive'])['projection'],1.)
        self.assertEqual(runner12.arguments(args+['--delivery','conversational'])['projection'],0.)
        self.assertEqual(runner12.arguments(args+['--projection','0.7'])['projection'],.7)
        with self.assertRaises(SystemExit),redirect_stderr(io.StringIO()):
            runner12.arguments(args+['--delivery','expressive','--projection','0.7'])

    def test_offline_sample(self):
        with patch('studio20.sp.Popen',side_effect=AssertionError('unexpected synthesis')):
            for voice,directory in [('Heart','listen'),('Michael','listen_b')]:
                job=studio.Job(studio.SAMPLE,voice=voice)
                self.assertEqual(job.style,'Expressive')
                src=studio.narration(job,lambda *args:None,threading.Event())
                self.assertEqual(src.name,directory)

    def test_cancel_and_guard_existing(self):
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)/'test.mp4'
            dest.write_bytes(b'keep')
            cancel=threading.Event()
            j=studio.Job('Test')
            with self.assertRaises(FileExistsError):studio.create(j,dest,None,cancel)
            cancel.set()
            with self.assertRaises(runner12.Cancelled):studio.create(j,dest,None,cancel)
            self.assertEqual(dest.read_bytes(),b'keep')

    def test_bad_scripts(self):
        for j in [studio.Job(' '),studio.Job('Test',speed=2)]:
            with self.assertRaises(ValueError):studio.narration(j,None,threading.Event())

    @unittest.skipUnless(Path('build/v19/long/manifest.json').is_file(),'requires development renders')
    def test_motion_and_reuse(self):
        from transfer15 import IDS
        n=0
        for name in ['long']+[f'portrait{i}' for i in IDS]:
            dest=Path('build/v19')/name
            prev=Path('build/v18')/name
            m=json.loads((dest/'manifest.json').read_text())
            self.assertEqual(m['spec']['delivery'],'expressive')
            self.assertEqual(m['spec']['projection'],1.)
            self.assertTrue(runner12.verified(dest,m['key']))
            audit=json.loads((dest/'contacts.json').read_text())
            self.assertFalse(audit['flags'] or audit['leaks'])
            n+=audit['checked']
            p,q=[np.loadtxt(d/'poses.txt') for d in (dest,prev)]
            np.testing.assert_array_equal(p[:,[0,4,5,6]],q[:,[0,4,5,6]])
            self.assertGreater((p[:,1]-q[:,1]).max(),3)
            self.assertEqual(audio_hash(dest/'speaker.mp4'),audio_hash(prev/'speaker.mp4'))
        self.assertEqual(n,206)
        for clip in ['Feedback','Portraits']:
            self.assertEqual(audio_hash(f'OpenStage_19_{clip}.mp4'),audio_hash(f'OpenStage_18_{clip}.mp4'))

    @unittest.skipUnless(Path('build/visual_speech/skin.rgb').is_file() and os.name=='nt','Windows development preview')
    def test_desktop(self):
        import avatar20 as ui
        root=ui.tk.Tk()
        root.withdraw()
        panel=ui.Window(root)
        self.addCleanup(root.destroy)
        root.update()
        self.assertEqual(panel.mode.get(),'Expressive')
        for name in studio.PRESENTERS:
            panel.presenter.set(name)
            self.assertEqual(panel.photo.width(),262)
        panel.presenter.set('Studio 01')
        panel.set_busy(True)
        self.assertEqual(panel.text['state'],'disabled')
        panel.stop_job()
        self.assertTrue(panel.cancel.is_set())
        panel.set_busy(False)
        with tempfile.TemporaryDirectory() as t,patch.object(studio,'CACHE',Path(t)),patch.object(panel,'open_last') as play,patch.object(ui.messagebox,'showerror') as error:
            panel.start(True)
            deadline=time.monotonic()+180
            while panel.busy and time.monotonic()<deadline:
                root.update()
                time.sleep(.05)
            self.assertFalse(panel.busy)
            self.assertFalse(error.called,error.call_args)
            self.assertTrue(panel.last.is_file())
            self.assertEqual(play.call_count,1)
            self.assertEqual(panel.bar['value'],100)
            meta=json.loads(next((Path(t)/'takes').glob('*/timing.json')).read_text())
            self.assertEqual(len(meta['captions']),1)
            self.assertEqual(meta['captions'][0]['text'],studio.SAMPLE.splitlines()[0])
            target=Path(t)/'complete.mp4'
            with patch.object(ui.filedialog,'asksaveasfilename',return_value=str(target)):
                panel.dir=Path(t)
                panel.start(False)
                while panel.busy and time.monotonic()<deadline:
                    root.update()
                    time.sleep(.05)
                self.assertFalse(panel.busy)
                self.assertFalse(error.called,error.call_args)
                self.assertTrue(target.is_file())
                self.assertEqual(panel.last,target)
                self.assertEqual(audio_hash(target),audio_hash('build/v9/listen/speaker.mp4'))
