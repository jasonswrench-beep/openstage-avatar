# SPDX-License-Identifier: Apache-2.0
import json,unittest,tempfile
from pathlib import Path
import numpy as np
import bench,motion

class TestBench(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.src=bench.sources(bench.ARCHIVE)
    def run_case(self,k,fps,lead=.04,still=False):
        return motion.plan(self.src[k+'_wav'],json.loads(self.src[k+'_json'].read_text(encoding='utf8')),fps,lead,still)
    def test_manifest(self):
        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaises(ValueError):bench.sources(Path(empty))
    def test_audio_clock(self):
        for k,n in [('A',168),('B',246)]:
            for fps in [25,30,50,60]:
                p,c,d=self.run_case(k,fps)
                self.assertTrue(0<=len(p)/fps-d<1/fps)
                if fps==25:self.assertEqual(len(p),n)
                self.assertLessEqual(max(abs(e['lead_adjusted_ms']) for e in c),500/fps+.05)
                self.assertTrue(np.isfinite(p).all())
    def test_mouth(self):
        for k in 'AB':
            p,c,_=self.run_case(k,25)
            self.assertEqual(sum(x['phone'] in 'bmp' for x in c),7)
            self.assertTrue(all(x['gap_px']<.01 for x in c if x['phone'] in 'bmp'))
            self.assertTrue(all(x['bite']>.93 for x in c if x['phone'] in 'fv'))
            self.assertLess(np.max(p[[0,-1],1]),.10)
    def test_of_them(self):
        p,c,d=self.run_case('A',25)
        self.assertGreater(p[146,4],.97)
        self.assertGreater(p[147,5],.8)
        self.assertLess(abs(p[147,1]-p[146,1]),4.5)
    def test_lead_and_no_idle(self):
        p=self.run_case('A',25)[0]
        q=self.run_case('A',25,0,True)[0]
        np.testing.assert_allclose(q[:,7:],0)
        np.testing.assert_allclose(p[:-1,:7],q[1:,:7],atol=1e-6)
    def test_voiced_stress_and_seals(self):
        p, contacts, _ = self.run_case('B', 50)
        # The stress marker on "draft" occupies 200 ms of voiced audio.
        vowel = p[283:293]
        self.assertGreater(vowel[:, 0].min(), 12.)
        self.assertGreater(vowel[:, 1].min(), 12.)
        seals = [e['frame'] for e in contacts if e['phone'] in 'mpb']
        self.assertGreater(p[seals, 0].min(), 1.)
        np.testing.assert_allclose(p[seals, 1], 0., atol=.01)

    def test_face_phrasing(self):
        p, _, _ = self.run_case('B', 50)
        self.assertEqual(p.shape[1], len(motion.KEYS))
        # Expression spans the opening in "Five" and closure in "people".
        span = p[179:201]
        self.assertGreater(np.ptp(span[:, 1]), 20.)
        self.assertGreater(span[:, motion.KEYS.index('brow')].min(), 5.)
        self.assertGreater(span[:, motion.KEYS.index('cheeks')].min(), .35)
        blink = p[:, motion.KEYS.index('blink')]
        self.assertGreater(blink[155:166].max(), .95)
        self.assertGreater(blink[313:325].max(), .95)
        self.assertLess(blink[179:201].max(), .01)
        # Gesture timing is independent of delivery frame rate.
        slow = self.run_case('B', 25)[0]
        np.testing.assert_allclose(slow[:, 8:], (p[::2, 8:]+p[1::2, 8:])/2, atol=.05)


    def test_bad_timing(self):
        for wrong in [dict(duration=3),dict(duration=6.7,phonemes=[dict(start=.3,end=.1,ph='m')]),
                      dict(duration=6.7,phonemes=[dict(start=.1,end=.3,ph='?')])]:
            with self.assertRaises(ValueError):motion.plan(self.src['A_wav'],wrong,25)

if __name__=='__main__':unittest.main()
