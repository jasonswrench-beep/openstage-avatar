# SPDX-License-Identifier: Apache-2.0
"""Check staged files and embedded Python archives without logging profile names."""
from pathlib import Path
from zipfile import ZipFile
import os

def markers():
    home = os.environ.get('USERPROFILE', str(Path.home())).rstrip('\\/')
    paths = {home, str(Path.home()), 'C:\\Users\\' + Path(home).name}
    return {v.encode(enc).lower() for p in paths if len(p)>3
            for v in (p,p.replace('\\','/'),p.replace('\\','\\\\'))
            for enc in ('utf-8','utf-16-le','utf-16-be')}

def contains(stream, patterns):
    overlap = max(map(len,patterns))-1
    tail = b''
    while block := stream.read(1024*1024):
        data = tail + block.lower()
        if any(pattern in data for pattern in patterns):
            return True
        tail = data[-overlap:]
    return False

def check(root, names):
    patterns = markers()
    count = 0
    for name in names:
        path = root/name
        if ('/'+name.casefold()).endswith('/voice/site-packages/bin') or '/voice/site-packages/bin/' in '/'+name.casefold():
            raise ValueError('Unexpected voice launcher directory')
        with path.open('rb') as stream:
            if contains(stream,patterns):
                raise ValueError('Build profile in '+name)
        if path.suffix.lower() in ('.zip','.whl'):
            with ZipFile(path) as archive:
                for entry in archive.infolist():
                    with archive.open(entry) as stream:
                        if contains(stream,patterns):
                            raise ValueError('Build profile inside '+name)
        count += 1
    print('PASS build profile scan',count,'files plus ZIP and wheel members',flush=True)
