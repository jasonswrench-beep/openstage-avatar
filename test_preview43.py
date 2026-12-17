# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import json,tkinter as tk,unittest
from PIL import Image, ImageDraw
from test_preview24 import MARKS
import avatar20,backdrop43,bridge32,framing42 as f,portable33,portrait_editor24
import portraits24 as p,projects27,studio20 as studio,workspace41 as ui

def sample():
    return Image.new('RGB',(1792,2688),(180,150,120))

class Portrait(unittest.TestCase):
    def test_bounds(self):
        info=p.fit(sample(),MARKS).info
        base=info['crop']
        args=base,info['eyes'],info['chin']
        for zoom in range(100,141):
            for center in [(-300,-600),(620,700),(10000,3000)]:
                crop=f.adjust(*args,zoom,center)
                self.assertTrue(f.valid(*args,crop))
                self.assertLess(abs(crop[0]/crop[1]-960/1192),.005)
                self.assertLess(crop[3],min(info['eyes'][1::2])-190)
                self.assertGreater(crop[1]+crop[3],info['chin']+50)
        self.assertEqual(f.adjust(*args,100,(0,0)),base)
        for bad in [[],[1,1,0,0],[700,800,0,0],[640,794,True,0],base[:3]+[-1]]:
            self.assertFalse(f.valid(*args,bad))

    def test_photo_checks(self):
        face=p.fit(sample(),MARKS)
        self.assertIn('Low detail',f.check(face)[0])
        face.texture.paste('white',(0,0,*p.SIZE))
        self.assertTrue(any('highlights' in w for w in f.check(face)))
        face.texture.paste('black',(0,0,*p.SIZE))
        self.assertTrue(any('shadows' in w for w in f.check(face)))

    def test_transparency(self):
        im=Image.new('RGBA',sample().size,(250,20,15,0))
        ImageDraw.Draw(im).rectangle((500,650,1300,1700),fill=(111,75,60,255))
        with TemporaryDirectory() as temp:
            path=Path(temp)/'test.png'
            im.save(path)
            source=p.load_photo(path)
        face=p.fit(source,MARKS)
        bg=backdrop43.Background(source,face,face.info['crop'])
        navy=bg.apply('#0d1b30')
        self.assertEqual(navy.getpixel((250,250)),(13,27,48))
        self.assertEqual(navy.getpixel((589,796)),(111,75,60))
        self.assertIs(bg.apply(None),face.texture)

    def test_plain_edges_and_isolated_highlights(self):
        src=Image.new('RGB',p.SIZE,'white')
        draw=ImageDraw.Draw(src)
        draw.rectangle((395,280,797,1489),fill='#836953')
        draw.rectangle((480,507,501,521),fill='white')
        mask=backdrop43.plain(src,[1060,1316,60,6])
        self.assertEqual(mask.getpixel((115,450)),255)
        self.assertEqual(mask.getpixel((492,510)),0)
        draw.rectangle((0,0,1200,1489),fill='white')
        with self.assertRaises(ValueError):backdrop43.plain(src,[1060,1316,60,6])
        draw.rectangle((0,0,550,150),fill='green')
        with self.assertRaises(ValueError):backdrop43.plain(src,[1060,1316,60,6])

class Desktop(unittest.TestCase):
    def setUp(self):
        self.path=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(studio,'PERSONAL',self.path/'personal'))
        self.enterContext(patch.dict(studio.PRESENTERS))
        self.enterContext(patch.dict(portable33._sessions,{},clear=True))
        self.addCleanup(lambda:[v.cleanup() for v in portable33._sessions.values()])
        self.w=w=tk.Tk()
        w.withdraw()
        self.addCleanup(w.destroy)
        self.app=avatar20.Window(w)

    def test_alpha_requirements(self):
        import transparent43,threading
        face=p.fit(sample(),MARKS)
        name,folder=p.save(studio.PERSONAL,'Plain',face,studio.PRESENTERS)
        studio.PRESENTERS[name]=('man',folder)
        with self.assertRaises(ValueError):transparent43.check_green(name)
        face.texture.paste('#00ff00',(0,0,280,1490))
        name,folder=p.save(studio.PERSONAL,'Green',face,studio.PRESENTERS)
        studio.PRESENTERS[name]=('man',folder)
        transparent43.check_green(name)
        job=studio.Job('Check.',name)
        path=self.path/'old.webm'
        path.write_bytes(b'previous')
        cancel=threading.Event()
        with self.assertRaises(FileExistsError):transparent43.create(job,path,None,cancel)
        self.assertEqual(path.read_bytes(),b'previous')
        cancel.set()
        with self.assertRaises(studio.runner12.Cancelled):transparent43.create(job,path,None,cancel)

    def test_workspace(self):
        a=self.app
        self.assertEqual(len(a.menus),6)
        self.assertTrue(any('WebM' in label for _,label,_,_ in ui.commands(a)))
        for b,m in a.menus:
            self.assertIs(m.master,b)
            self.assertEqual(str(b['menu']),str(m))
        self.assertTrue(a.w.bind('<F10>') and a.text.bind('<Control-k>'))
        a.text.replace('1.0','end','One two three\n\nFour five six')
        a.speed.set('1.20')
        self.assertEqual(a.count.get(),'6 words    /    2 captions')
        self.assertEqual(a.estimate['text'],'About 0:02')
        a.speed.set('0.80')
        self.assertEqual(a.estimate['text'],'About 0:03')
        a.text.replace('1.0','end','test '*400)
        ui.update_count(a)
        self.assertNotIn('Split',a.estimate['text'])
        a.text.replace('1.0','end','test '*700)
        ui.update_count(a)
        self.assertIn('5:00',a.estimate['text'])
        a.set_busy(True)
        self.assertEqual(a.project_button['state'],'disabled')
        self.assertTrue(a.stop.winfo_manager())
        a.set_busy(False)
        self.assertFalse(a.stop.winfo_manager())

    def test_linked_commands(self):
        a=self.app
        session=self.path/'avatar-88-43'
        session.mkdir()
        bridge32.attach(a,session)
        labels=[label for _,label,_,_ in ui.commands(a)]
        self.assertIn('Save to Author',labels)
        self.assertTrue(any(l.startswith('Recent returns') for l in labels))
        self.assertFalse(any('Import Author audio' in l or 'lesson video' in l for l in labels))
        self.assertEqual(a.make['text'],'Save to Author')
        self.assertFalse(any('WebM' in label for label in labels))

    def test_reframe_and_reopen(self):
        a=self.app
        e=portrait_editor24.Editor(a,sample(),MARKS)
        e.win.withdraw()
        e.name.set('Portrait QA')
        e.advance()
        fr=e.framing
        fr.step(20)
        initial=fr.crop.copy()
        fr.factor=.5
        e.press(SimpleNamespace(x=5,y=10))
        e.move(SimpleNamespace(x=13,y=18))
        e.release(None)
        self.assertNotEqual(fr.crop,initial)
        crop=fr.crop.copy()
        e.back_or_close()
        e.advance()
        self.assertEqual(crop,fr.crop)
        e.advance()
        name,folder=e.result
        studio.PRESENTERS[name]=('man',folder)
        a.presenter.set(name)
        self.assertEqual(a.presenter_menu.entrycget(2,'state'),'normal')
        fit=f.reopen(name)
        copy=portrait_editor24.Editor(a,fit.texture,fit.info['points'],fitted=fit)
        self.assertEqual(copy.framing.crop,crop)
        copy.framing.reset()
        self.assertNotEqual(copy.framing.crop,crop)
        copy.advance()
        self.assertNotEqual(copy.result[1],folder)
        self.assertEqual(f.reopen(name).info['crop'],crop)
        path=self.path/'saved.osavatar'
        projects27.save(path,studio.Job('Test.',name,include_portrait=True))
        del studio.PRESENTERS[name]
        doc=projects27.open_project(path)
        self.assertTrue(doc.presenter_ok)
        self.assertEqual(f.reopen(doc.job.presenter).info['crop'],crop)

