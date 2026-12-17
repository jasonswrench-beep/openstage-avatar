# SPDX-License-Identifier: Apache-2.0
"""OpenScroll export boundaries, private sources and all-or-nothing saves."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import clips46
import projects27
import scroll56
import studio20 as studio


class ScrollCourse(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(studio, 'CACHE', self.root/'cache'))
        self.job = studio.Job(studio.SAMPLE.replace('\nBefore','\n\nBefore'),studio.FIRST_HEAD)
        self.dest = self.root/'Course'
        self.cancel = threading.Event()
        self.video = b'\0\0\0\x18ftypisom'
        self.events = []
        # Use real recordings and projects. Only the video encoder is stubbed.
        def render(session, job, progress, cancel, description, output):
            self.assertEqual(output,'mp4')
            folder = session/'result'
            folder.mkdir()
            (folder/'clip.mp4').write_bytes(self.video)
            (folder/'clip.vtt').write_text('Private sidecar')
            projects27.save(folder/'source.osavatar',job,description=description)
        self.render = self.enterContext(patch('bridge32.render', side_effect=render))

    def export(self, title='Listening & feedback'):
        def progress(msg,n):
            self.events.append(n)
            if getattr(self,'stop',False) and n>=90:
                self.cancel.set()
        return scroll56.export(self.job,'At blank lines',title,self.dest,progress,self.cancel,'Private notes')

    def test_course(self):
        self.assertEqual(self.export(),self.dest)
        self.assertEqual(self.events[-1],100)
        self.assertEqual(projects27.open_project(self.dest/'Editable/Full script.osavatar').job.text,self.job.text)
        with ZipFile(self.dest/'Course.openscroll') as z:
            self.assertEqual(sorted(z.namelist()),['assets/video-1.mp4','assets/video-2.mp4','course.json'])
            raw=z.read('course.json')
            self.assertNotIn(b'Private',raw)
            self.assertNotIn(str(self.root).encode(),raw)
            doc=json.loads(raw)
            self.assertEqual(doc['schemaVersion'],4)
            self.assertEqual(doc['course']['title'],'Listening & feedback')
            lessons=doc['course']['sections'][0]['lessons']
            self.assertEqual(len(lessons),2)
            for i,lesson in enumerate(lessons,1):
                c=lesson['blocks'][0]['content']
                self.assertEqual(len(c['captions']),i+1)
                self.assertEqual(c['captions'][0]['start'],.3)
                self.assertEqual(c['transcript'],'\n'.join(cue['text'] for cue in c['captions']))
                self.assertEqual(c['assetId'],doc['assets'][i-1]['id'])
                self.assertEqual(doc['assets'][i-1]['sha256'],sha256(self.video).hexdigest())
                self.assertEqual(z.read('assets/'+c['assetId']+'.mp4'),self.video)
                self.assertEqual(projects27.open_project(self.dest/f'Editable/Clip {i:02d}.osavatar').description,'Private notes')

    def test_preflight(self):
        for title in (' ','😀'*151):
            with self.assertRaises(ValueError):self.export(title)
        for text in ('x'*5001,'a\n'*501,'a\n\n'*201):
            self.job=replace(self.job,text=text)
            with self.assertRaises(ValueError):self.export()
        self.render.assert_not_called()
        self.assertFalse(self.dest.exists())

    def test_stop_while_packing(self):
        self.stop=True
        with self.assertRaises(studio.runner12.Cancelled):self.export()
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.root.glob('scroll-*')))

    def test_no_overwrite(self):
        self.dest.mkdir()
        sentinel=self.dest/'Course.openscroll'
        sentinel.write_bytes(b'previous')
        with self.assertRaises(FileExistsError):self.export()
        self.assertEqual(sentinel.read_bytes(),b'previous')
        self.render.assert_not_called()

    def test_archive_limits(self):
        for key in ('FILE_LIMIT','COURSE_LIMIT','JSON_LIMIT'):
            with self.subTest(limit=key),patch.object(scroll56,key,5):
                with self.assertRaises(ValueError):self.export()
                self.assertFalse(self.dest.exists())

    def test_invalid_movie_and_captions(self):
        self.video=b'junk'
        with self.assertRaisesRegex(ValueError,'MP4'):self.export()
        self.assertFalse(self.dest.exists())
        with self.assertRaisesRegex(ValueError,'recording'):scroll56.lesson(1,'Hello',None)
        audio=studio.available_audio(self.job)
        with patch('studio20.Recording.verify',return_value=audio):
            with self.assertRaisesRegex(ValueError,'captions'):
                scroll56.lesson(1,'Hello',studio.Recording(audio,'Hello','Heart',.95,False,(),()))
