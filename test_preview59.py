# SPDX-License-Identifier: Apache-2.0
import hashlib,json,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import about59,notices59


class Catalog(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.rows=[dict(name='Example',version=v,role=r,text='Notice') for v,r in
                   [('1.0','Narration'),('2.1','Desktop')]]
        (self.root/'Runtime').mkdir()

    def install(self,data):
        raw=json.dumps(data).encode()
        digest=notices59.install(self.root,raw)
        self.assertEqual(digest,hashlib.sha256(raw).hexdigest())
        (self.root/'Runtime/manifest.json').write_text(json.dumps({'notices':digest}))

    def test_search(self):
        self.assertEqual(about59.matches(self.rows,'DESK 2.1 example'),[self.rows[1]])
        self.assertEqual(about59.matches(self.rows,'   '),self.rows)
        self.assertFalse(about59.matches(self.rows,'1.0 Desktop'))
        self.assertFalse(about59.matches(self.rows,'Notice'))

    def test_local_catalog_and_change_detection(self):
        with self.assertRaises(ValueError):about59.load(self.root)
        self.install(dict(schema=1,entries=self.rows))
        self.assertEqual(about59.load(self.root),self.rows)
        (self.root/'Notices.json').write_text('{}')
        with self.assertRaises(ValueError):about59.load(self.root)

    def test_invalid_content(self):
        for invalid in ([],[None],[dict(self.rows[0],name='')],[dict(self.rows[0],text=7)],self.rows*1001):
            self.install(dict(schema=1,entries=invalid))
            with self.assertRaises(ValueError):about59.load(self.root)

    def test_upstream_evidence(self):
        paths=json.loads((notices59.SOURCES/'sources.json').read_text())
        for name in paths:
            self.assertTrue(notices59.upstream(name).startswith('https://github.com/'))
        name=next(iter(paths))
        (self.root/'sources.json').write_text(json.dumps(paths))
        (self.root/name).write_text('changed')
        with self.assertRaises(ValueError):notices59.upstream(name,self.root)

    def test_supplements_match_build(self):
        for package,version in notices59.SUPPLEMENTS:
            with self.assertRaises(ValueError):
                notices59.supplement(dict(component=package,version='future'),self.root)
            path=self.root/notices59.SUPPLEMENTS[package,version][1]
            path.parent.mkdir(parents=True)
            path.write_text('changed')
            with self.assertRaises(ValueError):
                notices59.supplement(dict(component=package,version=version),self.root)

    def test_only_read_staged_text(self):
        sub=self.root/'parts'
        sub.mkdir()
        (self.root/'keep').write_text('private')
        with self.assertRaises(ValueError):notices59.local(sub,'../keep')
        for content in ('','  ','bad\x00text'):
            (sub/'license').write_text(content)
            with self.assertRaises(ValueError):notices59.local(sub,'license')

class FileSelection(unittest.TestCase):
    def test_private_and_generated_files(self):
        from collections import Counter
        import staging59
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/'app'
            source=Path(tmp)/'source'
            for root in (folder,source):
                for name in ('core.py','module/core.py','__pycache__/private.pyc','file.pdb',
                             'drafts/document.txt','private.osavatar','audio.wav','local.mp4',
                             'preferences.json','user.log','test._pth','Lib/site-packages/other.py'):
                    file=root/name
                    file.parent.mkdir(parents=True,exist_ok=True)
                    file.write_text('example')
            (folder/'extra.py').write_text('unrelated')
            ignored=Counter()
            files=set(staging59.runtime_files(folder,source,ignored,folder/'Lib/site-packages'))
            self.assertEqual(files,{folder/'core.py',folder/'module/core.py'})
            self.assertEqual(ignored['outside input set'],1)

    def test_fixed_assets(self):
        import staging59,sys
        paths=set(staging59.fixed_files())
        self.assertIn('Runtime/Speech/python312._pth',paths)
        self.assertIn(f'Runtime/Python/python{sys.version_info.major}{sys.version_info.minor}._pth',paths)
        self.assertIn('Notices.json',paths)
        self.assertEqual(sum(p.startswith('Stock/Stage/') and p.endswith('.rgba') for p in paths),15)
        self.assertEqual(sum(p.startswith('Runtime/Samples/') and p.endswith('.wav') for p in paths),28)
