# SPDX-License-Identifier: Apache-2.0
"""Build and exercise one offline x64 review installer. No registry, signing or publication."""
import hashlib,json,os,subprocess,sys,zipfile
from pathlib import Path
from private67 import APP,BASE,ROOT,link,guard,tools
ZIP=BASE/'Review67.zip'
LIST=BASE/'Review67.tsv'
DEST=BASE/'Review67'
SETUP=BASE/'OpenStage-Author-Avatar-67-UNSIGNED-REVIEW.exe'
def inputs():
    data=json.loads((BASE/'Combined-content.json').read_bytes())
    guard(data)
    pin=json.loads((BASE/'built.json').read_bytes())
    if data['openstage-editor.exe']['sha256']!=pin['editor'] or data['Avatar/AuthorBridge.json']['sha256']!=pin['bridge']:
        raise ValueError('Bridge or editor mismatch')
    if any(k.endswith('.pyc') or k=='Avatar.files.json' or any(c in k for c in '\n\t\r') for k in data):
        raise ValueError('Unexpected package entry')
    return data

def pack():
    data=inputs()
    with ZIP.open('xb') as stream,zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED,compresslevel=2) as archive:
        for i,(key,v) in enumerate(data.items(),1):
            h=hashlib.sha256()
            entry=zipfile.ZipInfo(key,date_time=(2026,12,15,0,0,0))
            entry.compress_type=zipfile.ZIP_DEFLATED
            entry.compress_level=2
            with (APP/key).open('rb') as src,archive.open(entry,'w') as dst:
                while chunk:=src.read(1024*1024):
                    h.update(chunk)
                    dst.write(chunk)
            if h.hexdigest()!=v['sha256'] or entry.file_size!=v['bytes']:raise ValueError('Changed input '+key)
            if i%5000==0:print('Verified and packed',i,flush=True)
    LIST.write_bytes(''.join(f"{v['sha256']}\t{v['bytes']}\t{k}\n" for k,v in data.items()).encode())
    print('Packed',len(data),ZIP.stat().st_size,link.digest(ZIP),flush=True)

def build():
    inputs()
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([compiler,'/nologo','/optimize+','/platform:x64','/target:winexe','/r:System.IO.Compression.dll',
                    '/r:System.Windows.Forms.dll','/win32icon:'+str(ROOT/'branding/OpenStage_Avatar.ico'),
                    '/resource:'+str(LIST)+',review.index','/resource:'+str(ZIP)+',review.zip',
                    '/out:'+str(SETUP),ROOT/'ReviewSetup67.cs'],cwd=BASE,check=True)
    print('Unsigned x64 test setup',SETUP.stat().st_size,link.digest(SETUP),flush=True)

def exercise():
    if DEST.exists():raise FileExistsError('Retain previous review')
    subprocess.run([SETUP,'--stage'],cwd=BASE,check=True)
    if subprocess.run([SETUP,'--stage'],cwd=BASE).returncode!=3:raise RuntimeError('Existing folder not refused')
    print('PASS fresh stage and existing-folder refusal',flush=True)

def audit():
    actual=tools.snapshot(DEST)
    tools.diff(inputs(),actual)
    print('PASS',len(actual),'extracted files matched complete manifest',link.digest(BASE/'Combined-content.json'),flush=True)

if __name__=='__main__':
    for step in sys.argv[1:]:{'pack':pack,'build':build,'exercise':exercise,'audit':audit}[step]()
