# SPDX-License-Identifier: Apache-2.0
"""Timing and motion checks for the post-expression pass."""
from copy import deepcopy
from pathlib import Path
import json,unittest
import numpy as np
import delivery11,expressive16,motion55,runner12

class Motion(unittest.TestCase):
    def test_blinks(self):
        p=np.zeros((360,18))
        p[:,0:2]=15
        p[98:115,:2]=0
        p[80,7]=1
        blink,peaks=motion55.blinks(p)
        self.assertIn(peaks[0],range(98,115))
        self.assertTrue(np.all(np.diff(peaks)>=67))
        self.assertTrue(np.all(blink[:40]==0) and np.all(blink[-12:]==0))
        self.assertEqual(np.flatnonzero(blink==1).tolist(),peaks)
        for k in peaks:
            self.assertTrue(np.all(np.diff(blink[k-4:k+1])>0))
            self.assertTrue(np.all(np.diff(blink[k:k+7])<=0))
            self.assertGreater(blink[k+2],blink[k-2])
        self.assertEqual(motion55.blinks(p[:50])[1],[])

    def test_leading_and_trailing_rest(self):
        for n in (3,40,9000):
            p=np.ones((n,18))
            p[:,:8]=0
            p[n//2,:2]=4
            q=motion55.refine(p,dict(phonetic_contacts=[]))
            self.assertEqual(p.shape,q.shape)
            np.testing.assert_array_equal(q[p[:,1]==0,1:7],0)
            if n>10:np.testing.assert_array_equal(q[[0,-1],8:],0)

    def test_recordings(self):
        for folder in ('v9/listen','v9/listen_b','v12/feedback'):
            root=Path('build')/folder
            meta,n=runner12.validate(root)
            base,report=delivery11.performance(root/'voice.wav',meta)
            for style,p in [('conversational',base),('expressive',expressive16.project(base,meta,root/'voice.wav'))]:
                with self.subTest(folder=folder,style=style):
                    r=deepcopy(report)
                    q=motion55.refine(p,r)
                    self.assertEqual(q.shape,((n+799)//800,18))
                    self.assertTrue(np.isfinite(q).all())
                    np.testing.assert_array_equal(q,motion55.refine(p,deepcopy(report)))
                    np.testing.assert_array_equal(q[:,4:7],p[:,4:7])
                    indices=[c['frame'] for c in report['phonetic_contacts']]
                    np.testing.assert_array_equal(q[indices,1:7],p[indices,1:7])
                    self.assertLess(abs(np.diff(q[:,1],2)).mean(),abs(np.diff(p[:,1],2)).mean())
                    self.assertGreater(q[:,1].max(),.88*p[:,1].max())
                    self.assertTrue(r['finishing']['blink_frames'])
                    self.assertFalse(np.any(q[p[:,6]>=.99,1]))

    @unittest.skipUnless(Path('build/v55/after/Harold-contacts.json').is_file(),'requires the matched renders')
    def test_rendered_contacts(self):
        for name in ('Aisyah','Harold'):
            def read(mode,part):
                return (Path('build/v55')/mode/(name+'-'+part)).read_bytes()
            def audit(mode):
                a=json.loads(read(mode,'contacts.json'))
                self.assertFalse(a['flags'] or a['leaks'])
                self.assertEqual(a['checked'],10)
                return [(c['word'],c['phone'],c['frame']) for c in a['measurements']]
            self.assertEqual(audit('before'),audit('after'))
            self.assertEqual(read('before','timing.json'),read('after','timing.json'))
            self.assertEqual(json.loads(read('before','manifest.json'))['spec']['inputs'],
                             json.loads(read('after','manifest.json'))['spec']['inputs'])
