# SPDX-License-Identifier: Apache-2.0
"""Verify both sides of the jaw in the final decoded movie."""
from pathlib import Path
import json
import subprocess as sp
import unittest
import numpy as np
import bench, runner12
from compare_v8 import audio_hash

ROOT=Path('build/v25')
OLD=Path('build/v24/speaker')
CLIP=Path('OpenStage_25_Imported.mp4')

def luminance(movie):
    # These fixed 8 x 8 tiles stay outside the silhouette for this camera
    # across the full 563-frame take. Coordinates are original output pixels.
    data=sp.check_output(['ffmpeg','-v','error','-xerror','-i',movie,
        '-vf','crop=480:96:240:704,format=gray','-f','rawvideo','-'])
    frames=np.frombuffer(data,'uint8').reshape(563,96,480)
    boxes=[(272,720),(280,744),(296,768),(688,720),(680,744),(672,768)]
    return {f'{x},{y}':frames[:,y-704:y-696,x-240:x-232].mean(axis=(1,2)) for x,y in boxes}

@unittest.skipUnless(CLIP.exists(),'requires the original test workspace')
class JawLight(unittest.TestCase):
    def test_background(self):
        old=luminance('OpenStage_24_Imported.mp4')
        new=luminance(CLIP)
        for tile in old:
            a,b=float(np.ptp(old[tile])),float(np.ptp(new[tile]))
            print(f'Tile {tile}  range {a:.2f} -> {b:.2f}',flush=True)
            self.assertLess(b,5.)
            self.assertLess(b,.5*a)
        self.assertLess(np.ptp(new['296,768'][18:55]),4.)

    def test_motion_and_contacts(self):
        for label,previous,src in [('short',OLD,Path('build/v9/listen')),
                                   ('long',Path('build/v23/long'),Path('build/v12/feedback'))]:
            folder=ROOT/label
            manifest=json.loads((folder/'manifest.json').read_text())
            prior=json.loads((previous/'manifest.json').read_text())
            profile=Path(prior['paths']['profile']).parent
            key,_,_=runner12.describe('man',src,profile,1.)
            self.assertNotEqual(key,prior['key'])
            # The archived take keeps its original build key. A new wrapper or compiler
            # must reproduce every output with the current key before it qualifies.
            self.assertTrue(runner12.verified(folder,manifest['key']))
            if key!=manifest['key']:
                replay=Path('build/verification25')/key
                runner12.run('man',src,replay,profile=profile,intensity=1.)
                self.assertTrue(runner12.verified(replay,key))
                fresh=json.loads((replay/'manifest.json').read_text())
                self.assertEqual(fresh['spec']['inputs'],manifest['spec']['inputs'])
                self.assertEqual(fresh['outputs'],manifest['outputs'])
            self.assertEqual(manifest['spec']['inputs'],prior['spec']['inputs'])
            self.assertFalse(manifest['flags'] or manifest['leaks'])
            for f in ['poses.txt','speaker.srt','timing.json','visible.csv','contacts.json']:
                self.assertEqual(runner12.digest(folder/f),runner12.digest(previous/f),f)
            self.assertEqual(audio_hash(folder/'speaker.mp4'),audio_hash(previous/'speaker.mp4'))

    def test_deliverables(self):
        for f,src in [(CLIP,OLD),(Path('OpenStage_25_Jaw_Comparison.mp4'),OLD),
                      (Path('OpenStage_25_Feedback.mp4'),Path('build/v23/long'))]:
            m=json.loads((src/'manifest.json').read_text())
            self.assertIn('subtitle',bench.check(f,m['samples']/24000,30,m['frames']))
            self.assertEqual(audio_hash(src/'speaker.mp4'),audio_hash(f))

if __name__=='__main__':unittest.main()
