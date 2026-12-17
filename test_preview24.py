# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import json, os, unittest
from PIL import Image
import numpy as np
import portraits24 as p
import studio20

MARKS=[(735,1007),(1094,992),(782,1406),(924,1394),(1066,1380),(924,1631)]

class Registration(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.im=Image.new('RGB',(1792,2688),(180,150,120))

    def test_uniform_registration(self):
        result=p.fit(self.im,MARKS)
        self.assertEqual(result.profile.shape,(47,))
        self.assertAlmostEqual(result.profile[26],796)
        self.assertAlmostEqual(result.profile[2]-result.profile[0],220)
        self.assertEqual(result.framed().getextrema(),((180,180),(150,150),(120,120)))
        self.assertLess(abs(result.framed().width/result.framed().height-960/1192),.005)
        self.assertEqual(result.info['motion'],'soft-neutral')

    def test_coordinates_and_input(self):
        for pts in [MARKS[:4],MARKS[::-1],[(0,0)]+MARKS[1:],MARKS[:5]+[(900,2000)],
                    MARKS[:2]+[(720,1450)]+MARKS[3:],MARKS[:3]+[(np.nan,1400)]+MARKS[4:]]:
            with self.subTest(pts=pts),self.assertRaises(ValueError):p.geometry(self.im.size,pts)
        with self.assertRaises(ValueError):p.geometry((1120,1650),MARKS)
        with self.assertRaises(ValueError):p.geometry((1792,2688),[(x-720,y) for x,y in MARKS])
        f=self.root/'tiny.png'
        Image.new('RGB',(32,32)).save(f)
        with self.assertRaises(ValueError):p.load_photo(f)
        self.assertEqual(p.suggest(self.im),[])

    def test_exif_and_transparency(self):
        src=self.root/'oriented.jpg'
        exif=Image.Exif()
        exif[274]=6
        Image.new('RGB',(800,600)).save(src,exif=exif)
        self.assertEqual(p.load_photo(src).size,(600,800))
        alpha=self.root/'alpha.png'
        Image.new('RGBA',(600,800),(0,0,0,0)).save(alpha)
        self.assertEqual(p.load_photo(alpha).getpixel((0,0)),(233,238,241))

    def test_catalog(self):
        result=p.fit(self.im,MARKS)
        name,d=p.save(self.root,'   Name  /  One ',result,{})
        self.assertEqual(name,'Name / One')
        self.assertEqual(d.parent,self.root)
        self.assertEqual(p.catalog(self.root),{name:('man',d)})
        for bad in ('','Name / ONE','studio 01','A'*31):
            with self.assertRaises(ValueError):p.save(self.root,bad,result,studio20.PRESENTERS)
        self.assertEqual(len(list(self.root.iterdir())),1)
        (d/'fit.json').write_text('bad json')
        self.assertEqual(p.catalog(self.root),{})

    @unittest.skipUnless(Path('build/v23/neutral/skin.rgb').exists(),'requires local textures')
    def test_suggest(self):
        profiles=[Path('build/v23/neutral')]+[Path(f'build/v18/face{i}') for i in (11,25,49,54,56,60)]
        for d in profiles:
            if not (d/'skin.rgb').exists(): continue
            with self.subTest(d=d):
                im=Image.frombytes('RGB',p.SIZE,(d/'skin.rgb').read_bytes())
                marks=p.suggest(im)
                ref=json.loads((d/'fit.json').read_text())['eyes']
                np.testing.assert_allclose(np.asarray(marks[:2]).reshape(-1),ref,atol=9,rtol=0)
                if d==profiles[0]:
                    self.assertEqual(len(marks),6)
                    p.fit(im,marks)

    @unittest.skipUnless(os.name=='nt','Windows desktop')
    def test_add_and_cancel(self):
        import avatar20 as ui
        from portrait_editor24 import Editor
        root=ui.tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app=ui.Window(root)
        filename=self.root/'portrait.png'
        self.im.save(filename)
        data=filename.read_bytes()
        captured=[]
        def create(*args):
            editor=Editor(*args)
            editor.win.withdraw()
            captured.append(editor)
            return editor
        def save(win):
            editor=captured[-1]
            editor.name.set('My portrait')
            editor.next.invoke()
            editor.next.invoke()
        with patch.object(studio20,'PERSONAL',self.root),patch.dict(studio20.PRESENTERS), \
             patch.object(ui.filedialog,'askopenfilename',return_value=str(filename)), \
             patch.object(p,'suggest',return_value=MARKS), \
             patch('portrait_editor24.Editor',side_effect=create), \
             patch.object(root,'wait_window',side_effect=save) as wait:
            app.add_portrait()
            self.assertEqual(app.presenter.get(),'My portrait')
            self.assertIn('My portrait',app.choices['values'])
            self.assertEqual(app.photo.width(),262)
            wait.side_effect=lambda w:w.destroy()
            app.add_portrait()
            self.assertEqual(len(p.catalog(self.root)),1)
            self.assertEqual(filename.read_bytes(),data)

    @unittest.skipUnless(os.name=='nt','Windows desktop')
    def test_editor(self):
        import avatar20 as ui
        from portrait_editor24 import Editor
        root=ui.tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app=ui.Window(root)
        with patch.object(studio20,'PERSONAL',self.root),patch.dict(studio20.PRESENTERS):
            editor=Editor(app,self.im,MARKS)
            editor.win.withdraw()
            editor.canvas.update_idletasks()
            # A withdrawn Tk window reports a 1x1 canvas until first mapped.
            self.enterContext(patch.object(editor.canvas,'winfo_width',return_value=580))
            self.enterContext(patch.object(editor.canvas,'winfo_height',return_value=550))
            editor.draw()
            editor.name.set('Test presenter')
            editor.select(3)
            editor.nudge(1,0)
            self.assertEqual(editor.points[3],(925,1394))
            editor.undo()
            self.assertEqual(editor.points,MARKS)
            editor.clear()
            self.assertEqual(editor.next['state'],'disabled')
            for point in MARKS:
                x,y=editor.screen(point)
                event=SimpleNamespace(x=x,y=y)
                editor.press(event)
                editor.release(event)
            np.testing.assert_allclose(editor.points,MARKS,atol=1e-5)
            editor.magnify(2.)
            editor.pan_start(SimpleNamespace(x=10,y=10))
            editor.pan(SimpleNamespace(x=20,y=20))
            np.testing.assert_allclose(editor.source(*editor.screen(MARKS[0])),MARKS[0])
            editor.home()
            editor.advance()
            self.assertIsNotNone(editor.preview)
            editor.back_or_close()
            self.assertIsNone(editor.preview)
            editor.advance()
            editor.advance()
            name,d=editor.result
            self.assertEqual(p.catalog(self.root)[name],('man',d))
            app.set_busy(True)
            self.assertEqual(app.add['state'],'disabled')
            app.set_busy(False)
            self.assertEqual(app.add['state'],'normal')

if __name__=='__main__':unittest.main()
