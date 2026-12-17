# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import os,threading,time,unittest,wave
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import avatar20 as ui,lesson_editor26 as editor,lessons26 as lessons
import player30,projects27,rehearsal30 as r,runner12,studio20 as studio

SAMPLE=Path('Examples/Active_Listening.osavatar')

class Timing(unittest.TestCase):
    def setUp(self):
        self.tmp=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(studio,'CACHE',self.tmp))
        self.doc=projects27.open_project(SAMPLE)
        self.job=self.doc.job
        self.deck=self.doc.deck

    def test_clock(self):
        src,t=r.prepare(self.job,self.deck,lambda *_:None,threading.Event())
        self.assertEqual(t.frames,563)
        self.assertEqual(t.marks,[0,120,236,346,471])
        for i,n in enumerate(t.marks):
            self.assertEqual(t.card(t.frame(n/30)),i)
            if i:self.assertEqual(t.card(n-1),i-1)
        self.assertEqual(t.frame(t.duration),562)
        self.assertEqual(t.caption(.299),'')
        self.assertEqual(t.caption(.3),t.cues[0]['text'])
        self.assertEqual(t.caption(3.8),'')
        self.assertEqual(t.caption(3.99),t.cues[1]['text'])
        self.assertEqual(t.stop(4),18.75)
        self.assertEqual(r.stamp(69.25),'1:09.25')

    def test_preflight(self):
        with patch.object(studio,'narration',side_effect=AssertionError('early narration')):
            event=threading.Event()
            event.set()
            with self.assertRaises(runner12.Cancelled):r.prepare(self.job,self.deck,print,event)
            self.deck['cards'][0]['title']=''
            with self.assertRaises(ValueError):r.prepare(self.job,self.deck,print,threading.Event())

    @unittest.skipUnless(os.name=='nt','Windows clock')
    def test_sound(self):
        path=self.tmp/'silent sample.wav'
        with wave.open(str(path),'wb') as w:
            w.setparams((1,2,24000,24000,'NONE',''))
            w.writeframes(bytes(48000))
        try:sound=r.Sound(path)
        except OSError as exc:self.skipTest(str(exc))
        try:
            self.assertEqual(sound.length,1000)
            self.assertTrue(sound.play(.25,.85))
            time.sleep(.12)
            self.assertTrue(.25<=sound.position()<=.85)
            sound.stop()
            self.assertIsNone(sound.position())
            self.assertFalse(sound.play(1.,1.))
        finally:sound.close()

@unittest.skipUnless(os.name=='nt' and 'Studio 09' in studio.PRESENTERS,'local preview with Studio 09')
class Preview(unittest.TestCase):
    def setUp(self):
        import gc
        gc.collect()
        self.root=ui.tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.errors=[]
        self.root.report_callback_exception=lambda *args:self.errors.append(args)
        self.app=ui.Window(self.root)
        self.doc=projects27.open_project(SAMPLE)
        self.app.apply_project(self.doc.job,self.doc.deck,SAMPLE,self.doc.revision,True)
        self.lines=lessons.lines(self.doc.job.text)
        self.editor=editor.Editor(self.app,self.lines,ui.portrait('Studio 09'),self.doc.deck)
        self.editor.win.withdraw()
        self.editor.line=2
        self.editor.show()
        self.root.update()

    def wait(self,condition,timeout=60):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline and not condition():
            self.root.update()
            if self.errors:raise self.errors[0][1]
            time.sleep(.01)
        self.assertTrue(condition())
        self.root.update()
        if self.errors:raise self.errors[0][1]

    def launch(self):
        p=player30.Player(self.editor,self.app.current_job(),self.editor.data())
        p.win.withdraw()
        self.wait(lambda:not p.busy)
        self.assertIsNotNone(p.timeline,p.message.cget('text'))
        return p

    def test_rehearse(self):
        p=self.launch()
        self.assertEqual(p.index,1)
        self.assertEqual(p.position,4)
        p.step(-1)
        self.assertEqual(p.index,0)
        p.step(1)
        self.assertEqual(p.index,1)
        p.mute.set(True)
        p.toggle()
        self.wait(lambda:p.position>4.12)
        p.toggle()
        self.assertFalse(p.playing)
        p.jump(4)
        p.press(SimpleNamespace(x=8))
        p.release(SimpleNamespace(x=8))
        self.assertEqual(p.position,0)
        p.jump(2)
        p.play_card()
        p.origin=time.monotonic()-p.until-.05
        self.wait(lambda:not p.playing)
        self.assertEqual(p.index,2)
        self.assertEqual(p.timeline.frame(p.position),345)
        p.close()
        self.assertEqual(self.editor.line,2)
        self.assertEqual(self.editor.data(),self.doc.deck)

    def test_animation(self):
        p=self.launch()
        p.animate()
        self.wait(lambda:not p.busy,120)
        self.assertIsNotNone(p.frames,p.message.cget('text'))
        self.assertEqual(len(p.frames.offsets)-1,563)
        first=p.frames.get(0)
        self.assertNotEqual(first.tobytes(),p.frames.get(35).tobytes())
        for i in range(5):
            p.jump(i)
            self.assertEqual(p.index,i)
        p.cc.set(False)
        p.redraw()
        self.assertFalse(p.caption.cget('text'))
        p.mute.set(True)
        p.toggle()
        self.wait(lambda:p.position>16.2)
        p.close()
        self.assertTrue(p.frames.data.closed)
        self.assertIsNone(p.timer)

    def test_cancel(self):
        def render(job,folder,t,notify,cancel):
            cancel.wait(3)
            studio.ensure_active(cancel)
        with patch.object(r,'animate',side_effect=render):
            p=self.launch()
            p.animate()
            p.stop_work()
            self.wait(lambda:not p.busy)
            self.assertIsNone(p.frames)
            self.assertEqual(p.index,1)
            p.animate()
            p.close()
            self.wait(lambda:not p.win.winfo_exists())
            self.assertTrue(self.editor.win.winfo_exists())

    def test_missing_audio(self):
        with patch.object(r,'Sound',side_effect=OSError('No device')):
            p=self.launch()
            self.assertTrue(p.mute.get())
            self.assertIn('Audio unavailable',p.message.cget('text'))
            p.toggle()
            self.wait(lambda:p.position>4.1)
            p.close()

    def test_return_to_current_card(self):
        self.editor.title.set('Changed headline')
        p=self.launch()
        p.jump(3)
        p.edit.invoke()
        self.assertEqual(self.editor.line,4)
        self.assertEqual(self.editor.cards[2]['title'],'Changed headline')

if __name__=='__main__':unittest.main()
