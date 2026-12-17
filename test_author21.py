# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import os,json,threading,time,tempfile,unittest
from unittest.mock import patch
import author21,studio20 as studio,runner12

ARCHIVE=Path(os.environ.get('OPENSTAGE_TRIAL',r'D:\Documents\OpenStage-presenter-trial'))/'e2e/minimal.osproj/.cache/narration'

class Author21(unittest.TestCase):
    def setUp(self):
        self.data=dict(exactTimings=True,duration=1.,cues=[dict(start=0.,end=1.,text='Hi.')],
                       words=[dict(start=.1,end=.7,text='Hi',phonemes='hI',times=[[.1,.3],[.3,.7]])])
    def test_times(self):
        m=author21.convert(self.data,1.)
        self.assertEqual([q['ph'] for q in m['phonemes']],['h','I'])
        self.assertEqual(m['phonemes'][1]['start'],.3)
        self.assertEqual(m['captions'][0]['text'],'Hi.')

    def test_missing_times(self):
        self.data['words'][0].pop('times')
        with self.assertRaisesRegex(ValueError,'individual sound'):author21.convert(self.data,1.)
    def test_estimates_refused(self):
        self.data['exactTimings']=False
        with self.assertRaises(ValueError):author21.convert(self.data,1.)

    def test_mismatched_time(self):
        with self.assertRaises(ValueError):author21.convert(self.data,2.)
        self.data['words'][0]['times'][0][0]=.77
        with self.assertRaises(ValueError):author21.convert(self.data,1.)

    @unittest.skipUnless(ARCHIVE.is_dir() and Path('build/v18/face11/skin.rgb').exists(),'requires the trial project and prepared portraits')
    def test_author_to_mp4(self):
        import avatar20 as ui
        src=next(ARCHIVE.glob('017925c3*.wav'))
        pair=[src,src.with_suffix('.json')]
        initial=[runner12.digest(f) for f in pair]
        root=ui.tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        w=ui.Window(root)
        with tempfile.TemporaryDirectory() as t,patch.object(ui.filedialog,'askopenfilename',return_value=str(src)),patch.object(ui.messagebox,'showerror') as error:
            dest=Path(t)/'output.mp4'
            w.dir=dest.parent
            w.presenter.set('Studio 03')
            w.load_author()
            root.update()
            self.assertFalse(error.called,error.call_args)
            self.assertEqual(w.text['state'],'disabled')
            self.assertEqual(w.preview['state'],'disabled')
            self.assertIn('Not quite.',w.text.get('1.0','end'))
            with patch.object(ui.filedialog,'asksaveasfilename',return_value=str(dest)):
                w.start(False)
                deadline=time.monotonic()+90
                while w.busy and time.monotonic()<deadline:root.update();time.sleep(.05)
            self.assertFalse(w.busy)
            self.assertFalse(error.called,error.call_args)
            self.assertTrue(dest.is_file())
            self.assertEqual(w.last,dest)
            self.assertEqual(w.text['state'],'disabled')
            w.load_author()
            self.assertEqual(w.text.get('1.0','end-1c'),studio.SAMPLE)
            self.assertEqual(w.text['state'],'normal')
            self.assertEqual([runner12.digest(f) for f in pair],initial)
