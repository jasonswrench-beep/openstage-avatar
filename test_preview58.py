# SPDX-License-Identifier: Apache-2.0
"""Preview 58 checks use disposable files and never alter an installed pack."""
import json, threading, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import bundle34, check34, runtime34 as rt, studio20 as studio, voices34


class InstalledPack(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.runtime=self.root/'Runtime'
        self.enterContext(patch.object(rt,'RUNTIME',self.runtime))
        self.enterContext(patch.object(rt,'PACKAGED',True))
        self.enterContext(patch.object(studio,'CACHE',self.root/'Cache'))
        self.enterContext(patch.object(studio,'LAUNCH',self.runtime/'Speech/python.exe'))
        self.addCleanup(rt._hash.cache_clear)
        self.base=self.runtime/'Voice/huggingface/hub/models--hexgrad--Kokoro-82M'
        self.model=self.base/'snapshots'/('b'*40)
        self.keys=['af_heart','am_michael']
        self.parts=[studio.LAUNCH,self.model/'config.json',self.model/'kokoro-v1_0.pth',
                    *(self.model/'voices'/(v+'.pt') for v in self.keys)]
        for p in self.parts+[self.runtime/'Media/ffmpeg.exe',self.runtime/'Media/ffprobe.exe']:
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(p.name.encode())
        (self.base/'refs').mkdir()
        (self.base/'refs/main').write_text(self.model.name)
        tools,speech=bundle34.runtime_inputs(self.runtime,self.keys,None)
        self.info=dict(schema=2,tools=tools,speech=speech,source='e'*64,
                       workers={'standard':'c'*64,'soft-neutral':'d'*64})
        self.manifest=self.runtime/'manifest.json'
        self.manifest.write_text(json.dumps(self.info))

    def test_media_is_absolute_and_no_fallback(self):
        for name in ('ffmpeg','ffprobe'):
            p=self.runtime/'Media'/(name+'.exe')
            self.assertEqual(rt.media(name),p)
            p.unlink()
            with self.assertRaises(RuntimeError):rt.media(name)
        with self.assertRaises(ValueError):rt.media('unknown')
        with patch.object(rt,'PACKAGED',False):
            self.assertEqual(rt.media('ffmpeg'),'ffmpeg')

    def test_changed_core_files_and_voices(self):
        rt.verify_speech(self.keys)
        for p in self.parts:
            with self.subTest(file=p.name):
                original=p.read_bytes()
                p.write_bytes(b'changed')
                with self.assertRaises(RuntimeError):rt.verify_speech(self.keys)
                p.write_bytes(original)
        self.parts[-1].unlink()
        rt.verify_speech(['af_heart'])
        with self.assertRaises(ValueError):rt.verify_speech(self.keys)

    def test_model_version_and_bad_manifest(self):
        self.info['speech']['revision']='c'*40
        self.manifest.write_text(json.dumps(self.info))
        with self.assertRaisesRegex(RuntimeError,'version'):rt.verify_speech(self.keys)
        del self.info['speech']['revision']
        self.manifest.write_text(json.dumps(self.info))
        with self.assertRaises(RuntimeError):rt.verify_speech(self.keys)
        for bad in ('{','[]','{}','{"schema":1}'):
            self.manifest.write_text(bad)
            with self.assertRaises(RuntimeError):rt.media('ffmpeg')

    def test_preflight_and_saved_recording(self):
        self.parts[3].write_bytes(b'changed')
        job=studio.Job('Check a fresh line.',voice='Heart')
        with patch('studio20.sp.Popen') as worker:
            with self.assertRaisesRegex(RuntimeError,'af_heart'):
                studio._narration(job,lambda *args:None,threading.Event())
            worker.assert_not_called()
            with patch.object(studio,'available_audio',return_value=self.root):
                self.assertEqual(studio._narration(job,lambda *args:None,threading.Event()),self.root)
            worker.assert_not_called()

    def test_refresh_keeps_previous_fingerprints(self):
        def refresh():return bundle34.runtime_inputs(self.runtime,self.keys,self.info)
        self.assertEqual(refresh(),(self.info['tools'],self.info['speech']))
        self.parts[2].write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'Narration'):refresh()
        (self.runtime/'Media/ffprobe.exe').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'media tools'):refresh()

    def test_previous_inventory_required_for_migration(self):
        old={'schema':1,'tools':self.info['tools']}
        evidence=self.root/'prior.json'
        def migrate():return bundle34.runtime_inputs(self.runtime,self.keys,old,evidence)
        with self.assertRaises(FileNotFoundError):migrate()
        files={p.relative_to(self.root).as_posix():dict(sha256=bundle34.digest(p)) for p in self.parts}
        evidence.write_text(json.dumps(dict(model_revision=self.model.name,files=files)))
        self.assertEqual(migrate()[1],self.info['speech'])
        self.parts[0].write_bytes(b'changed')
        with self.assertRaises(ValueError):migrate()

    def test_summary_omits_details(self):
        report=check34.report([('Narration',False,'a private name'),('Local storage',True,str(self.root))])
        self.assertNotIn('private',report)
        self.assertNotIn(str(self.root),report)
        self.assertIn('Check required',report)
        self.assertIn('Local storage | OK',report)

class RecordingRecovery(unittest.TestCase):
    def setUp(self):
        import projects27
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(studio,'CACHE',self.root/'Cache'))
        self.path=self.root/'Lesson.osavatar'
        self.revision=projects27.save(self.path,studio.Job(studio.SAMPLE,presenter=studio.FIRST_HEAD))
        self.doc=projects27.open_project(self.path)
        self.folder=self.doc.job.recording.folder

    def test_reopen_repairs_missing_or_changed_recording_without_synthesis(self):
        import projects27
        with patch.object(studio,'narration',side_effect=AssertionError('no synthesis')):
            for name in projects27.AUDIO:
                with self.subTest(name=name):
                    p=self.folder/name
                    original=p.read_bytes()
                    if name=='voice.wav':p.write_bytes(b'broken')
                    else:p.unlink()
                    recovered=projects27.open_project(self.path)
                    self.assertEqual(recovered.revision,self.revision)
                    self.assertEqual(recovered.job.recording.folder,self.folder)
                    self.assertEqual(p.read_bytes(),original)
                    self.doc.job.recording.verify()
            projects27.open_project(self.path)
        backups=list(self.folder.parent.glob('damaged-*'))
        self.assertEqual(len(backups),2)
        self.assertTrue(any((d/'voice.wav').read_bytes()==b'broken' for d in backups))

    def test_unexpected_files_are_left_alone(self):
        import projects27
        extra=self.folder/'keep.txt'
        extra.write_text('keep')
        (self.folder/'timing.json').unlink()
        with self.assertRaisesRegex(ValueError,'Unexpected files'):
            projects27.open_project(self.path)
        self.assertEqual(extra.read_text(),'keep')
        self.assertFalse(list(self.folder.parent.glob('damaged-*')))

    def test_damaged_source_cannot_replace_cache(self):
        import projects27
        from zipfile import ZipFile
        with ZipFile(self.path) as z:parts={n:z.read(n) for n in z.namelist()}
        dest=self.folder/'voice.wav'
        dest.write_bytes(b'previous')
        for changes in ({'voice.wav':b'broken'},{'project.json':b'{}'}):
            bad=self.root/'bad.osavatar'
            with ZipFile(bad,'w') as z:
                for n,v in {**parts,**changes}.items():z.writestr(n,v)
            with self.assertRaises(ValueError):projects27.open_project(bad)
            self.assertEqual(dest.read_bytes(),b'previous')
        self.assertFalse(list(self.folder.parent.glob('damaged-*')))

    def test_reject_ambiguous_project_fields(self):
        import projects27
        from zipfile import ZipFile
        with ZipFile(self.path) as z:data=json.loads(z.read('project.json'))
        for change in ({'speed':True},{'version':True},{'media':{'voice.wav':[],'timing.json':None}}):
            with self.assertRaises(ValueError):projects27.check({**data,**change})
