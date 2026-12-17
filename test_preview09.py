# SPDX-License-Identifier: Apache-2.0
"""Timing, camera, export and motion regression checks."""
import json, unittest, subprocess as sp
from pathlib import Path
import numpy as np
import motion, acting08, fit08, timing05, present09
from PIL import Image
from compare_v8 import audio_hash

class Preview09(unittest.TestCase):
    def test_pauses(self):
        p=np.zeros((180,18))
        p[10:70,1]=8
        p[95:166,1]=8
        x,events=acting08.phrasing(p)
        self.assertEqual(len(events),1)
        self.assertTrue(events[0]['blink'])
        self.assertTrue(np.max(abs(x[:,16]))<=3.6)
        np.testing.assert_equal(p[:,:7],x[:,:7])
        np.testing.assert_equal(x,acting08.phrasing(p)[0])

    def test_still(self):
        p=np.zeros((90,18))
        x,events=acting08.phrasing(p)
        self.assertFalse(events)
        np.testing.assert_equal(x,p)

    def test_punctuation_and_seals(self):
        for name in ('listen','listen_b'):
            path=Path('build/v9')/name
            meta=json.loads((path/'timing.json').read_text())
            self.assertTrue(any(ph['ph']=='\u201c' for ph in meta['phonemes']))
            _,p,report=present09.controls(path/'voice.wav',meta)
            self.assertEqual(len(p),int(np.ceil(meta['duration']*30)))
            self.assertTrue(np.isfinite(p).all())
            self.assertGreater(np.sum(p[:,6]>.99),3)
            self.assertLess(np.max(p[p[:,6]>.99,1]),.3)
            self.assertEqual(len(meta['captions']),5)
            self.assertGreater(len(report['phonetic_contacts']),10)

    def test_preserve_articulation(self):
        for actor in ('man','woman'):
            for matched in (True,False):
                if matched and not Path('build/v3',actor+'.wav').exists():continue
                _,old,_=timing05.track(actor,matched)
                _,new,r=acting08.track(actor,matched)
                self.assertTrue(r['pauses'])
                np.testing.assert_array_equal(old[:,:7],new[:,:7])
                self.assertTrue(np.max(abs(new[:,16]))<=3.6)

    def test_blank_rejected(self):
        with self.assertRaises(ValueError):
            fit08.framing(Image.new('RGB',(1200,1490),'gray'))

    def test_close_crops(self):
        for i in range(4):
            info=json.loads(Path('build/v8',f'close{i}','fit.json').read_text())
            w,h,x,y=info['crop']
            self.assertGreaterEqual(w,520)
            self.assertLess(y,min(info['eyes'][1],info['eyes'][3])-80)
            self.assertGreater(y+h,info['chin']+35)
            self.assertLess(abs(w/h-960/1192),.005)
            self.assertTrue(0<=x<x+w<=1200 and 0<=y<y+h<=1490)

    def test_fitted_shirt_margin(self):
        f=Path('build/v9/listen_b/portrait/fit.json')
        w,h,x,y=json.loads(f.read_text())['crop']
        self.assertLessEqual(y+h,1250)
        self.assertGreaterEqual(y,24)
        self.assertGreaterEqual(x,24)
        self.assertGreaterEqual(x+w,940)

    def test_lesson_exports(self):
        for name,suffix in [('listen',''),('listen_b','_Alternate')]:
            f=Path(f'OpenStage_09_Listening{suffix}.mp4')
            if not f.exists():self.skipTest('render both lessons first')
            src=Path('build/v9')/name
            self.assertEqual(audio_hash(f),audio_hash(src/'speaker.mp4'))
            txt=sp.check_output(['ffmpeg','-v','error','-xerror','-i',f,'-map','0:s','-f','srt','-']).decode()
            for line in Path('Listening.txt').read_text(encoding='utf-8-sig').splitlines():
                self.assertIn(line,txt)
            sp.run(['ffmpeg','-v','error','-xerror','-i',f,'-f','null','-'],check=True)

if __name__=='__main__':unittest.main()


