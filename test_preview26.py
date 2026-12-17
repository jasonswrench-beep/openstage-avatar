# SPDX-License-Identifier: Apache-2.0
from copy import deepcopy
import json,os,subprocess as sp,threading,time,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import lessons26 as model, lesson13, studio20 as studio, runner12, bench
from compare_v8 import audio_hash

SAMPLE=model.lines(studio.SAMPLE)
SPEAKER=Path('build/v25/short')
LESSON=Path('OpenStage_26_Listening.mp4')

class Lessons(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.deck=model.initial(SAMPLE)

    def test_demos(self):
        for name,n in [('Listening',5),('Feedback',9)]:
            captions=model.lines(Path(name+'.txt').read_text('utf-8-sig'))
            data=model.initial(captions)
            model.validate(data,captions)
            self.assertEqual(len(data['cards']),n)
        user=model.initial(['A question?','Another line.'])
        model.validate(user,['A question?','Another line.'])
        self.assertEqual(len(user['cards']),1)
        self.assertEqual(user['cards'][0]['title'],'A question?')

    def test_save_open(self):
        path=self.root/'deck.json'
        model.save(path,self.deck,SAMPLE)
        self.assertEqual(model.read(path,SAMPLE)['cards'],self.deck['cards'])
        self.assertNotIn('A teammate says',path.read_text('utf8'))
        with self.assertRaisesRegex(ValueError,'narration has changed'):model.read(path,SAMPLE[::-1])
        with self.assertRaises(FileExistsError):model.save(path,self.deck,SAMPLE)
        self.assertEqual(model.lines('  A\n  \n B '),['A','B'])

    def test_bad_cards(self):
        for changes in [dict(line=True),dict(line=2),dict(title=''),dict(section=''),
                        dict(title='p'*360),dict(steps='steps'),dict(steps=[1]),dict(steps=['A']*5)]:
            d=deepcopy(self.deck)
            d['cards'][0].update(changes)
            with self.subTest(changes=changes),self.assertRaises(ValueError):model.validate(d,SAMPLE)
        for value in [None,{},dict(course='Title',cards=[123]),dict(course='Title',cards=[])]:
            with self.assertRaises(ValueError):model.validate(value,SAMPLE)

    def test_timing(self):
        m=runner12.validate(Path('build/v9/listen'))[0]
        self.assertEqual(model.check_timing(self.deck,SAMPLE,m),[0,120,236,346,471])
        with self.assertRaisesRegex(ValueError,'different captions'):model.check_timing(self.deck,SAMPLE[::-1],m)
        m['captions'][1]['start']=.001
        with self.assertRaisesRegex(ValueError,'same frame'):model.check_timing(self.deck,SAMPLE,m)

    def test_validation_before_render(self):
        self.deck['cards'][-1]['section']=''
        with patch.object(studio,'narration',side_effect=AssertionError('early synthesis')),self.assertRaises(ValueError):
            studio.create(studio.Job(studio.SAMPLE),self.root/'bad.mp4',print,threading.Event(),self.deck)
        self.assertFalse(list(self.root.iterdir()))

    @unittest.skipUnless(os.name=='nt','Windows app')
    def test_script_copy(self):
        import avatar20 as ui
        root=ui.tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app=ui.Window(root)
        text='How did it feel?\n\n“It helped.”'
        app.text.replace('1.0','end',text)
        out=self.root/'Script.txt'
        with patch.object(ui.filedialog,'asksaveasfilename',return_value=str(out)), \
             patch.object(ui.messagebox,'showerror') as error:
            app.save_text()
            self.assertFalse(error.called)
            app.text.replace('1.0','end','Changed')
            app.save_text()
            self.assertTrue(error.called)
            self.assertEqual(out.read_text('utf8'),text)
        app.text.delete('1.0','end')
        with patch.object(ui.filedialog,'askopenfilename',return_value=str(out)):
            app.open_text()
            self.assertEqual(app.text.get('1.0','end-1c'),text)

    def test_author_lesson(self):
        from test_author21 import ARCHIVE
        import author21
        source=next(ARCHIVE.glob('017925c3*.wav'),None)
        if not source or 'Studio 03' not in studio.PRESENTERS:self.skipTest('requires local Author project')
        unchanged=[runner12.digest(p) for p in (source,source.with_suffix('.json'))]
        folder,meta=author21.prepare(source,studio.CACHE)
        text='\n'.join(c['text'] for c in meta['captions'])
        deck=model.initial(model.lines(text))
        deck['cards'].append(dict(line=2,section='Audience',title='Who needs the message?'))
        job=studio.Job(text,presenter='Studio 03',imported=source)
        target=self.root/'author.mp4'
        take=studio.create(job,target,lambda *args:None,threading.Event(),deck)
        self.assertEqual(audio_hash(target),audio_hash(take/'speaker.mp4'))
        self.assertEqual([runner12.digest(p) for p in (source,source.with_suffix('.json'))],unchanged)

    @unittest.skipUnless(SPEAKER.is_dir(),'local reference take')
    def test_cancel(self):
        cancel=threading.Event()
        def stop(*args):cancel.set()
        with self.assertRaises(runner12.Cancelled):
            lesson13.export(SPEAKER,self.deck,self.root/'test.mp4',cancel,stop)
        self.assertFalse(list(self.root.iterdir()))
        output=self.root/'old.mp4'
        output.write_bytes(b'older')
        with self.assertRaises(FileExistsError):lesson13.export(SPEAKER,self.deck,output)
        self.assertEqual(output.read_bytes(),b'older')

    @unittest.skipUnless(LESSON.is_file(),'requires lesson export')
    def test_movie(self):
        streams=bench.check(LESSON,18.75,30,563)
        self.assertEqual([streams['video'][k] for k in ['width','height']],[1920,1080])
        self.assertIn('subtitle',streams)
        self.assertEqual(audio_hash(LESSON),audio_hash(SPEAKER/'speaker.mp4'))
        chapters=json.loads(sp.check_output(['ffprobe','-v','error','-show_chapters','-of','json',LESSON]))['chapters']
        self.assertEqual([c['tags']['title'] for c in chapters],[c['section'] for c in self.deck['cards']])

    @unittest.skipUnless(os.name=='nt' and 'Studio 09' in studio.PRESENTERS,'local Tk app')
    def test_editor(self):
        import avatar20 as ui,lesson_editor26 as panel
        root=ui.tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app=ui.Window(root)
        app.presenter.set('Studio 09')
        made=[]
        editor=panel.Editor
        def capture(*args):
            w=editor(*args)
            w.win.withdraw()
            made.append(w)
            return w
        def test_edit(win):
            w=made[-1]
            w.list.selection_clear(0,'end')
            w.list.selection_set(1)
            w.select()
            self.assertEqual(w.active,2)
            with patch.object(panel.messagebox,'askyesno',return_value=True):w.toggle_card()
            self.assertEqual(len(w.cards),4)
            self.assertEqual(w.active,1)
            w.toggle_card()
            self.assertEqual(w.active,2)
            w.section.set('Tone')
            w.title.set('What did you hear?')
            w.kind.set('Numbered steps')
            w.body.delete('1.0','end')
            w.body.insert('1.0','Frustration\nRelief')
            w.render()
            self.assertTrue(w.photo)
            w.close()
        def test_reopen(win):
            w=made[-1]
            self.assertEqual(w.cards[2]['steps'],['Frustration','Relief'])
            w.export()
        with patch.object(panel,'Editor',side_effect=capture),patch.object(root,'wait_window',side_effect=test_edit) as wait, \
             patch.object(app,'start') as start,patch.object(panel.messagebox,'showerror') as error:
            app.edit_lesson()
            start.assert_not_called()
            wait.side_effect=test_reopen
            app.edit_lesson()
            self.assertFalse(error.called,error.call_args)
            self.assertEqual(start.call_args.args[1]['cards'][1]['section'],'Tone')
            self.assertEqual(model.lines(app.text.get('1.0','end')),SAMPLE)
            app.set_busy(True)
            self.assertEqual(app.lesson['state'],'disabled')
            app.set_busy(False)
            self.assertEqual(app.lesson['state'],'normal')

    @unittest.skipUnless('Studio 09' in studio.PRESENTERS and LESSON.is_file(),'local cached recording')
    def test_desktop_export_reuses_take(self):
        import avatar20 as ui
        root=ui.tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app=ui.Window(root)
        app.presenter.set('Studio 09')
        app.dir=self.root
        out=self.root/'edited.mp4'
        self.deck['cards']=self.deck['cards'][:1]
        self.deck['cards'][0]['section']='Ask & listen'
        with patch.object(ui.filedialog,'asksaveasfilename',return_value=str(out)), \
             patch.object(ui.messagebox,'showerror') as error:
            app.start(False,self.deck)
            deadline=time.monotonic()+150
            while app.busy and time.monotonic()<deadline:root.update();time.sleep(.05)
            self.assertFalse(app.busy)
            self.assertFalse(error.called,error.call_args)
            self.assertEqual(app.last,out)
            self.assertEqual(audio_hash(out),audio_hash(LESSON))
            marks=json.loads(sp.check_output(['ffprobe','-v','error','-show_chapters','-of','json',out]))['chapters']
            self.assertEqual([m['tags']['title'] for m in marks],['Ask & listen'])

if __name__=='__main__':unittest.main()
