# SPDX-License-Identifier: Apache-2.0
"""Run after prepare_v3. The reference test also needs align_reading outputs."""
import unittest, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
import timing05, fit05

class TestPreview(unittest.TestCase):
    def check_track(self,who,matched,source):
        old=np.loadtxt(source)
        _,new,report=timing05.track(who,matched)
        self.assertEqual(old.shape,new.shape)
        self.assertTrue(np.isfinite(new).all())
        np.testing.assert_array_equal(old[:,6:11],new[:,6:11])
        seal=old[:,6]>.99
        self.assertTrue(seal.any())
        np.testing.assert_array_equal(old[seal,1],new[seal,1])
        self.assertGreater(report['accents'],0)
        for c in report['contacts']:
            self.assertIn(c['phone'],('v','f'))
            self.assertIn(c['updated']-c['previous'],range(1,5))
        return old,new,report

    def test_studio(self):
        self.check_track('man',False,'build/performance.txt')
        self.check_track('woman',False,'build/visual_speech/poses.txt')

    @unittest.skipUnless(all(Path('build/v3',a+'.wav').exists() for a in ('man','woman')),'prepare the two reference recordings first')
    def test_reference(self):
        old,new,report=self.check_track('man',True,'build/v3/man.txt')
        self.assertIn(dict(word='five',phone='v',previous=155,updated=157),report['contacts'])
        self.assertGreater(new[153,1],old[153,1]+5)
        self.check_track('woman',True,'build/v3/woman.txt')

    def test_blank_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'blank.png'
            Image.new('RGB',(640,800),'gray').save(path)
            with self.assertRaisesRegex(ValueError,'Eye match'):
                fit05.fit(path,td)
            self.assertFalse((Path(td)/'profile.txt').exists())

    def test_baseline_fit(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'baseline.png'
            Image.frombytes('RGB',(1200,1490),Path('build/actor.rgb').read_bytes()).save(path)
            fit05.fit(path,td)
            profile=np.loadtxt(Path(td)/'profile.txt')
            self.assertEqual(len(profile),47)
            self.assertTrue(np.isfinite(profile).all())
            np.testing.assert_allclose(profile[:4],[472,534,700,528],atol=12)
            self.assertAlmostEqual(profile[26],796,delta=3)
            self.assertAlmostEqual(profile[5],957,delta=24)

if __name__=='__main__':
    unittest.main()

