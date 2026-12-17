# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import json,os,re,threading,unittest
import scorm31 as lms,studio20 as studio,runner12,projects27,web30

class Package(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(studio,'CACHE',self.root/'cache'))
        self.doc=projects27.open_project(Path('Examples/Active_Listening.osavatar'))
        self.deck=self.doc.deck
        self.meta=runner12.validate(self.doc.job.recording.folder)[0]
        self.out=self.root/'lesson.zip'
        self.movie=self.root/'video.mp4'
        self.movie.write_bytes(b'test video bytes')
        self.cancel=threading.Event()

    def test_formats(self):
        for name,version in lms.VERSIONS.items():
            with self.subTest(name=name):
                archive=self.root/(version+'.zip')
                lms.pack(archive,self.movie,self.deck,self.meta,lms.Options(version),self.cancel)
                with ZipFile(archive) as z:
                    self.assertIsNone(z.testzip())
                    root=ET.fromstring(z.read('imsmanifest.xml'))
                    self.assertEqual(root.find('.//{*}schemaversion').text,version if version=='1.2' else '2004 4th Edition')
                    res=root.find('.//{*}resource')
                    self.assertEqual(root.find('.//{*}item').get('identifierref'),res.get('identifier'))
                    self.assertEqual(res.get('href'),'index.html')
                    suffix='scormtype' if version=='1.2' else 'scormType'
                    self.assertTrue(any(k.endswith('}'+suffix) and v=='sco' for k,v in res.attrib.items()))
                    self.assertEqual(z.read('lesson.mp4'),self.movie.read_bytes())
                    self.assertEqual(z.read('captions.vtt').count(b'-->'),5)
                    self.assertNotIn(b'voice.wav',z.read('index.html'))
                    self.assertIn(b'progressMessage',z.read('index.html'))
                    self.assertIn(b'src',z.read('index.html'))
                    self.assertIn(b'lesson.mp4',z.read('index.html'))
                    self.assertEqual(len(z.namelist()),5)
                    self.assertEqual(root.find('.//{*}deliveryControls') is not None,version=='2004')

    def test_title_and_controls(self):
        text='Research & "Feedback" </script><script>alert(1)</script> @@MOVIE@@'
        self.deck['course']=text
        self.deck['cards'][0]['title']=text
        keys=set()
        for percent in [75,90,100,None]:
            files=lms.prepare_files(self.deck,self.meta,lms.Options('1.2',percent))
            self.assertEqual(ET.fromstring(files['imsmanifest.xml']).find('.//{*}title').text,text)
            self.assertNotIn(b'<script>alert',files['index.html'])
            payload=re.search(br'id="lesson" type="application/json">([^<]+)</script>',files['index.html']).group(1)
            tracking=json.loads(payload)['tracking']
            self.assertEqual(tracking['percent'],percent)
            keys.add(tracking['id'])
        self.assertEqual(len(keys),4)

    def test_previous_export_unchanged(self):
        self.out.write_bytes(b'previous')
        with patch.object(studio,'create',side_effect=AssertionError):
            with self.assertRaises(FileExistsError):
                lms.create(self.doc.job,self.out,print,self.cancel,self.deck,lms.Options())
            self.assertEqual(self.out.read_bytes(),b'previous')
            for args in [('1.3',90),('2004',12)]:
                with self.assertRaises(ValueError):lms.Options(*args)

    def test_verification_detects_different_movie(self):
        lms.pack(self.out,self.movie,self.deck,self.meta,lms.Options(),self.cancel)
        self.movie.write_bytes(b'different')
        with self.assertRaises(ValueError):lms.verify(self.out,self.movie,self.cancel)

    def test_cancel_cleanup(self):
        def fake(job,movie,notify,cancel,lesson):
            movie.write_bytes(self.movie.read_bytes())
            return self.doc.job.recording.folder
        def stop(text,value):
            if value>=96:self.cancel.set()
        before=set(self.root.iterdir())
        with patch.object(studio,'create',side_effect=fake):
            with self.assertRaises(runner12.Cancelled):
                lms.create(self.doc.job,self.out,stop,self.cancel,self.deck,lms.Options())
        self.assertEqual(set(self.root.iterdir()),before)

    @unittest.skipUnless(os.name=='nt','Windows dialog')
    def test_dialog(self):
        import avatar20,lesson_editor26,publish31,lessons26,gc
        from PIL import Image
        gc.collect()
        root=avatar20.tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app=avatar20.Window(root)
        lines=lessons26.lines(self.doc.job.text)
        editor=lesson_editor26.Editor(app,lines,Image.new('RGB',(262,325)),self.deck)
        editor.win.withdraw()
        panel=publish31.Publish(editor)
        panel.win.withdraw()
        self.assertEqual(panel.format.get(),'SCORM 1.2')
        panel.rule.set('Learner selects Mark complete')
        panel.format.set('SCORM 2004 (4th edition)')
        self.assertIn('transcript',panel.hint.cget('text'))
        panel.confirm()
        self.assertEqual(panel.result,lms.Options('2004',None))
        self.assertIsNone(editor.result)
        editor.close()

if __name__=='__main__':unittest.main()
