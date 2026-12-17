# SPDX-License-Identifier: Apache-2.0
"""Synthetic files only. Exercise Windows handles, abandoned work and valid controls."""
import io,os,tempfile,subprocess,sys,time,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import media65,recovery66,workspace77 as work,pathcheck77

ROOT=Path(__file__).resolve().parent

class Private77(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT/'build/v77')))

    def test_locked_portrait_retry(self):
        session=recovery66.Portrait(self.root)
        area=Path(session.name)
        skin=area/'skin.rgb'
        skin.write_bytes(b'synthetic')
        with skin.open('rb'):
            session.cleanup()
            self.assertTrue((area/'.openstage-portrait').is_file())
            self.assertFalse(recovery66.sweep_portraits(self.root))
            self.assertTrue(skin.exists())
        self.assertTrue(recovery66.sweep_portraits(self.root))
        self.assertFalse(area.exists())

    def crash(self,kind):
        code="""
from pathlib import Path
from types import SimpleNamespace
import sys,time,threading
def pause(*args,**kwargs):
    print('staged',flush=True)
    time.sleep(90)
area=Path(sys.argv[1])
if sys.argv[2]=='avatar-import-':
    import portraits24 as p
    p.np.savetxt=pause
    p.save(area,'Synthetic',SimpleNamespace(texture=p.np.zeros(6),profile=[]),[])
else:
    import clips46 as c,studio20 as s
    def progress(msg,n):
        if list(area.glob('avatar-export-*/ready/*/Editable/Full script.osavatar')):pause()
    c.export(s.Job('Synthetic clip.',s.FIRST_HEAD),'Every caption','project',
             area/'New',progress,threading.Event())
"""
        p=subprocess.Popen([sys.executable,'-B','-c',code,str(self.root),kind],cwd=ROOT,
            env=dict(os.environ,OPENSTAGE_AVATAR_DATA=str(self.root/'Profile')),stdout=subprocess.PIPE,text=True)
        try:
            self.assertEqual(p.stdout.readline().strip(),'staged')
            path,=self.root.glob(kind+'*')
            self.assertTrue(work.sweep(self.root,kind,lambda _:self.fail('Live work selected')))
            self.assertTrue(path.exists())
        finally:
            if p.poll() is None:p.kill()
            p.wait(timeout=10)
            p.stdout.close()
        return path

    def test_import_crash(self):
        path=self.crash(work.IMPORT)
        self.assertTrue((path/'ready/skin.rgb').exists())
        self.assertTrue(work.sweep(self.root,work.IMPORT))
        self.assertFalse(path.exists())

    def test_export_crash_and_decline(self):
        saved=self.root/'Finished'
        saved.mkdir()
        keep=saved/'Transcript.txt'
        keep.write_bytes(b'keep')
        path=self.crash(work.EXPORT)
        self.assertTrue(list(path.rglob('Full script.osavatar')))
        with self.assertRaises(ValueError):work.sweep(self.root,work.EXPORT)
        self.assertTrue(work.sweep(self.root,work.EXPORT,lambda _:False))
        self.assertTrue(path.exists())
        self.assertTrue(work.sweep(self.root,work.EXPORT,lambda p:p==path))
        self.assertFalse(path.exists())
        self.assertEqual(keep.read_bytes(),b'keep')

    def test_unmarked_and_wrong_owner(self):
        area=self.root/(work.IMPORT+'b'*32)
        area.mkdir()
        self.assertTrue(work.sweep(self.root,work.IMPORT))
        self.assertTrue(area.exists())
        with work.staging(self.root,work.IMPORT) as original:
            with (original/work.MARK).open('rb') as f:
                f.seek(1)
                (area/work.MARK).write_bytes(b'0'+f.read())
        self.assertTrue(work.sweep(self.root,work.IMPORT))
        self.assertTrue(area.exists())

    def test_skip_bad_entry(self):
        cache=self.root/'Cache'
        broken=cache/'narration'/('a'*64)
        old=cache/'narration'/('b'*64)
        for path in (broken,old):
            path.mkdir(parents=True)
            (path/'voice.wav').write_bytes(b'test')
            for item in (path/'voice.wav',path):os.utime(item,(1000,1000))
        actual=media65.plain
        def guard(p):
            if p==broken:raise ValueError('Unexpected link')
            return actual(p)
        warnings=[]
        with patch.object(media65,'_LEASE',None),patch.object(media65,'plain',guard):
            try:
                self.assertFalse(media65.startup(cache,lambda:warnings.append(True)))
                self.assertEqual(warnings,[True])
                self.assertTrue((broken/'voice.wav').exists())
                self.assertFalse(old.exists())
            finally:
                if media65._LEASE:media65._LEASE[1].close()

    def test_zip_rules(self):
        for method in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED,zipfile.ZIP_BZIP2,zipfile.ZIP_LZMA):
            buffer=io.BytesIO()
            with zipfile.ZipFile(buffer,'w',compression=method) as z:z.writestr('project.json',b'valid')
            with zipfile.ZipFile(buffer) as z:
                if method in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):
                    self.assertEqual(recovery66.read_member(z,'project.json',5),b'valid')
                    with self.assertRaises(ValueError):recovery66.read_member(z,'project.json',4)
                else:
                    with self.assertRaises(ValueError):recovery66.read_member(z,'project.json',5)
        info=zipfile.ZipInfo('project.json')
        info.compress_type=getattr(zipfile,'ZIP_ZSTANDARD',93)
        with self.assertRaises(ValueError):recovery66.check_member(info,5)

    def test_profile_controls(self):
        src=ROOT/'build/v71/LocalInstaller/Inspected'
        names=list((src/'Avatar/Runtime/Voice/site-packages/bin').iterdir())
        self.assertEqual(len(names),36)
        for p in names:
            with p.open('rb') as f:self.assertTrue(pathcheck77.contains(f,pathcheck77.markers()))
        for encoding in ('utf8','utf-16-le','utf-16-be'):
            data=b'0'*(1024*1024-3)+str(Path.home()).swapcase().encode(encoding)
            self.assertTrue(pathcheck77.contains(io.BytesIO(data),pathcheck77.markers()))
        self.assertFalse(pathcheck77.contains(io.BytesIO(b'clean'),pathcheck77.markers()))

    def test_root_launchers_only(self):
        from bundle34 import copy_tree
        src=self.root/'site-packages'
        for sub in ('bin','package/bin'):
            (src/sub).mkdir(parents=True)
            (src/sub/'tool').touch()
        copy_tree(src,self.root/'copy',omit_root=('bin',))
        self.assertFalse((self.root/'copy/bin').exists())
        self.assertTrue((self.root/'copy/package/bin/tool').is_file())

    def test_setup_routes(self):
        from msi68 import bundle_removal
        src=(ROOT/'build/v74/msi/review.wxs').read_text('utf8')
        self.assertIn('msiexec.exe',src)
        revised=bundle_removal(src)
        self.assertEqual(revised.count('<Shortcut Id='),3)
        self.assertIn('<RemoveFolder Id="INSTALLDIR"',revised)
        self.assertNotIn('msiexec.exe',revised)
        with self.assertRaises(ValueError):bundle_removal(revised)
        (ROOT/'build/v77/shortcut-check.wxs').write_text(revised,encoding='utf8')
