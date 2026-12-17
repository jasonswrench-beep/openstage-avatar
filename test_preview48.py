# SPDX-License-Identifier: Apache-2.0
import json,threading,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import scripts48 as scripts,studio20 as studio,projects27,bridge32

class Revisions(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(studio,'CACHE',self.root/'cache'))
        self.session=self.root/'avatar-48-12'
        self.session.mkdir()
        self.cancel=threading.Event()
        self.rendered=[]
        self.meta=[]
        for i in range(3):
            job=studio.Job('Read this.\nThen pause.',presenter=studio.FIRST_HEAD,voice='Bella',
                           cues=((2,'',500,'Softer'),))
            projects27.save(self.session/f'input-{i}.osavatar',job)
            self.meta.append(dict(number=i+1,title='Slide',src='avatar-1-2.'+('webm' if i==0 else 'mp4'),
                                  selected=False,description=f'Updated alt {i}'))
        (self.session/'scripts.json').write_text(json.dumps(self.meta))
        self.rows=scripts.load(self.session)
        self.enterContext(patch.object(bridge32,'render',side_effect=self.fake))

    def fake(self,session,job,progress,cancel,desc,output):
        self.rendered.append((job,output,desc))
        (session/'result').mkdir()

    def run_update(self):
        scripts.send(self.session,self.rows,lambda *_:None,self.cancel)

    def test_sparse_edits_and_settings(self):
        self.rows[0].text='New introduction.\nRead this.\nThen pause.'
        self.rows[1].text='  Read this.\n\nThen pause. '
        self.rows[2].text='End.'
        self.run_update()
        batch=self.session/'batch'
        self.assertEqual(json.loads((batch/'batch.json').read_text()),{'changed':[0,2]})
        self.assertTrue((batch/'1/result').is_dir() and (batch/'2/result').is_dir())
        self.assertFalse((batch/'3').exists())
        self.assertEqual(len(self.rendered),2)
        self.assertEqual(self.rendered[0][0].cues,((3,'',500,'Softer'),))
        self.assertEqual(self.rendered[1][0].cues,())
        self.assertEqual(self.rendered[1][0].voice,'Bella')
        self.assertIsNone(self.rendered[1][0].recording)
        self.assertEqual([r[1:] for r in self.rendered],[('webm','Updated alt 0'),('mp4','Updated alt 2')])
        self.assertEqual(projects27.open_project(self.rows[2].source).job.text,self.rows[2].original)
        with self.assertRaises(ValueError):self.run_update()

    def test_unavailable_sources_skipped(self):
        self.rows[0].source.unlink()
        self.rows[2].source.write_bytes(b'wrong')
        self.rows=scripts.load(self.session)
        self.assertTrue(self.rows[0].error and self.rows[2].error)
        self.rows[1].text='Updated.'
        self.run_update()
        self.assertEqual(len(self.rendered),1)

    def test_unchanged_and_blank(self):
        with self.assertRaises(ValueError):self.run_update()
        self.rows[2].text=' '
        with self.assertRaisesRegex(ValueError,'Slide 3'):self.run_update()
        self.assertFalse(self.rendered)

    def test_cancel_preserves_edits(self):
        self.rows[0].text='Update.'
        self.rows[2].text='Last.'
        def stop(*args,**kw):
            self.fake(*args,**kw)
            self.cancel.set()
        with patch.object(bridge32,'render',side_effect=stop):
            with self.assertRaises(studio.runner12.Cancelled):self.run_update()
        self.assertEqual(len(self.rendered),1)
        self.assertFalse((self.session/'batch').exists())
        self.assertTrue(self.rows[0].changed and self.rows[2].changed)
        self.cancel.clear()
        self.run_update()
        self.assertTrue((self.session/'batch').exists())

    def test_failure_abandons_earlier_results(self):
        self.rows[0].text='Update.'
        self.rows[2].text='Last.'
        self.rows[2].source.unlink()
        with self.assertRaisesRegex(ValueError,'Slide 3'):self.run_update()
        self.assertFalse((self.session/'batch').exists())
        self.assertEqual(len(self.rendered),1)


    def test_selective_substitution(self):
        self.rows[2].text='Read this. Read this.'
        self.assertEqual(scripts.matches(self.rows,'Read'),[(0,1),(1,1),(2,2)])
        self.assertEqual(scripts.matches(self.rows,'read'),[])
        self.assertEqual(scripts.substitute(self.rows,[0,2],'Read','Practice'),2)
        self.assertEqual(self.rows[2].text,'Practice this. Practice this.')
        self.assertFalse(self.rows[1].changed)
        self.assertEqual(self.rows[0].reading(),self.rows[0].cues)

    def test_atomic_substitution(self):
        self.rows[2].text='Read this.'
        with self.assertRaises(ValueError):scripts.substitute(self.rows,[0,2],'Read this.','')
        self.assertFalse(self.rows[0].changed)
        self.assertEqual(self.rows[2].text,'Read this.')

