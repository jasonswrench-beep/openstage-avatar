# SPDX-License-Identifier: Apache-2.0
"""Motion regressions and frame-locked checks for the matched Feedback take."""
import json
from pathlib import Path
import unittest
import numpy as np
import probe22
from compare_v8 import audio_hash

OLD = Path('build/v19/long')
NEW = Path('build/v22/long')
CONTROL = NEW.parent / 'control_man'
BASELINE = NEW.parent / 'previous.rs'


class MotionTests(unittest.TestCase):
    def test_smile_follow(self):
        poses = OLD / 'poses.txt'
        old = probe22.track(BASELINE, poses, True)
        new = probe22.track('portrait10.rs', poses, True)
        self.assertEqual(new.shape, (2061, 12, 2))
        before, after = map(probe22.measure, (old, new))
        self.assertLess(after['corners']['p95_acc'], .70 * before['corners']['p95_acc'])
        self.assertLess(after['corners']['peak_acc'], .50 * before['corners']['peak_acc'])
        for site in ['cheeks', 'chin']:
            self.assertLess(after[site]['p95_acc'], before[site]['p95_acc'])
        # Retain useful opening range and head travel.
        for points in [lambda t: t[:,10,1] - t[:,7,1], lambda t: t[:,2,0]]:
            self.assertGreater(np.ptp(points(new)), .85 * np.ptp(points(old)))

    def test_control_movement_preserved(self):
        poses = OLD / 'poses.txt'
        np.testing.assert_allclose(probe22.track(BASELINE, poses, False),
                                   probe22.track('portrait10.rs', poses, False), atol=.001, rtol=0)


@unittest.skipUnless((NEW / 'speaker.mp4').exists(), 'requires local benchmark renders')
class ExportTests(unittest.TestCase):
    def test_matched_reading(self):
        for folder in [NEW, CONTROL]:
            for part in ['poses.txt', 'timing.json', 'speaker.srt']:
                self.assertEqual((folder / part).read_bytes(), (OLD / part).read_bytes())
            m = json.loads((folder / 'manifest.json').read_text())
            self.assertEqual(m['frames'], 2061)
            self.assertFalse(m['flags'])
            self.assertFalse(m['leaks'])

    def test_contacts(self):
        def cues(folder):
            data = json.loads((folder / 'contacts.json').read_text())
            self.assertEqual(data['checked'], 80)
            self.assertEqual(data['flags'], [])
            return [(c['word'], c['phone'], c['frame']) for c in data['measurements']]
        self.assertEqual(cues(OLD), cues(NEW))
        self.assertEqual(len(cues(CONTROL)), 80)

    def test_original_soundtrack(self):
        original = audio_hash(Path('OpenStage_19_Feedback.mp4'))
        for movie in [NEW/'speaker.mp4', CONTROL/'speaker.mp4',
                      Path('OpenStage_22_Feedback.mp4'), Path('OpenStage_22_Comparison.mp4')]:
            self.assertEqual(original, audio_hash(movie), movie)


if __name__ == '__main__':
    unittest.main()
