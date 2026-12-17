# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
from unittest.mock import patch
import tempfile,hashlib,json,unittest,os
import media68 as media,runtime34 as rt

class ExternalMedia(unittest.TestCase):
    def setUp(self):
        self.base=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.profile=self.base/'profile'
        self.profile.mkdir()
        self.folder=self.base/'manual bin'
        self.folder.mkdir()
        self.auto=self.base/'detected bin'
        self.auto.mkdir()
        self.config={'tools':{},'media_provider':media.PROVIDER}
        for name in media.TOOLS:
            data=('local test '+name).encode()
            self.config['tools'][name]=hashlib.sha256(data).hexdigest()
            for directory in (self.auto,self.folder):
                (directory/(name+'.exe')).write_bytes(data)
        self.enterContext(patch.object(rt,'DATA',self.profile))
        self.enterContext(patch.object(rt,'PACKAGED',True))
        self.enterContext(patch.object(rt,'manifest',return_value=self.config))
        self.enterContext(patch.object(media,'automatic',return_value=(self.auto,)))
        rt._hash.cache_clear()
    def test_choose_forget(self):
        self.assertEqual(rt.media('ffprobe').parent,self.auto)
        media.choose(self.folder)
        self.assertEqual(rt.media('ffmpeg').parent,self.folder)
        media.reset()
        self.assertIsNone(media.selected())
        self.assertEqual(rt.media('ffprobe').parent,self.auto)
    def test_extracted_root_saves_exact_bin_only(self):
        package=self.base/'Extracted files'
        package.mkdir()
        self.folder.rename(package/'bin')
        (package/'README').touch()
        media.choose(package)
        self.assertEqual(media.selected(),package/'bin')
        self.assertEqual(rt.media('ffprobe').parent,package/'bin')
        with self.assertRaises(media.MediaError):
            media.validate(package,self.config)
    def test_ambiguous_root_never_silently_switches(self):
        media.choose(self.auto)
        package=self.base/'Extracted files'
        package.mkdir()
        self.folder.rename(package/'bin')
        (package/'ffmpeg.exe').touch()
        with self.assertRaises(media.MediaError):media.choose(package)
        self.assertEqual(media.selected(),self.auto)
    def test_one_file_changed(self):
        media.choose(self.folder)
        (self.folder/'ffprobe.exe').write_bytes(b'changed')
        with self.assertRaises(media.MediaError):rt.media('ffmpeg')
    def test_bad_choice_preserves_working(self):
        media.choose(self.folder)
        wrong=self.base/'not a pair'
        wrong.mkdir()
        with self.assertRaises(media.MediaError):media.choose(wrong)
        self.assertEqual(media.selected(),self.folder)
    def test_no_ambient_search(self):
        with patch.dict(os.environ,PATH=str(self.folder)),patch.object(media,'automatic',return_value=()):
            with self.assertRaises(media.MediaError):rt.media('ffmpeg')
    def test_extra_file_refused(self):
        (self.folder/'extra.txt').touch()
        with self.assertRaises(media.MediaError):media.choose(self.folder)
    def test_malformed(self):
        for raw in [b'invalid',b'x'*9000,b'null',b'{"directory":false}',b'{"directory":"relative"}']:
            media.preference().write_bytes(raw)
            with self.assertRaises(media.MediaError):rt.media('ffmpeg')
            media.reset()
            self.assertEqual(rt.media('ffmpeg').parent,self.auto)
    def test_unknown_selection(self):
        with self.assertRaises(ValueError):rt.media('ffplay')
        self.config['media_provider']='unrecognized'
        with self.assertRaises(RuntimeError):rt.media('ffmpeg')
    def test_write_interruption(self):
        media.choose(self.folder)
        with patch.object(os,'replace',side_effect=PermissionError):
            with self.assertRaises(PermissionError):media.choose(self.auto)
        self.assertEqual(media.selected(),self.folder)
    def test_filename_characters(self):
        target=self.folder.with_name('tools & school (test)')
        self.folder.rename(target)
        media.choose(target)
        self.assertEqual(rt.media('ffmpeg'),target/'ffmpeg.exe')

class Release(unittest.TestCase):
    def test_one_version_everywhere(self):
        # The text, the download page, the standard folders and the manifest's provider must all name the same build.
        self.assertTrue(rt.MEDIA_PROVIDER.endswith('-'+media.VERSION))
        self.assertTrue(media.DOWNLOAD.endswith('/'+media.VERSION))
        self.assertIn(media.VERSION,media.GUIDE)
        for folder in media.automatic():self.assertEqual((folder.name,folder.parent.name),('bin',media.BUILD))

if __name__=='__main__':unittest.main()
