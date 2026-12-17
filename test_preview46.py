# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import json,threading,unittest,wave
from tempfile import TemporaryDirectory
from unittest.mock import patch
from dataclasses import replace
import clips46 as clips,studio20 as studio,projects27

class Segments(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(studio,'CACHE',self.root/'cache'))
        self.job=studio.Job('One.\nTwo.\n\nThree.\nFour.',presenter=studio.FIRST_HEAD,
            cues=((2,'Two!',250,'Emphasized'),(3,'Three!',1500,'Softer')))
        self.cancel=threading.Event()
        self.dest=self.root/'Results'
        self.events=[]
    def progress(self,*args):self.events.append(args)
    def test_grouping(self):
        parts=clips.plan(self.job,'At blank lines')
        self.assertEqual([(part.first,part.last) for part in parts],[(1,2),(3,4)])
        self.assertEqual(parts[0].job.cues,(self.job.cues[0],))
        self.assertEqual(parts[1].job.cues,((1,'Three!',1500,'Softer'),))
        for mode in clips.MODES:
            seq=clips.plan(self.job,mode)
            self.assertEqual('\n'.join(p.job.text for p in seq),self.job.script())
        self.assertEqual(len(clips.plan(self.job,'Every caption')),4)
        with self.assertRaises(ValueError):clips.plan(replace(self.job,imported=Path('test.wav')),'At blank lines')
        with self.assertRaises(ValueError):clips.plan(replace(self.job,text=''),'Every caption')
    def test_targets(self):
        job=studio.Job('\n'.join(['message '*50]*6),speed=1.)
        parts=clips.plan(job,'About 1 minute')
        self.assertEqual([c.last for c in parts],[2,4,6])
        self.assertEqual([c.last for c in clips.plan(job,'About 2 minutes')],[5,6])
        self.assertEqual(len(clips.plan(job,'About 3 minutes')),1)
        self.assertEqual(len(clips.plan(replace(job,text='word '*950),'About 1 minute')),1)
    def test_projects(self):
        clips.export(self.job,'At blank lines','project',self.dest,self.progress,self.cancel,'Presenter')
        records=json.loads((self.dest/'Keep private/Clips.json').read_text())
        self.assertEqual(len(records),2)
        master=projects27.open_project(self.dest/'Keep private/Editable/Full script.osavatar')
        self.assertEqual(master.job,self.job)
        second=projects27.open_project(self.dest/records[1]['project'])
        self.assertEqual(second.description,'Presenter')
        self.assertEqual(second.job.script(),'Three.\nFour.')
        self.assertEqual(second.job.cues,((1,'Three!',1500,'Softer'),))
        self.assertEqual(self.events[-1][1],100)
        with self.assertRaises(FileExistsError):
            clips.export(self.job,'Every caption','project',self.dest,self.progress,self.cancel)
    def test_reuse_narration(self):
        job=studio.Job(studio.SAMPLE,presenter=studio.FIRST_HEAD)
        src=studio.available_audio(job)
        clips.export(job,'Every caption','project',self.dest,self.progress,self.cancel)
        data=json.loads((src/'timing.json').read_text('utf8'))
        for i,c in enumerate(data['captions'],1):
            doc=projects27.open_project(self.dest/f'Keep private/Editable/Clip {i:02}.osavatar')
            self.assertTrue(doc.job.recording.matches(doc.job))
            sound=doc.job.recording.verify()
            with wave.open(str(src/'voice.wav')) as a,wave.open(str(sound/'voice.wav')) as b:
                a.setpos(round(c['start']*24000))
                b.setpos(7200)
                n=round((c['end']-c['start'])*24000)
                self.assertEqual(a.readframes(n),b.readframes(n))
            meta=json.loads((sound/'timing.json').read_text())
            self.assertEqual(meta['captions'][0]['start'],.3)
            self.assertTrue(all(p['line']==0 for p in meta['phonemes']))
    def test_cancellation_and_failure(self):
        def cancel(msg,n):
            if n>0:self.cancel.set()
        with self.assertRaises(studio.runner12.Cancelled):
            clips.export(self.job,'Every caption','project',self.dest,cancel,self.cancel)
        self.assertFalse(self.dest.exists())
        self.cancel.clear()
        with patch('bridge32.render',side_effect=ValueError('test')),self.assertRaisesRegex(ValueError,'Clip 1 of 4'):
            clips.export(self.job,'Every caption','mp4',self.dest,self.progress,self.cancel)
        self.assertFalse(self.dest.exists())
    def test_editor(self):
        import avatar20,tkinter as tk,clips_ui46
        w=tk.Tk()
        w.withdraw()
        self.addCleanup(w.destroy)
        app=avatar20.Window(w)
        app.apply_project(self.job,None,None,None,True)
        original=app.project_state()
        window=clips_ui46.show(app)
        window.win.withdraw()
        window.mode.set('At blank lines')
        self.assertEqual(len(window.tree.get_children()),2)
        window.mode.set('Every caption')
        self.assertEqual(len(window.tree.get_children()),4)
        window.win.destroy()
        self.assertEqual(app.project_state(),original)
        app.imported=Path('locked.wav')
        app.set_busy(False)
        self.assertEqual(app.export_menu.entrycget('Split into clips...','state'),'disabled')

