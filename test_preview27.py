# SPDX-License-Identifier: Apache-2.0
import json,os,shutil,threading,unittest
from pathlib import Path
from dataclasses import replace
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
import studio20 as studio, projects27 as projects, project_ui27 as ui, lessons26 as lessons
from compare_v8 import audio_hash
from test_author21 import ARCHIVE

class Projects(unittest.TestCase):
    def setUp(self):
        self.root=self.enterContext(TemporaryDirectory())
        self.root=Path(self.root)
        self.enterContext(patch.object(studio,'CACHE',self.root/'cache'))
        self.file=self.root/'project.osavatar'
        self.job=studio.Job(studio.SAMPLE,presenter='Studio 09',style='Conversational')
        self.lines=lessons.lines(self.job.text)
        self.cards=lessons.initial(self.lines)
        self.cards['cards'][1].update(title='What did you notice?')

    def test_roundtrip(self):
        first=projects.save(self.file,self.job,self.cards)
        doc=projects.open_project(self.file)
        self.assertEqual(doc.revision,first)
        self.assertEqual(projects.settings(doc.job,doc.deck),projects.settings(self.job,self.cards))
        self.assertTrue(doc.job.recording.matches(doc.job))
        self.assertEqual(doc.job.recording.folder.joinpath('voice.wav').read_bytes(),Path('build/v9/listen/voice.wav').read_bytes())
        self.assertTrue(doc.job.recording.matches(replace(doc.job,style='Expressive',presenter='Studio 02')))
        for changed in (dict(text='New'),dict(speed=.80),dict(voice='Michael')):
            self.assertFalse(doc.job.recording.matches(replace(doc.job,**changed)))
        self.assertTrue(projects.open_project(self.file).job.recording.verify().exists())
        with ZipFile(self.file) as z:
            self.assertEqual(set(z.namelist()),{'project.json','timing.json','voice.wav'})
            self.assertNotIn(str(self.root),z.read('project.json').decode('utf8'))

    def test_draft_and_conflict(self):
        job=studio.Job('This is an unfinished draft.\n\n  With more to come.',speed=1.20)
        deck=lessons.initial(lessons.lines(job.text))
        deck['cards'][0]['title']=''
        with patch.object(studio,'narration',side_effect=AssertionError('should not synthesize')):
            key=projects.save(self.file,job,deck)
        self.assertIsNone(projects.open_project(self.file).job.recording)
        self.assertEqual(projects.open_project(self.file).deck,deck)
        with self.assertRaises(FileExistsError):projects.save(self.file,self.job)
        second=projects.save(self.file,replace(job,text='Updated'),None,key)
        self.assertNotEqual(second,key)
        with self.assertRaisesRegex(ValueError,'changed on disk'):
            projects.save(self.file,job,None,key)
        self.assertEqual(projects.open_project(self.file).job.text,'Updated')

    def test_missing_presenter(self):
        projects.save(self.file,self.job,self.cards)
        with patch.dict(studio.PRESENTERS,{},clear=True):
            self.assertFalse(projects.open_project(self.file).presenter_ok)

    def test_bad_inputs(self):
        projects.save(self.file,self.job,self.cards)
        with ZipFile(self.file) as z:raw={n:z.read(n) for n in z.namelist()}
        for i,edits in enumerate([{'extra':b''},{'voice.wav':b'bad'},
                      {'timing.json':b'{}'},{'project.json':b'{"version":2}'}]):
            bad=self.root/f'bad{i}.osavatar'
            with ZipFile(bad,'x') as z:
                for n,data in {**raw,**edits}.items():z.writestr(n,data)
            with self.assertRaises(ValueError):projects.open_project(bad)
        doc=projects.open_project(self.file)
        (doc.job.recording.folder/'voice.wav').write_bytes(b'damaged')
        with self.assertRaisesRegex(ValueError,'recording changed'):studio.available_audio(doc.job)

    @unittest.skipUnless(ARCHIVE.is_dir(),'local Author trial')
    def test_author_standalone(self):
        import author21
        original=next(ARCHIVE.glob('017925c3*.wav'))
        with TemporaryDirectory() as trial:
            copy=Path(trial)/'take.wav'
            for suffix in ('.wav','.json'):shutil.copyfile(original.with_suffix(suffix),copy.with_suffix(suffix))
            voice,info=author21.prepare(copy,Path(trial)/'cache')
            text='\n'.join(c['text'] for c in info['captions'])
            job=replace(self.job,text=text,imported=copy)
            projects.save(self.file,job)
        self.assertFalse(copy.exists())
        with patch.object(studio,'CACHE',self.root/'fresh'),patch.object(author21,'prepare',side_effect=AssertionError('external dependency')):
            doc=projects.open_project(self.file)
            src=studio.narration(doc.job,lambda *args:None,threading.Event())
            self.assertEqual((src/'voice.wav').read_bytes(),original.read_bytes())
            self.assertEqual(json.loads((src/'timing.json').read_text('utf8')),info)
            projects.save(self.root/'copy.osavatar',doc.job)

    def test_anchors(self):
        updated=self.lines[:1]+['New line']+self.lines[1:]
        self.assertEqual([q['line'] for q in ui.realign(self.lines,updated,self.cards)['cards']],[1,3,4,5,6])
        self.assertEqual(ui.realign(self.lines,['New first line']+self.lines[1:],self.cards),self.cards)
        self.assertIsNone(ui.realign(self.lines,['Too short'],self.cards))
        self.assertEqual(self.cards['cards'][1]['line'],2)

    def window(self):
        import avatar20
        root=avatar20.tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app=avatar20.Window(root)
        root.update()
        return app

    @unittest.skipUnless(os.name=='nt' and 'Studio 09' in studio.PRESENTERS,'local Tk app')
    def test_project_menu(self):
        from lesson_editor26 import Editor
        import avatar20
        app=self.window()
        app.presenter.set('Studio 09')
        app.mode.set('Conversational')
        with patch.object(ui.filedialog,'asksaveasfilename',return_value=str(self.file)), \
             patch.object(ui.filedialog,'askopenfilename',return_value=str(self.file)), \
             patch.object(ui.messagebox,'showerror') as error:
            editor=Editor(app,self.lines,avatar20.portrait('Studio 09'),self.cards)
            editor.win.withdraw()
            editor.title.set('Watch for this')
            editor.save_project()
            editor.close()
            self.assertTrue(self.file.exists(),error.call_args)
            self.assertTrue(app.can_leave())
            app.new_project()
            self.assertEqual(app.current_job().text,'')
            app.open_project()
            self.assertFalse(error.called,error.call_args)
            self.assertEqual(app.current_cards(self.lines)['cards'][0]['title'],'Watch for this')
            self.assertEqual(app.current_job().presenter,'Studio 09')
            self.assertEqual(app.mode.get(),'Conversational')
            self.assertTrue(app.current_job().recording)
            app.text.insert('end',' Edited')
            with patch.object(ui.messagebox,'askyesnocancel',return_value=None):
                app.new_project()
                self.assertIn('Edited',app.current_job().text)
            self.assertTrue(app.save_project())
            self.assertEqual(projects.open_project(self.file).deck['cards'][0]['title'],'Watch for this')
            self.assertIsNone(projects.open_project(self.file).job.recording)

    @unittest.skipUnless(os.name=='nt' and 'Studio 09' in studio.PRESENTERS,'local Tk app')
    def test_open_rejects_damaged_data_without_losing_script(self):
        app=self.window()
        self.file.write_bytes(b'no data')
        with patch.object(ui.filedialog,'askopenfilename',return_value=str(self.file)),patch.object(ui.messagebox,'showerror') as error:
            app.open_project()
            self.assertTrue(error.called)
        self.assertEqual(app.current_job().text,studio.SAMPLE)
        self.assertIsNone(app.project_file)

if __name__=='__main__':unittest.main()
