# SPDX-License-Identifier: Apache-2.0
import io,json,shutil,subprocess as sp,sys,tempfile,unittest
from pathlib import Path
from contextlib import redirect_stdout
from unittest.mock import patch
import numpy as np
import delivery11,lesson13,runner12
from compare_v8 import audio_hash
from present09 import controls

SRC=Path('build/v9/listen')
LONG=Path('build/v12/feedback')
OUT=Path('build/v15')
def read(f):return json.loads(f.read_text(encoding='utf8'))
class Preview15(unittest.TestCase):
    def test_script_and_tap(self):
        m,n=runner12.validate(LONG)
        self.assertIn('T',[q['ph'] for q in m['phonemes']])
        p,r=delivery11.performance(LONG/'voice.wav',m)
        self.assertEqual(p.shape,((n+799)//800,18))
        self.assertTrue(np.isfinite(p).all())
        self.assertLess(r['candidate']['mean_acceleration'],r['baseline']['mean_acceleration'])
        self.assertTrue(any(q['question'] for q in r['expression']))

    def test_cues_preserve_jaw_and_closures(self):
        for root in (SRC,SRC.with_name('listen_b')):
            m,n=runner12.validate(root)
            _,old,_=controls(root/'voice.wav',m)
            p,r=delivery11.performance(root/'voice.wav',m)
            still,_=delivery11.performance(root/'voice.wav',m,0)
            np.testing.assert_array_equal(old[:,[0,6]],p[:,[0,6]])
            np.testing.assert_array_equal(p[:,:7],still[:,:7])
            self.assertGreater(abs(p[:,11]-still[:,11]).max(),1.)
            self.assertEqual(np.max(p[p[:,6]>=.99,1]),0)
            self.assertLess(r['candidate']['peak_step'],r['baseline']['peak_step'])

    def test_competing_b_f(self):
        m=dict(phonemes=[],captions=[])
        old=np.zeros((7,18))
        old[3,:7]=[5.,0.,0.,.12,.4066,.0,1.]
        old[5,:7]=[6.,4.2,0.,3.7,1.,0.,0.]
        with patch('delivery11.controls',return_value=(None,old,{'phonetic_contacts':[]})):
            p,_=delivery11.performance(None,m)
        self.assertEqual(p[3,4],0)
        self.assertEqual(p[5,4],1)
        np.testing.assert_array_equal(old[:,0],p[:,0])

    def test_surface_audit_fails_open_seal(self):
        m=dict(phonemes=[dict(start=.1,end=.15,ph='b',word='before')])
        p=np.zeros((6,18));p[2,6]=1
        v=np.zeros((6,5),int);v[:,0]=np.arange(6);v[2,3]=20
        r=delivery11.audit(m,p,v)
        self.assertEqual(r['leaks'],[2])
        self.assertEqual(len(r['flags']),1)
        v[2,3]=0
        self.assertFalse(delivery11.audit(m,p,v)['flags'])
        with self.assertRaises(ValueError):delivery11.audit(m,p,v[:-1])

    def test_bad_caption_clock(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            shutil.copyfile(SRC/'voice.wav',d/'voice.wav')
            meta=read(SRC/'timing.json')
            meta['captions'][1]['start']=0.
            runner12.write(d/'timing.json',meta)
            with self.assertRaisesRegex(ValueError,'overlapping'):runner12.validate(d)

    def test_card_timeline(self):
        deck=read(Path('Feedback.json'));m,n=runner12.validate(LONG)
        marks=lesson13.starts(deck,m['captions'])
        self.assertEqual(marks,[0,369,572,727,922,1146,1334,1587,1824])
        for i in range(len(marks)):self.assertEqual(lesson13.page(deck,i).size,(1040,1080))
        deck['cards'][1]['line']=1
        with self.assertRaises(ValueError):lesson13.starts(deck,m['captions'])

    def test_text_overflow(self):
        deck=read(Path('Feedback.json'))
        deck['cards'][0]['title']='X'*500
        with self.assertRaises(ValueError):lesson13.page(deck,0)

    def test_cancel_before_start(self):
        with tempfile.TemporaryDirectory() as t,redirect_stdout(io.StringIO()) as out:
            d=Path(t)
            with self.assertRaises(runner12.Cancelled):
                runner12.run('woman',SRC,d/'job',cancel=d)
            self.assertEqual(list(d.iterdir()),[])
            self.assertEqual(json.loads(out.getvalue().splitlines()[-1])['event'],'cancelled')

    @unittest.skipUnless(Path('build/visual_speech/skin.rgb').exists(),'prepare portraits first')
    def test_cancel_during_render_then_retry(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            args=[sys.executable,'runner12.py','woman',str(SRC),str(d/'job'),'--cancel',str(d/'cancel')]
            with sp.Popen(args,stdout=sp.PIPE,stderr=sp.DEVNULL,text=True) as proc:
                events=[]
                for line in proc.stdout:
                    event=json.loads(line)
                    events.append(event['event'])
                    if event['event']=='rendering' and event['frames']>0:
                        (d/'cancel').touch()
                self.assertEqual(proc.wait(),130)
                self.assertEqual(events[-1],'cancelled')
            self.assertEqual(list(d.iterdir()),[d/'cancel'])
            (d/'cancel').unlink()
            with redirect_stdout(io.StringIO()) as log:
                runner12.run('woman',SRC,d/'job')
                runner12.run('woman',SRC,d/'job')
                self.assertEqual(json.loads(log.getvalue().splitlines()[-1])['event'],'cached')
                backup=runner12.digest(d/'job/speaker.mp4')
                with self.assertRaises(FileExistsError):runner12.run('woman',SRC,d/'job',intensity=0.)
                self.assertEqual(backup,runner12.digest(d/'job/speaker.mp4'))
                (d/'job/speaker.srt').write_text('damaged')
                with self.assertRaises(FileExistsError):runner12.run('woman',SRC,d/'job')

    @unittest.skipUnless((OUT/'long').exists(),'render the long take first')
    def test_renders(self):
        for name in ['long','listen','listen_b','man','woman']:
            d=OUT/name
            r=read(d/'contacts.json')
            self.assertFalse(r['leaks'])
            self.assertFalse(r['flags'])
            self.assertGreater(r['checked'],15)
            self.assertGreater(r['seal_frames'],10)
            if name in ('listen','listen_b'):
                self.assertEqual(audio_hash(d/'speaker.mp4'),audio_hash(SRC.with_name(name)/'speaker.mp4'))
