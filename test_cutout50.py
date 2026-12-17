# SPDX-License-Identifier: Apache-2.0
import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from PIL import Image, ImageDraw
import studio20 as studio, projects27, portable33, stage44, framing42, portraits24 as p, clips46
from test_preview24 import MARKS

class FullPortrait(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(studio,'CACHE',self.root/'cache'))
        self.enterContext(patch.object(studio,'PERSONAL',self.root/'personal'))
        self.enterContext(patch.dict(studio.PRESENTERS))
        self.enterContext(patch.dict(portable33._sessions,{},clear=True))
        self.addCleanup(lambda:[v.cleanup() for v in portable33._sessions.values()])
        source=Image.new('RGBA',(1792,2688),(200,50,5,0))
        d=ImageDraw.Draw(source)
        d.rectangle((540,600,1300,2687),fill=(180,120,80,255))
        d.rectangle((45,1740,1746,2687),fill=(0,255,0,255))
        path=self.root/'photo.png'
        source.save(path)
        self.im=p.load_photo(path)
        self.face=p.fit(self.im,MARKS)
        self.face.full=stage44.prepare(self.im.portrait_rgba,self.face.info)
        self.name,self.folder=p.save(studio.PERSONAL,'Cutout',self.face,studio.PRESENTERS)
        studio.PRESENTERS[self.name]=('man',self.folder)
        self.path=self.root/'file.osavatar'
        self.job=studio.Job('Hello.',presenter=self.name,include_portrait=True)

    def test_wide_shoulders_keep_green_and_bottom_alignment(self):
        frame=Image.frombytes('RGBa',p.SIZE,stage44.find(self.folder).read_bytes()).convert('RGBA')
        left,top,right,bottom=frame.getchannel('A').getbbox()
        self.assertTrue(0<left<200 and 1000<right<1200 and top>0 and bottom==1490)
        self.assertEqual(frame.getpixel((200,1400)),(0,255,0,255))
        self.assertEqual(clips46.author_format(self.job,self.root),'mp4')
        (self.root/'supports-webm').touch()
        self.assertEqual(clips46.author_format(self.job,self.root),'webm')

    def test_local_only_unless_explicitly_included(self):
        projects27.save(self.path,studio.Job('Hello.',presenter=self.name))
        with ZipFile(self.path) as z:
            self.assertEqual(z.namelist(),['project.json'])
            self.assertEqual(json.loads(z.read('project.json'))['version'],1)
        del studio.PRESENTERS[self.name]
        self.assertFalse(projects27.open_project(self.path).presenter_ok)

    def test_portable_and_closeup_copy(self):
        projects27.save(self.path,self.job)
        with ZipFile(self.path) as z:
            self.assertEqual(json.loads(z.read('project.json'))['version'],3)
            self.assertEqual(z.read('portrait/full.rgba'),self.face.full)
        del studio.PRESENTERS[self.name]
        with patch.object(studio,'PERSONAL',self.root/'empty'):
            doc=projects27.open_project(self.path)
            self.assertTrue(doc.presenter_ok)
            portrait=framing42.reopen(doc.job.presenter)
            self.assertEqual(portrait.full,self.face.full)
            portrait.full=None
            _,folder=p.save(studio.PERSONAL,'Tight',portrait,studio.PRESENTERS)
            self.assertIsNone(stage44.find(folder))
            self.assertNotIn('full_sha256',json.loads((folder/'fit.json').read_bytes()))

    def test_my_photos_hide_and_restore_whole_cutout(self):
        import photos38
        before=projects27.fingerprint(self.name)
        photos38.toggle(self.name,False,'')
        self.assertNotIn(self.name,studio.PRESENTERS)
        hidden=studio.PERSONAL/'Hidden'/self.folder.name
        self.assertEqual(stage44.find(hidden).read_bytes(),self.face.full)
        photos38.toggle(self.name,True,'')
        self.assertEqual(projects27.fingerprint(self.name),before)
        self.assertEqual(stage44.find(self.folder).read_bytes(),self.face.full)
        # A full frame with no matching registration must never be moved as a close-up.
        fit=self.folder/'fit.json'
        info=json.loads(fit.read_bytes())
        del info['full_sha256']
        fit.write_text(json.dumps(info))
        with self.assertRaisesRegex(ValueError,'unexpected files'):
            photos38.toggle(self.name,False,'')
        self.assertTrue(self.folder.exists())

    def test_invalid_local_geometry(self):
        fit=self.folder/'fit.json'
        info=json.loads(fit.read_bytes())
        info['scale']=0
        fit.write_text(json.dumps(info))
        with self.assertRaisesRegex(ValueError,'Invalid full portrait'):stage44.find(self.folder)
        self.assertIsNone(projects27.fingerprint(self.name))

    def test_local_image_loss_and_corruption(self):
        path=stage44.find(self.folder)
        for bad in (b'',b'\1'+self.face.full[1:],None):
            if bad is None:path.unlink()
            else:path.write_bytes(bad)
            with self.assertRaises(ValueError):stage44.find(self.folder)

    def test_embedded_image_required_and_verified(self):
        projects27.save(self.path,self.job)
        with ZipFile(self.path) as z:files={n:z.read(n) for n in z.namelist()}
        original=files.pop('portrait/full.rgba')
        for bad in (None,original[:100],b'\1'+original[1:]):
            with ZipFile(self.path,'w') as z:
                for n,data in files.items():z.writestr(n,data)
                if bad is not None:z.writestr('portrait/full.rgba',bad)
            with self.assertRaises(ValueError):projects27.open_project(self.path)

    def test_unusable_silhouette_and_small_face(self):
        with self.assertRaisesRegex(ValueError,'transparent cutout'):
            stage44.prepare(self.im.convert('RGBA'),self.face.info)
        with self.assertRaisesRegex(ValueError,'too small'):
            stage44.check_layout(dict(self.face.info,size=[10000,10000],full_sha256=''))
        invisible=self.im.portrait_rgba.copy()
        ImageDraw.Draw(invisible).rectangle((700,950,820,1050),fill=(0,0,0,0))
        with self.assertRaisesRegex(ValueError,'markers'):stage44.prepare(invisible,self.face.info)

    def test_framing_modes(self):
        import tkinter as tk
        import avatar20,portrait_editor24
        w=tk.Tk()
        self.addCleanup(w.destroy)
        w.withdraw()
        app=avatar20.Window(w)
        ed=portrait_editor24.Editor(app,self.im,MARKS)
        ed.win.withdraw()
        ed.name.set('Trial')
        ed.advance()
        fr=ed.framing
        self.assertTrue(fr.full.get())
        for color in ('Dark','Light','Checkerboard'):
            fr.matte.set(color)
            fr.preview_bg()
            self.assertEqual(ed.preview.full,self.face.full)
        fr.switch.invoke()
        self.assertIsNone(ed.preview.full)
        fr.switch.invoke()
        self.assertEqual(ed.preview.full,self.face.full)
        ed.win.destroy()
        fit=framing42.reopen(self.name)
        ed=portrait_editor24.Editor(app,fit.texture,fit.info['points'],fitted=fit)
        ed.win.withdraw()
        self.assertEqual(ed.preview.full,self.face.full)
        ed.framing.switch.invoke()
        self.assertIsNone(ed.preview.full)
        ed.win.destroy()

