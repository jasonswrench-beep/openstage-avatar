# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from threading import Event
import json,unittest,zipfile
import bridge32,projects27,studio20 as studio,gallery29

class Preview32(unittest.TestCase):
    def test_voice_selection(self):
        self.assertEqual(len(studio.VOICES),28)
        self.assertEqual(len(set(studio.VOICES.values())),28)
        self.assertEqual(studio.VOICES['Heart'],'af_heart')
        self.assertEqual(studio.VOICES['George (UK)'],'bm_george')

    @unittest.skipUnless('Stock 15' in studio.STOCK_ALIASES,'install named portrait pack')
    def test_stock_and_old_projects(self):
        self.assertEqual(len(studio.STOCK_ALIASES),15)
        self.assertIn(studio.STOCK_ALIASES['Stock 15'],gallery29.matches('Stock','mali'))
        with TemporaryDirectory() as d:
            old='Stock 01'
            dest=Path(d)/'old.osavatar'
            name=studio.STOCK_ALIASES[old]
            with patch.dict(studio.PRESENTERS,{old:studio.PRESENTERS[name]}):
                projects27.save(dest,studio.Job('Welcome',old))
            doc=projects27.open_project(dest)
            self.assertTrue(doc.presenter_ok)
            self.assertEqual(doc.job.presenter,name)
            with patch.dict(studio.PRESENTERS,{name:studio.PRESENTERS[studio.STOCK_ALIASES['Stock 02']]}):
                self.assertFalse(projects27.open_project(dest).presenter_ok)

    def test_cancel_and_failure_do_not_commit(self):
        with TemporaryDirectory() as d:
            with self.assertRaises(ValueError):bridge32.checked(d)
            session=Path(d)/'avatar-11-12'
            session.mkdir()
            stop=Event()
            stop.set()
            with self.assertRaises(studio.runner12.Cancelled):
                bridge32.render(session,studio.Job('Hello'),None,stop)
            stop.clear()
            def error(job,out,*args):
                out.write_bytes(b'Partial')
                raise RuntimeError('Test')
            with patch.object(studio,'create',side_effect=error),self.assertRaises(RuntimeError):
                bridge32.render(session,studio.Job('Hello'),None,stop)
            self.assertEqual(list(session.iterdir()),[])
            (session/'result').mkdir()
            with self.assertRaises(ValueError):bridge32.checked(session)

    @unittest.skipUnless('Stock 09' in studio.STOCK_ALIASES,'install named portrait pack')
    def test_script_change_drops_stale_recording(self):
        with TemporaryDirectory() as d:
            path=Path(d)/'saved.osavatar'
            job=studio.Job(studio.SAMPLE,studio.STOCK_ALIASES['Stock 09'])
            projects27.save(path,job)
            doc=projects27.open_project(path)
            self.assertTrue(doc.presenter_ok)
            self.assertIsNotNone(doc.job.recording)
            from dataclasses import replace
            self.assertFalse(doc.job.recording.matches(replace(job,text='New line')))
            self.assertFalse(doc.job.recording.matches(replace(job,voice='Michael')))
            self.assertTrue(doc.job.recording.matches(replace(job,style='Conversational')))
