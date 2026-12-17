# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import json, unittest, subprocess
import numpy as np
import motion,bench

class DictionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta=json.loads(Path('build/diction.json').read_text(encoding='utf8'))
        cls.track=np.loadtxt('build/performance.txt')
        cls.speech,cls.contacts,cls.duration=motion.plan('OpenStage_Diction.wav',cls.meta,30,lead=.04)
        cls.audio,cls.rate=motion.audio('OpenStage_Diction.wav')
    def test_pose(self):
        self.assertEqual(self.track.shape,(1566,18))
        self.assertTrue(np.isfinite(self.track).all())
        self.assertLess(abs(len(self.track)/30-self.duration),1/30)
        self.assertLess(np.max(np.abs(self.audio)),.995)
    def test_lip_contact(self):
        for group,count in [('bmp',23),('fv',18),('l',18),('\u03b8\u00f0',33)]:
            indices=[v['frame'] for v in self.contacts if v['phone'] in group]
            self.assertEqual(len(indices),count)
            values=self.track[indices]
            if group=='bmp':
                self.assertLess(values[:,1].max(),.01)
            elif group=='fv':
                self.assertGreater(values[:,4].min(),.90)
            else:
                self.assertGreater(values[:,5].min(),.39 if group=='l' else .80)
    def test_actions(self):
        names=[e['action'] for e in self.meta['events']]
        self.assertEqual(names[:2],['inhale','sigh'])
        self.assertEqual(names[-5:],['throat clear','chuckle','tongue click','tongue click','Zero.'])
        for e in self.meta['events']:
            x=self.audio[round(self.rate*e['start']):round(self.rate*e['end'])]
            self.assertGreater(np.max(np.abs(x)),.05)
            if e['action']=='tongue click':
                center=round(e['start']*30)
                self.assertGreater(np.max(self.track[center-2:center+1,5]),.77)
        self.assertGreater(self.track[1470:1492,12].max(),1.)
    @unittest.skipUnless(Path('OpenStage_Diction_Baseline.mp4').exists(),'Render the movie first')
    def test_export(self):
        video=Path('OpenStage_Diction_Baseline.mp4')
        streams=bench.check(video,self.duration,30,len(self.track))
        self.assertEqual([streams['video'][i] for i in ('width','height')],[960,1192])
        pcm=subprocess.check_output(['ffmpeg','-v','error','-i',video,'-vn','-ar',str(self.rate),'-ac','1','-f','s16le','-'])
        result=np.frombuffer(pcm,'<i2')[:len(self.audio)]
        self.assertGreater(np.corrcoef(result,self.audio)[0,1],.995)
if __name__=='__main__':unittest.main()

