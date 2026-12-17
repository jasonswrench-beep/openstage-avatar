# SPDX-License-Identifier: Apache-2.0
import json,os,unittest,zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PIL import Image
import stock29 as stock
import gallery29,studio20 as studio,projects27,avatar20

class Stock(unittest.TestCase):
    def setUp(self):
        self.base=Path(self.enterContext(TemporaryDirectory()))
        self.root=self.base/'Stock'
        self.file=self.base/'Original portrait.png'
        Image.new('RGB',(1200,1490),'#c8c8c8').save(self.file)
        self.pts=[[479,540],[699,540],[500,795],[589,796],[678,795],[589,949]]
        self.folder,created=stock.stage(self.file,self.root,self.pts)
        self.assertTrue(created)
        self.out=self.base/'Selected.zip'

    def approve(self):
        rows=stock.checklist(self.root)
        rows[0].update(visual_review=True,distribution_reference='synthetic fixture')
        return rows

    def test_duplicate_original_survives(self):
        other=self.base/'Copy.png'
        other.write_bytes(self.file.read_bytes())
        self.assertEqual(stock.stage(other,self.root), (self.folder,False))
        self.assertEqual(list(stock.entries(self.root)),['Stock 01'])
        self.assertEqual(stock.digest(other.read_bytes()),stock.read(self.folder/'review.json')['sha256'])

    def test_invalid_landmarks_no_commit(self):
        Image.new('RGB',(700,700),'white').save(self.file)
        with self.assertRaises(ValueError):stock.stage(self.file,self.root,self.pts[:2])
        self.assertEqual(len(list((self.root/'Review').iterdir())),1)

    def test_checks_required(self):
        rows=stock.checklist(self.root)
        for value in ([],rows,[dict(rows[0],visual_review=True)],[dict(rows[0],id='../stock-01')],
                      [dict(rows[0],visual_review='false',distribution_reference='x')],self.approve()*2):
            with self.assertRaises(ValueError):stock.package(value,self.out,self.root)
            self.assertFalse(self.out.exists())

    def test_modified_profile_rejected(self):
        rows=self.approve()
        (self.folder/'skin.rgb').write_bytes(bytes(1200*1490*3))
        with self.assertRaises(ValueError):stock.package(rows,self.out,self.root)
        self.assertFalse(self.out.exists())
        (self.folder/'profile.txt').write_text('nan')
        self.assertEqual(stock.entries(self.root),{})

    def test_package_roundtrip(self):
        rows=self.approve()
        (self.folder/'private.txt').write_text('private')
        Image.new('RGB',(1200,1490),'yellow').save(self.file)
        stock.stage(self.file,self.root,self.pts)
        stock.package(rows,self.out,self.root)
        with self.assertRaises(FileExistsError):stock.package(rows,self.out,self.root)
        with zipfile.ZipFile(self.out) as z:
            self.assertEqual(set(z.namelist()),{'Stock/Catalog/stock-01/'+n for n in stock.FILES}|{'Stock/Catalog/index.json'})
            index=json.loads(z.read('Stock/Catalog/index.json'))
            self.assertEqual(len(index['presenters']),1)
            self.assertNotIn('synthetic fixture',str(index))
            z.extractall(self.base)
        self.assertEqual(stock.entries(self.root)['Stock 01'][1].parent.name,'Catalog')
        with patch.dict(studio.PRESENTERS,{'Stock 01':('man',self.folder)},clear=True):
            before=projects27.fingerprint('Stock 01')
            studio.PRESENTERS.update(stock.entries(self.root))
            self.assertEqual(before,projects27.fingerprint('Stock 01'))
        (self.root/'Catalog/stock-01/skin.rgb').write_bytes(bytes(1200*1490*3))
        self.assertEqual(stock.entries(self.root)['Stock 01'][1],self.folder)

    def test_extend_catalog(self):
        batch1=self.approve()
        stock.extend([batch1],self.out,self.root)
        self.assertEqual(stock.checklist(self.root),[])
        catalog=self.root/'Catalog'
        first=(catalog/'index.json').read_bytes()
        Image.new('RGB',(1200,1490),'red').save(self.file)
        new,_=stock.stage(self.file,self.root,self.pts)
        self.assertEqual(new.name,'stock-02')
        batch2=self.approve()
        self.assertEqual([v['id'] for v in batch2],['stock-02'])
        full=self.base/'Full.zip'
        for invalid in ([batch2],[batch1,batch1],[batch1,stock.checklist(self.root)]):
            with self.assertRaises(ValueError):stock.extend(invalid,full,self.root)
            self.assertEqual((catalog/'index.json').read_bytes(),first)
            self.assertFalse(full.exists())
        stock.extend([batch1,batch2],full,self.root)
        self.assertEqual(len(stock.approved(self.root)),2)
        self.assertEqual(stock.checklist(self.root),[])
        with zipfile.ZipFile(full) as z,zipfile.ZipFile(self.out) as old:
            for name in stock.FILES:
                path='Stock/Catalog/stock-01/'+name
                self.assertEqual(z.read(path),old.read(path))
                self.assertEqual(z.read(path),(self.base/path).read_bytes())
        self.assertEqual(len(stock.entries(self.root)),2)

    def test_name_overlap(self):
        original=('man',self.base/'personal')
        choices={'Stock 01':original}
        name=stock.register(choices,'Stock 01',('man',self.folder))
        self.assertNotEqual(name,'Stock 01')
        self.assertEqual(choices['Stock 01'],original)
        self.assertEqual(stock.register(choices,'Stock 01',('man',self.folder)),name)

    @unittest.skipUnless(os.name=='nt','Windows desktop')
    def test_stock_editor(self):
        from portrait_editor24 import Editor
        with patch.object(stock,'ROOT',self.root),patch.object(studio,'CACHE',self.base/'cache'),patch.dict(
                studio.PRESENTERS,{'Studio 01':('man',self.folder)},clear=True):
            root=avatar20.tk.Tk()
            root.withdraw()
            try:
                app=avatar20.Window(root)
                Image.new('RGB',(1200,1490),'blue').save(self.file)
                im=studio.portraits24.load_photo(self.file)
                editor=Editor(app,im,self.pts,(self.file,stock.digest(self.file.read_bytes())))
                editor.advance()
                editor.advance()
                self.assertEqual(editor.result,('Stock 02',self.root/'Review/stock-02'))
                stock.register(studio.PRESENTERS,editor.result[0],('man',editor.result[1]))
                with patch.object(avatar20.filedialog,'askopenfilename',return_value=str(self.file)):
                    app.add_portrait(stock=True)
                self.assertEqual(app.presenter.get(),'Stock 02')
                self.assertEqual(app.status.get(),'Already in review')
            finally:root.destroy()

    @unittest.skipUnless(os.name=='nt','Windows desktop')
    def test_browse(self):
        with patch.object(stock,'ROOT',self.root),patch.object(studio,'CACHE',self.base/'cache'),patch.dict(
                studio.PRESENTERS,{'Studio 01':('man',self.folder),'Stock 01':('man',self.folder),
                                   'My portrait':('man',studio.PERSONAL/'portrait-test')},clear=True):
            root=avatar20.tk.Tk()
            root.withdraw()
            try:
                app=avatar20.Window(root)
                self.assertEqual(gallery29.matches('Personal','MY'),['My portrait'])
                gallery=gallery29.Gallery(app,avatar20.portrait)
                gallery.category.set('Review')
                gallery.query.set('Missing')
                self.assertFalse(gallery.tiles.winfo_children())
                gallery.query.set('sTOck')
                cards=gallery.tiles.winfo_children()
                self.assertEqual(len(cards),1)
                cards[0].invoke()
                self.assertEqual(app.presenter.get(),'Stock 01')
                self.assertEqual((app.photo.width(),app.photo.height()),(262,325))
            finally:root.destroy()

if __name__=='__main__':unittest.main()
