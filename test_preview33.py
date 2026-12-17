# SPDX-License-Identifier: Apache-2.0
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
import hashlib,json,unittest
from PIL import Image
import portable33,projects27 as projects,studio20 as studio,portraits24
from test_preview24 import MARKS

class Portable(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.path=self.base/'project.osavatar'
        self.enterContext(patch.object(studio,'PERSONAL',self.base/'personal'))
        self.enterContext(patch.dict(studio.PRESENTERS,{},clear=True))
        self.enterContext(patch.dict(portable33._sessions,{},clear=True))
        self.addCleanup(lambda:[v.cleanup() for v in portable33._sessions.values()])
        portrait=portraits24.fit(Image.new('RGB',(1792,2688),(185,140,122)),MARKS)
        _,self.folder=portraits24.save(studio.PERSONAL,'Guest',portrait,[])
        studio.PRESENTERS['Guest']=('man',self.folder)
        self.job=studio.Job('Sample text',presenter='Guest',include_portrait=True)
        self.sha=projects.fingerprint('Guest')

    def test_local_default(self):
        projects.save(self.path,studio.Job('',presenter='Guest'))
        with ZipFile(self.path) as z:self.assertEqual(z.namelist(),['project.json'])
        studio.PRESENTERS.clear()
        self.assertFalse(projects.open_project(self.path).presenter_ok)

    def test_offline_reopen_edit_and_name_collision(self):
        projects.save(self.path,self.job)
        studio.PRESENTERS.clear()
        studio.PRESENTERS['Guest']=('man',self.base/'other')
        with patch.object(studio,'PERSONAL',self.base/'empty'):
            doc=projects.open_project(self.path)
            self.assertTrue(doc.presenter_ok and doc.job.include_portrait)
            self.assertEqual(doc.job.presenter,'Guest (project 1)')
            self.assertEqual(projects.fingerprint(doc.job.presenter),self.sha)
            self.assertEqual(studio.PRESENTERS['Guest'][1],self.base/'other')
            self.assertFalse(studio.PERSONAL.exists())
            projects.save(self.path,replace(doc.job,text='Edited'),expected=doc.revision)
            new=projects.open_project(self.path)
            self.assertEqual(new.job.text,'Edited')
            self.assertEqual(new.job.presenter,doc.job.presenter)
            self.assertEqual(len(portable33._sessions),1)

    def test_widget_scopes_consent(self):
        import tkinter as tk,avatar20
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app=avatar20.Window(root)
        app.presenter.set('Guest')
        app.include_portrait.set(True)
        self.assertTrue(app.current_job().include_portrait)
        app.presenter.set('')
        self.assertFalse(app.current_job().include_portrait)
        app.presenter.set('Guest')
        self.assertFalse(app.current_job().include_portrait)
        projects.save(self.path,self.job)
        studio.PRESENTERS.clear()
        doc=projects.open_project(self.path)
        app.apply_project(doc.job,doc.deck,self.path,doc.revision,doc.presenter_ok)
        self.assertTrue(app.current_job().include_portrait)
        self.assertEqual(app.saved_state,app.project_state())
        app.include_portrait.set(False)
        self.assertNotEqual(app.saved_state,app.project_state())

    def test_invalid_archive(self):
        projects.save(self.path,self.job)
        with ZipFile(self.path) as z:items={n:z.read(n) for n in z.namelist()}
        for change in ('hash','unknown','missing','profile','crop'):
            data=items.copy()
            if change=='hash':data['portrait/skin.rgb']=b'!'+data['portrait/skin.rgb'][1:]
            elif change=='unknown':data['../extra']=b'test'
            elif change=='missing':del data['portrait/fit.json']
            else:
                if change=='profile':data['portrait/profile.txt']=b'nan '*47
                else:
                    fit=json.loads(data['portrait/fit.json'])
                    fit['crop'][0]=999999
                    data['portrait/fit.json']=json.dumps(fit).encode()
                meta=json.loads(data['project.json'])
                hashes=''.join(hashlib.sha256(data['portrait/'+k]).hexdigest() for k in portable33.SIZES)
                meta['portrait']=hashlib.sha256(hashes.encode()).hexdigest()
                data['project.json']=json.dumps(meta).encode()
            with ZipFile(self.path,'w') as z:
                for k,v in data.items():z.writestr(k,v)
            with self.subTest(change=change),self.assertRaises(ValueError):projects.open_project(self.path)
            self.assertFalse(portable33._sessions)

    def test_stock_not_embedded(self):
        with patch.object(studio,'PERSONAL',self.base/'empty'),self.assertRaises(ValueError):
            projects.save(self.path,self.job)
        self.assertFalse(self.path.exists())
