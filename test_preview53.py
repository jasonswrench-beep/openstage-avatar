# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json,threading,unittest
import batch53,clips46,runner12,studio20 as studio,transparent43

class BatchTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.cancel=threading.Event()
        self.enterContext(patch.object(studio,'CACHE',self.root/'cache'))

    def test_weighted_progress_and_scope(self):
        events=[]
        with batch53.Batch([1,9],lambda msg,n:events.append(n)) as batch:
            first=batch.progress(0,'Short')
            first('Encoding',90)
            first('Waiting',0)
            first('Verified',100)
            batch.progress(1,'Long')('Copying',100)
            self.assertIs(batch53.active.get(),batch)
            self.assertIsNone(batch.process)
        self.assertIsNone(batch53.active.get())
        self.assertEqual(events,sorted(events))
        self.assertAlmostEqual(events[2],9.9)
        self.assertEqual(events[-1],99)

    def test_cancel_releases_speech_process(self):
        with patch('batch53.sp.Popen') as start:
            proc=start.return_value
            proc.poll.return_value=None
            proc.stdin.write.side_effect=lambda _:self.cancel.set()
            with self.assertRaises(runner12.Cancelled),batch53.Batch([1,1],None) as batch:
                batch.record('python',self.root,'af_bella',.95,self.cancel)
            proc.kill.assert_called_once()
            proc.wait.assert_called_once()
            proc.stdin.close.assert_called_once()
            self.assertIsNone(batch53.active.get())

    def test_multiple_requests_use_one_process(self):
        with patch('batch53.sp.Popen') as start:
            proc=start.return_value
            proc.poll.return_value=None
            def reply(request):
                folder,voice,speed=json.loads(request)
                (Path(folder)/'complete').touch()
            proc.stdin.write.side_effect=reply
            with batch53.Batch([1,1],None) as batch:
                for voice in ['af_bella','bm_george']:
                    folder=self.root/voice
                    folder.mkdir()
                    batch.record('python',folder,voice,1.,self.cancel)
            start.assert_called_once()
            self.assertEqual(proc.stdin.write.call_count,2)
            proc.wait.assert_called_once()

    def test_long_project_export_never_starts_engine(self):
        job=studio.Job('\n\n'.join(f'Lesson {n}. '+('Read this. '*12) for n in range(80)),presenter=studio.FIRST_HEAD)
        dest=self.root/'lessons'
        events=[]
        with patch.object(batch53.Batch,'record',side_effect=AssertionError('unexpected speech')):
            clips46.export(job,'At blank lines','project',dest,lambda m,n:events.append(n),self.cancel)
        self.assertEqual(len(json.loads((dest/'Keep private/Clips.json').read_text())),80)
        self.assertEqual(events,sorted(events))
        self.assertEqual(events.count(100),1)

    def test_format_isolation_and_damage(self):
        folder=self.root
        outputs={}
        for name in ['speaker.webm','speaker.srt','poses.txt','visible.csv','motion.json','contacts.json','timing.json']:
            (folder/name).write_bytes(b'original')
            outputs[name]=runner12.digest(folder/name)
        runner12.write(folder/'manifest.json',dict(key='match',outputs=outputs))
        self.assertTrue(runner12.verified(folder,'match',alpha=True))
        self.assertFalse(runner12.verified(folder,'match'))
        self.assertFalse(runner12.verified(folder,'other',alpha=True))
        (folder/'speaker.webm').write_bytes(b'changed')
        self.assertFalse(runner12.verified(folder,'match',alpha=True))

    def test_transparent_copy_checks_actual_bytes(self):
        runner12.write(self.root/'manifest.json',dict(outputs={'speaker.webm':'bad'}))
        (self.root/'speaker.webm').write_bytes(b'broken')
        out=self.root/'final.webm'
        with patch('transparent43.check_green',return_value=True),patch.object(studio,'narration',return_value=self.root), \
             patch.object(studio,'speaker',return_value=self.root) as render:
            with self.assertRaisesRegex(ValueError,'changed during export'):
                transparent43.create(studio.Job('Test.'),out,lambda *_:None,self.cancel)
            self.assertTrue(render.call_args.kwargs['alpha'])
        self.assertFalse(out.exists())

    def test_reject_bad_timeline(self):
        packets=[dict(stream_index=i,pts_time=t,duration_time=dur) for i,t,dur in
                 [(0,0,.033),(0,.033,.033),(1,0,.02),(1,.02,.02),(2,0,.04)]]
        streams=[dict(codec_name='vp9',width=960,height=1192,tags=dict(alpha_mode='1')),
                 dict(codec_name='opus'),dict(codec_name='webvtt')]
        def probe():
            response=json.dumps(dict(streams=streams,packets=packets))
            with patch('transparent43.sp.check_output',side_effect=[response,bytes([0,255])*8940]):
                return transparent43.probe('file',2,[dict(start=0,end=.04)],960)
        self.assertEqual(probe()['video']['codec_name'],'vp9')
        packets[1]['pts_time']=.040
        with self.assertRaisesRegex(ValueError,'video timing'):probe()
        packets[1]['pts_time']=.033
        packets[3]['pts_time']=.080
        with self.assertRaisesRegex(ValueError,'soundtrack'):probe()
