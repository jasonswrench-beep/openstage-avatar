# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json, threading, unittest
import numpy as np
import fit23, probe22, runner12, studio20
from compare_v8 import audio_hash

ROOT = Path('build/v23')
OLD = Path('build/v22/long')
NEW = ROOT/'long'
PROFILE = fit23.PROFILE


class Neutral(unittest.TestCase):
    def test_fit(self):
        p, scale = fit23.calibrate()
        np.testing.assert_allclose(np.loadtxt(PROFILE/'profile.txt'), p, atol=.00006)
        report = json.loads((PROFILE/'fit.json').read_text())
        w,h,x,y = report['crop']
        self.assertLess(abs(w/h - 960/1192),.005)
        self.assertGreater((x-589)/scale + 924,25)
        self.assertLess((x+w-589)/scale + 924,1792-25)
        self.assertGreater((y-796)/scale + 1394,25)
        self.assertLess((y+h-796)/scale + 1394,2688-25)
        self.assertEqual(p.shape,(47,))
        self.assertLess(abs(p[6:]-796).max(),12)
        self.assertAlmostEqual(p[26],796)

    def test_wrong_input(self):
        with TemporaryDirectory() as tmp:
            out=Path(tmp)/'new'
            with self.assertRaises(ValueError):
                fit23.fit(Path('Listening.txt'),out)
            self.assertFalse(out.exists())

    def test_landmark_motion(self):
        poses = Path('build/v19/long/poses.txt')
        # Match both eye spans to Studio 01 at the same output scale.
        a=probe22.track('portrait10.rs',poses,True)
        b=probe22.track('portrait10.rs',poses,False,PROFILE)
        p=np.loadtxt(PROFILE/'profile.txt')
        b*=222/(p[2]-p[0])
        self.assertEqual(a.shape,b.shape)
        before,after=map(probe22.measure,(a,b))
        self.assertLess(after['corners']['p95_acc'],.75*before['corners']['p95_acc'])
        self.assertLess(after['cheeks']['p95_acc'],before['cheeks']['p95_acc'])
        self.assertGreater(np.ptp(b[:,10,1]-b[:,7,1]),.88*np.ptp(a[:,10,1]-a[:,7,1]))
        print('Matched mouth-corner acceleration',before['corners']['p95_acc'],after['corners']['p95_acc'],flush=True)

    @unittest.skipUnless((PROFILE/'skin.rgb').exists(),'requires prepared Studio 09')
    def test_studio(self):
        actor,profile=studio20.PRESENTERS['Studio 09']
        self.assertEqual(profile.resolve(),PROFILE.resolve())
        with TemporaryDirectory() as d, patch.object(studio20,'CACHE',Path(d)):
            target=Path(d)/'preview.mp4'
            job=studio20.Job(studio20.SAMPLE,presenter='Studio 09')
            take=studio20.create(job,target,lambda *a:None,threading.Event())
            info=json.loads((take/'manifest.json').read_text())
            self.assertEqual(info['spec']['motion'],'soft-neutral')
            self.assertEqual(info['spec']['delivery'],'expressive')
            self.assertEqual(info['flags'],0)
            self.assertFalse(info['leaks'])
            self.assertEqual(audio_hash(target),audio_hash(take/'speaker.mp4'))

    @unittest.skipUnless((NEW/'speaker.mp4').exists(),'requires both original takes')
    def test_exports(self):
        def contacts(folder):
            r=json.loads((folder/'contacts.json').read_text())
            self.assertFalse(r['flags'] or r['leaks'])
            self.assertEqual(r['checked'],80)
            return [(c['word'],c['phone'],c['frame']) for c in r['measurements']]
        self.assertEqual(contacts(OLD),contacts(NEW))
        info=json.loads((NEW/'manifest.json').read_text())
        self.assertEqual(info['frames'],2061)
        # This is the archived Studio 09 take. Check its original key and
        # inputs while allowing newer renderer builds to invalidate the cache.
        _,spec,_=runner12.describe('man',Path('build/v12/feedback'),PROFILE,1.)
        for field in ('inputs','motion','delivery','projection','actor','intensity'):
            self.assertEqual(info['spec'][field],spec[field])
        self.assertTrue(runner12.verified(NEW,info['key']))
        for filename in ['speaker.srt','timing.json','poses.txt']:
            self.assertEqual((NEW/filename).read_bytes(),(OLD/filename).read_bytes())
        for kind in ['Comparison','Feedback']:
            self.assertEqual(audio_hash(OLD/'speaker.mp4'),audio_hash(Path(f'OpenStage_23_{kind}.mp4')))


if __name__=='__main__': unittest.main()
