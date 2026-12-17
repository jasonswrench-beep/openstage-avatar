# SPDX-License-Identifier: Apache-2.0
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, Mock
import json
import unittest
import preferences57 as prefs
import setup57
import studio20 as studio


class Defaults(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(prefs.rt,'DATA',self.root))
        self.path=self.root/'preferences.json'
        self.user=prefs.Defaults('Sample script','Harold','Michael','Conversational','1.10',str(self.root))

    def test_clean_profile(self):
        settings,note=prefs.load()
        self.assertFalse(self.path.exists())
        self.assertFalse(note)
        self.assertEqual(settings.start,'Welcome screen')
        self.assertEqual(settings.job().text,'')
        self.assertEqual(settings.job(True).text,studio.SAMPLE)
        self.assertFalse(settings.job().include_portrait)
        self.assertFalse(settings.directory().exists())

    def test_recorded_fields_only(self):
        prefs.save(self.user)
        saved=json.loads(self.path.read_bytes())
        self.assertEqual(set(saved),{'version','settings','portrait'})
        self.assertEqual(set(saved['settings']),{'start','voice','presenter','folder','style','speed'})
        self.assertEqual(prefs.load(),(self.user,''))
        self.assertEqual(self.user.job().speed,1.1)
        self.assertIsNone(self.user.job().recording)
        self.assertEqual(self.user.job().cues,())

    def test_presenter_hidden_and_changed(self):
        prefs.save(self.user)
        with patch.dict(studio.PRESENTERS):
            del studio.PRESENTERS['Harold']
            loaded,note=prefs.load()
            self.assertEqual(loaded,replace(self.user,presenter=studio.FIRST_HEAD))
            self.assertTrue(note)
            studio.PRESENTERS['Harold']=studio.PRESENTERS['Aisyah']
            self.assertEqual(prefs.load()[0],loaded)
        self.assertEqual(prefs.load(),(self.user,''))

    def test_invalid_or_oversized(self):
        for content in (b'[]',b'{}',b'null',b'{',b'\xff',b'0'*(prefs.LIMIT+1),
                        b'{"version":1,"settings":{"speed":[]}}',
                        b'{"version":10,"settings":{}}'):
            self.path.write_bytes(content)
            loaded,note=prefs.load()
            self.assertTrue(note)
            self.assertEqual(loaded,prefs.Defaults())
            self.assertEqual(self.path.read_bytes(),content)

    def test_validation_before_change(self):
        prefs.save(self.user)
        for field,value in [('folder','relative'),('voice','unknown'),('speed','NaN'),
                ('start','Load last file'),('style','missing'),('presenter','unknown')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                prefs.save(replace(self.user,**{field:value}))
        self.assertEqual(prefs.load(),(self.user,''))

    def test_write_interruption(self):
        prefs.save(self.user)
        with patch('preferences57.os.replace',side_effect=PermissionError):
            with self.assertRaises(PermissionError):prefs.save(prefs.Defaults())
        self.assertEqual(prefs.load(),(self.user,''))
        self.assertEqual(list(self.root.iterdir()),[self.path])

    def test_export_fallback(self):
        path=self.root/'removed'/'nested'
        self.assertEqual(prefs.export_directory(path),Path.home())
        self.assertFalse(path.parent.exists())
        self.assertEqual(prefs.export_directory(self.root),self.root)
        default=prefs.Defaults().directory()
        self.assertEqual(prefs.export_directory(default),default)
        self.assertTrue(default.is_dir())

    def test_direct_open_author_and_sample(self):
        prefs.save(self.user)
        app=Mock(author_session=self.root,recovery_dir=self.root)
        with patch('setup57.welcome') as welcome:
            with patch('preferences57.load',side_effect=AssertionError):
                setup57.start(app)
            app.author_session=None
            setup57.start(app,self.path)
            app.open_project.assert_called_once_with(self.path)
            app.apply_project.assert_not_called()
            setup57.start(app)
            app.apply_project.assert_called_once_with(self.user.job(True),None,None,None,True)
            welcome.assert_not_called()
            prefs.save(prefs.Defaults())
            setup57.start(app)
            welcome.assert_called_once_with(app)
