# SPDX-License-Identifier: Apache-2.0
"""Synthetic package verification for the x64 private setup and pinned media pair."""
import hashlib,os,subprocess,tempfile,unittest,zipfile
from unittest.mock import patch
from pathlib import Path
import installer67,private67,runtime34

class Package(unittest.TestCase):
    def setUp(self):
        self.base=Path(self.enterContext(tempfile.TemporaryDirectory(dir=private67.BASE)))
    def compile_fixture(self,change):
        archive=self.base/'example.zip'
        index=self.base/'example.tsv'
        exe=self.base/'review.exe'
        keys=['openstage-editor.exe','Avatar/AuthorBridge.json','Avatar/OpenStage Avatar.exe']
        with archive.open('xb') as f,zipfile.ZipFile(f,'w') as z,index.open('w',encoding='utf8') as out:
            for i,k in enumerate(keys):
                fixture=('test '+str(i)).encode()
                z.writestr(k,fixture)
                checksum=hashlib.sha256(fixture).hexdigest()
                if i==2 and change=='missing':continue
                if i==1 and change=='different':checksum='0'*64
                out.write(f'{checksum}\t{len(fixture)}\t{k}\n')
        with patch.multiple(installer67,ZIP=archive,LIST=index,SETUP=exe):
            installer67.build()
        return subprocess.run([exe,'--stage'],cwd=self.base).returncode
    def test_missing(self):
        self.assertEqual(self.compile_fixture('missing'),4)
        self.assertFalse((self.base/'Review67').exists())
    def test_changed(self):
        self.assertEqual(self.compile_fixture('different'),4)
        self.assertFalse((self.base/'Review67').exists())
    def test_pair(self):
        folder=self.base/'AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-8.1.1-full_build/bin'
        files={n:folder/(n+'.exe') for n in ('ffmpeg','ffprobe')}
        config={'tools':{n:hashlib.sha256(n.encode()).hexdigest() for n in files}}
        with patch.object(Path,'home',return_value=self.base):
            with self.assertRaises(RuntimeError):runtime34.external_media(config)
            folder.mkdir(parents=True)
            for n,p in files.items():p.write_bytes(n.encode())
            self.assertEqual(runtime34.external_media(config),files)
            files['ffprobe'].write_bytes(b'changed')
            with self.assertRaises(RuntimeError):runtime34.external_media(config)
    def test_inputs(self):
        inputs=installer67.inputs()
        for path in ['Avatar/Runtime/Media/ffmpeg.exe',private67.SITE+'espeakng_loader/espeak-ng.dll',
                     private67.SITE+'phonemizer/__init__.py','elsewhere/ffprobe.exe']:
            with self.assertRaises(ValueError):private67.guard([*inputs,path])

if __name__=='__main__':unittest.main()
