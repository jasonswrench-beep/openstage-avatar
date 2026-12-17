# SPDX-License-Identifier: Apache-2.0
"""Prepare a fresh private distribution test tree. Never modify an earlier build."""
import csv, hashlib, json, os, sys, stat
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

BASE = Path(__file__).resolve().parent
BUILD = BASE.parent
INPUT = BUILD/'v71/LocalInstaller/Inspected'
MANIFEST = BUILD/'v74/MSI-content.json'
OUTPUT = BASE/'Trial'
AV = OUTPUT/'Avatar'
SITE = 'Avatar/Runtime/Voice/site-packages/'
RAW = MANIFEST.read_bytes()
PIN = 'f5049b6e347a9a6de7116cb455a37f022b7da033782fb1bae432c0682f4b04f7'
def require(ok, message):
    if not ok: raise ValueError(message)
def sha(data):return hashlib.sha256(data).hexdigest()
require(sha(RAW)==PIN, 'Requires the frozen Review 74 manifest')
INDEX=json.loads(RAW)
def read(name):
    path=INPUT/name
    require(not (path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT), name)
    data=path.read_bytes()
    require({'bytes':len(data),'sha256':sha(data)}==INDEX[name], 'Source changed '+name)
    return data
def exclusions():
    soundfile={SITE+r[0] for r in csv.reader(read(SITE+'soundfile-0.14.0.dist-info/RECORD').decode().splitlines())}
    require(len(soundfile)==13 and soundfile<=INDEX.keys(), 'Review SoundFile RECORD')
    command={k for k in INDEX if k.startswith(SITE+'setuptools/_vendor/autocommand')}
    tools={SITE+'setuptools/_vendor/jaraco/text/'+s+'.py' for s in ('show-newlines','strip-prefix')}
    require(tools<=INDEX.keys() and command, 'Review setuptools content')
    scripts={k for k in INDEX if k.startswith(SITE+'bin/')}
    require(len(scripts)==36, 'Review console tools')
    return soundfile|command|tools|scripts
OMIT=exclusions()
def copy_one(name):
    data=read(name)
    if name in OMIT or name in ('openstage-editor.exe','Avatar/AuthorBridge.json'):return
    path=OUTPUT/name
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('xb') as stream:stream.write(data)
def stage():
    OUTPUT.mkdir(exist_ok=False)
    with ThreadPoolExecutor(2) as pool:
        for i,_ in enumerate(pool.map(copy_one,INDEX),1):
            if i%5000==0:print('Verified',i,flush=True)
    (BASE/'excluded.json').write_text(json.dumps({p:INDEX[p] for p in sorted(OMIT)},indent=2),encoding='utf8')
    (BASE/'input.sha256').write_text(PIN,encoding='ascii')
    print('PASS all',len(INDEX),'input hashes. Excluded',len(OMIT),'runtime files. Editor and bridge withheld pending regeneration.')
if __name__=='__main__':stage()
