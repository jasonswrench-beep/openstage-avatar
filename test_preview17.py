# SPDX-License-Identifier: Apache-2.0
import json,unittest
from pathlib import Path
import numpy as np
import delivery11,expressive16,runner12
from test_preview15 import LONG,SRC

class Preview17(unittest.TestCase):
    def test_modes(self):
        for src in (LONG,SRC,SRC.with_name('listen_b')):
            m,n=runner12.validate(src)
            p,r=delivery11.performance(src/'voice.wav',m)
            np.testing.assert_array_equal(expressive16.project(p,m,src/'voice.wav',0),p)
            animated=expressive16.project(p,m,src/'voice.wav',1)
            self.assertGreater((animated[:,1]-p[:,1]).max(),3)
            self.assertTrue(np.isfinite(animated).all())
            np.testing.assert_array_equal(animated[:,[0,4,5,6,7,8,9,10,17]],p[:,[0,4,5,6,7,8,9,10,17]])
            locked=p[:,4:7].max(1)>=.55
            np.testing.assert_array_equal(p[locked,:7],animated[locked,:7])

    def test_limits(self):
        with self.assertRaises(ValueError):expressive16.project(None,None,None,2.)
        with self.assertRaises(ValueError):expressive16.project(None,None,None,float('nan'))

    @unittest.skipUnless(Path('build/visual_speech/skin.rgb').exists(),'prepare portrait')
    def test_cache_modes(self):
        key=lambda k:runner12.describe('woman',SRC,None,1,k)[0]
        self.assertNotEqual(key(0),key(1))

    @unittest.skipUnless(Path('build/v18/long/manifest.json').exists(),'render lesson')
    def test_long_take(self):
        d=Path('build/v18/long')
        info=json.loads((d/'manifest.json').read_text())
        self.assertTrue(runner12.verified(d,info['key']))
        self.assertEqual(info['samples'],1648680)
        self.assertEqual(info['frames'],2061)
        self.assertFalse(info['leaks'])
        self.assertEqual(info['flags'],0)

    @unittest.skipUnless(Path('build/v16/woman/contacts.json').exists(),'render both modes')
    def test_matched_modes(self):
        for actor in ('man','woman'):
            old,new=(Path('build')/group/actor for group in ('v15','v16'))
            p,q=[np.loadtxt(d/'poses.txt') for d in (old,new)]
            np.testing.assert_array_equal(p[:,[0,4,5,6]],q[:,[0,4,5,6]])
            a,b=[json.loads((d/'contacts.json').read_text()) for d in (old,new)]
            self.assertEqual(a['seal_frames'],b['seal_frames'])
            self.assertEqual(a['checked'],b['checked'])
            self.assertFalse(b['flags'] or b['leaks'])
