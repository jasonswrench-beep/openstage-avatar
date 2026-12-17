# SPDX-License-Identifier: Apache-2.0
import unittest,json,subprocess
from pathlib import Path
import numpy as np
import bench,motion
from visual_track import ROOT,FPS
from visual_closeups import clips

class TestVisual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta=json.loads((ROOT/'speech.json').read_text())
        cls.contacts=json.loads((ROOT/'contacts.json').read_text())
        cls.p=np.loadtxt(ROOT/'poses.txt')
    def test_track(self):
        self.assertEqual(self.p.shape,(1976,18))
        self.assertTrue(np.isfinite(self.p).all())
        self.assertEqual(len(self.meta['lines']),13)
        self.assertEqual(self.meta['voice'],'af_heart')
        self.assertLess(abs(len(self.p)/FPS-self.meta['duration']),1/FPS)
    def test_contacts(self):
        for group,n in [('pbm',56),('fv',35),('θð',24),('l',34)]:
            rows=[c for c in self.contacts if c['phone'] in group]
            self.assertEqual(len(rows),n)
            q=self.p[[c['frame'] for c in rows]]
            if group=='pbm':self.assertLess(q[:,1].max(),.01)
            if group=='fv':self.assertGreater(q[:,4].min(),.95)
        dental=[c['frame'] for c in self.contacts if c['word'] in ('these','three','thick','threads') and c['frame']>830]
        self.assertEqual(len(dental),4)
        self.assertGreater(self.p[dental,5].min(),.95)
    def test_contrasts(self):
        self.assertGreater(self.p[1144:1160,0].max(),self.p[998:1008,0].max()+3)
        for a,b in [(1765,1773),(1773,1783)]:
            self.assertGreater(self.p[a:b,2].max(),.59)
            self.assertLess(self.p[a:b,2].min(),-.10)
    @unittest.skipUnless(Path('Visual_Speech.mp4').exists(),'Requires rendered video')
    def test_audio(self):
        s=bench.check('Visual_Speech.mp4',self.meta['duration'],FPS,len(self.p))
        self.assertEqual((s['video']['width'],s['video']['height']),(960,1192))
        raw,rate=motion.audio('Visual_Speech.wav')
        pcm=subprocess.check_output(['ffmpeg','-v','error','-i','Visual_Speech.mp4','-vn','-ar',str(rate),'-ac','1','-f','s16le','-'])
        self.assertGreater(np.corrcoef(np.frombuffer(pcm,'<i2')[:len(raw)],raw)[0,1],.995)
    @unittest.skipUnless(Path('Visual_Speech_Closeups.mp4').exists(),'Requires review video')
    def test_closeups(self):
        total=sum(b-a for a,b,_ in clips)
        bench.check('Visual_Speech_Closeups.mp4',total/20,20,total)
if __name__=='__main__':unittest.main()

