# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import json,threading,unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
import clips46 as clips,studio20 as studio,projects27,bridge32

class SlideReturn(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.session=self.root/'avatar-47-9'
        self.session.mkdir()
        self.path=self.session/'slides.json'
        self.path.write_text(json.dumps([dict(number=i,title='Lesson',occupied=False) for i in (2,3)]))
        self.targets=clips.read_targets(self.session)
        self.job=studio.Job('First.\n\nSecond.',presenter=studio.FIRST_HEAD)
        self.cancel=threading.Event()
        self.history=self.root/'history'
        self.calls=[]
        self.enterContext(patch.object(studio,'CACHE',self.root/'cache'))
        self.enterContext(patch.object(bridge32,'render',side_effect=self.render))

    def render(self,session,job,notify,cancel,description,output=None):
        self.calls.append(output)
        folder=session/'result'
        folder.mkdir()
        projects27.save(folder/'source.osavatar',job,description=description)
        (folder/('clip.'+output)).write_bytes(b'video')

    def send(self,side='Right'):
        return clips.send(self.job,'At blank lines',self.session,self.targets,'Corner',side,
                          lambda *_:None,self.cancel,'On stage',self.history)

    def test_half_height_requires_compatible_host(self):
        def send():
            return clips.send(self.job,'At blank lines',self.session,self.targets,'Half height','Left',
                              lambda *_:None,self.cancel,'On stage',self.history)
        self.assertNotIn('Half height',clips.placement_sizes(self.session))
        with self.assertRaisesRegex(ValueError,'placement'):send()
        self.assertFalse(self.calls)
        (self.session/'supports-half-height').touch()
        self.assertIn('Half height',clips.placement_sizes(self.session))
        self.assertIsNone(send())
        batch=json.loads((self.session/'batch/batch.json').read_text())
        self.assertEqual(batch,dict(count=2,size='Half height',side='Left'))

    def test_order_history_and_reuse_block(self):
        self.assertIsNone(self.send())
        batch=self.session/'batch'
        self.assertEqual(json.loads((batch/'batch.json').read_text()),dict(count=2,side='Right',size='Corner'))
        self.assertEqual(self.calls,['mp4','mp4'])
        for i,script in enumerate(['First.','Second.'],1):
            doc=projects27.open_project(batch/str(i)/'result/source.osavatar')
            self.assertEqual(doc.job.script(),script)
            self.assertEqual(doc.description,'On stage')
        recent=list(self.history.glob('*.osavatar'))
        self.assertEqual(len(recent),1)
        self.assertEqual(projects27.open_project(recent[0]).job.text,self.job.text)
        with self.assertRaises(ValueError):self.send()
        with self.assertRaises(ValueError):bridge32.checked(self.session)

    def test_refuse_stale_or_occupied(self):
        with self.assertRaises(ValueError):self.send('Unknown')
        self.assertTrue(clips.conflict(self.targets,3))
        self.targets[1]['occupied']=True
        with self.assertRaises(ValueError):self.send()
        self.path.write_text(json.dumps(self.targets))
        with self.assertRaisesRegex(ValueError,'Slide 3'):self.send()
        self.assertFalse(self.calls)

    def test_no_group_on_edit_or_malformed_targets(self):
        (self.session/'input.osavatar').touch()
        with self.assertRaises(ValueError):self.send()
        for key,value in [('number',7),('occupied','false'),('title',None)]:
            self.path.write_text(json.dumps([self.targets[0],dict(self.targets[1],**{key:value})]))
            with self.assertRaises(ValueError):clips.read_targets(self.session)
        self.assertFalse(self.calls)

    def test_cancel_or_error_on_second_clip_leaves_no_batch(self):
        for reason in [OSError('Disk full'),studio.runner12.Cancelled()]:
            def step(*args,**kw):
                if self.calls:raise reason
                self.render(*args,**kw)
            self.calls.clear()
            with patch.object(bridge32,'render',side_effect=step):
                with self.assertRaises((studio.runner12.Cancelled,ValueError)):self.send()
            self.assertEqual(list(self.session.iterdir()),[self.path])
            self.assertFalse(self.history.exists())
            self.assertEqual(len(self.calls),1)

    def test_transparent_when_supported_and_eligible(self):
        (self.session/'supports-webm').touch()
        with patch('stage44.find',return_value=True),patch('transparent43.check_green'):
            self.send()
        self.assertEqual(self.calls,['webm','webm'])
