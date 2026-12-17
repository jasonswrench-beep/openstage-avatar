# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch
from tempfile import TemporaryDirectory
import unittest
import speech45 as speech,studio20 as studio,projects27

class ReadingTests(unittest.TestCase):
    def setUp(self):
        self.text='Intro.\n\nWelcome to OpenStage.\nConclusion.'
        self.cues=((2,'Welcome to Open Stage.',750,'Emphasized'),)
        self.job=studio.Job(self.text,cues=self.cues)

    def test_attached_to_caption(self):
        rules=speech.restore(self.text,self.cues)
        self.assertEqual(speech.collect(self.text,rules),self.cues)
        self.assertEqual(speech.collect('New.\n'+self.text,rules)[0][0],3)
        self.assertEqual(speech.collect(self.text.replace('OpenStage','Avatar'),rules),())
        self.assertEqual(speech.collect(self.text+'\nWelcome to OpenStage.',rules),())
        repeated='Repeat.\nRepeat.'
        cues=((2,'Repeat again.',1000,'Softer'),)
        self.assertEqual(speech.collect(repeated,speech.restore(repeated,cues)),cues)

    def test_preview(self):
        sample=speech.single(self.job,2)
        self.assertEqual(sample.cues,((1,*self.cues[0][1:]),))
        self.assertEqual(sample.text,'Welcome to OpenStage.')
        self.assertEqual(speech.single(self.job,1).cues,())

    def test_validation(self):
        for rows in [[[False,'read',0,'Normal']],[[1,'bad\nline',0,'Normal']],
                [[1,'word',190,'Other']],[[3,'word',15000,'Normal']],[[9,'text',500,'Normal']],
                [[1,'',190,'Normal']],self.cues*2,{'bad':0}]:
            with self.subTest(rows=rows),self.assertRaises(ValueError):speech.checked(rows,self.text)
        with self.assertRaises(ValueError):speech.checked(self.cues,self.text,True)

    def test_script_only_save(self):
        with TemporaryDirectory() as d,patch.object(studio,'CACHE',Path(d)/'cache'):
            path=Path(d)/'rehearsal.osavatar'
            projects27.save(path,self.job)
            saved=projects27.open_project(path)
            self.assertEqual(saved.job.cues,self.job.cues)
            self.assertEqual(saved.job.text,self.text)
            self.assertIsNone(saved.job.recording)
            self.assertNotEqual(studio.narration_dir(saved.job),studio.narration_dir(replace(self.job,cues=())))

    def test_desktop(self):
        import tkinter as tk,avatar20,reading_ui45
        w=tk.Tk()
        w.withdraw()
        self.addCleanup(w.destroy)
        app=avatar20.Window(w)
        app.apply_project(self.job,None,None,None,True)
        self.assertEqual(app.current_job().cues,self.cues)
        self.assertEqual(app.project_state(),app.saved_state)
        app.text.mark_set('insert','3.1')
        dialog=reading_ui45.edit(app)
        self.assertEqual(dialog.index,2)
        self.assertEqual(dialog.style.get(),'Emphasized')
        self.assertEqual(dialog.pause.get(),'0.75 s')
        dialog.load(speech.DEFAULT)
        dialog.apply()
        self.assertFalse(app.current_job().cues)
        self.assertNotEqual(app.project_state(),app.saved_state)
        app.cancel_checkpoint()

