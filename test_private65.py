# SPDX-License-Identifier: Apache-2.0
import os,unittest,time,tempfile,threading,shutil,subprocess,sys
from pathlib import Path
from unittest.mock import patch
import queue37,media65 as media

class MediaTests(unittest.TestCase):
    def setUp(self):
        self.base=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cache=self.base/'Cache'
        self.sample=self.cache/'projects'/('a'*64)/'voice.wav'
        self.sample.parent.mkdir(parents=True)
        self.sample.write_bytes(b'synthetic')
    def test_delete_size_and_cancel(self):
        keep=[self.cache/'recovery/draft.osavatar',self.cache/'takes/user-export/saved.mp4',self.base/'Presenters/x/photo.png']
        for p in keep:
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(b'preserve')
        for name in ['narration/'+('c'*64)+'/voice.wav','takes/damaged-'+('f'*32)+'/speaker.mp4',
                     'author/'+('b'*64)+'/timing.json','previews/Lesson_Avatar_20261215_121314_123456.mp4']:
            p=self.cache/name
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(b'abc')
        self.assertIsNone(media.clear(self.cache,lambda n:False))
        self.assertTrue(self.sample.exists())
        total=[]
        media.clear(self.cache,lambda n:total.append(n) or True)
        self.assertEqual(total,[21])
        self.assertFalse(self.sample.exists())
        for p in keep:self.assertEqual(p.read_bytes(),b'preserve')
    def test_render_busy(self):
        with queue37.slot(self.cache,None,threading.Event()):
            with self.assertRaisesRegex(ValueError,'rendering'):media.clear(self.cache,lambda n:True)
        self.assertTrue(self.sample.exists())
    def test_second_session(self):
        with (self.cache/('media-'+32*'a'+'.lock')).open('a+b') as f:
            self.assertTrue(queue37.acquire(f))
            with self.assertRaisesRegex(ValueError,'other Avatar'):media.clear(self.cache,lambda n:True)
        self.assertTrue(self.sample.exists())
    def test_expiry(self):
        old=time.time()-31*86400
        fresh=self.cache/'takes'/('a'*64)
        fresh.mkdir(parents=True)
        (fresh/'speaker.webm').write_bytes(b'synthetic')
        for p in (self.sample,self.sample.parent):os.utime(p,(old,old))
        with patch.object(media,'_LEASE',None):
            try:self.assertTrue(media.startup(self.cache))
            finally:
                if media._LEASE:media._LEASE[1].close()
        self.assertFalse(self.sample.exists())
        self.assertTrue((fresh/'speaker.webm').exists())
    def test_junction(self):
        other=self.base/'other'
        other.mkdir()
        (other/'keep').write_bytes(b'preserve')
        link=self.cache/'takes'
        if os.name=='nt':
            import _winapi
            try:_winapi.CreateJunction(str(other),str(link))
            except PermissionError:
                # Managed Windows profiles can forbid creating a junction.
                # Exercise the exact lstat branch with real reparse metadata.
                import stat
                info=Path('C:/Users/All Users').lstat()
                self.assertTrue(info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
                original=Path.lstat
                self.enterContext(patch.object(Path,'lstat',lambda p:info if p==link else original(p)))
                print('Using Windows reparse metadata fixture. Junction creation not permitted.')
        else:link.symlink_to(other,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,'link'):media.clear(self.cache,lambda n:True)
        self.assertTrue(self.sample.exists())
        self.assertEqual((other/'keep').read_bytes(),b'preserve')
    def test_photo_only(self):
        folder=self.cache/'takes'/('b'*64)
        folder.mkdir(parents=True)
        (folder/'speaker.webm').write_bytes(b'synthetic')
        media.clear(self.cache,lambda n:True,media.VIDEO)
        self.assertTrue(self.sample.exists())
        self.assertFalse(folder.exists())

class PackageTests(unittest.TestCase):
    def test_unchanged_name_size_and_one_byte_difference(self):
        import private65 as build
        real=build.link.AVATAR
        if not real.is_dir():self.skipTest('Requires a private stage')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for path in (next((real/'Runtime/Python').rglob('*.pyd')),real/'Runtime/Python/Lib/json/decoder.py',real/'lesson_player30.html'):
                target=root/path.relative_to(real)
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(path,target)
                frozen=build.snapshot(root)
                with target.open('r+b') as f:
                    byte=f.read(1)
                    f.seek(0)
                    f.write(bytes([byte[0]^1]))
                with self.assertRaisesRegex(ValueError,'content differences'):build.diff(frozen,build.snapshot(root))
                print('Rejected changed copy',target.relative_to(root))
                target.unlink()

if __name__=='__main__':unittest.main()
