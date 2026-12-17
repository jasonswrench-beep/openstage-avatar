# SPDX-License-Identifier: Apache-2.0
"""Generate review-only notices, reconcile private packaging metadata, refresh bridge."""
import base64,csv,io,json,re,zipfile
from stage import AV,BASE,BUILD,OUTPUT,INDEX,OMIT,SITE,read,require,sha,PIN
from pathlib import Path

EDITED=set()
def write(path,data):
    require((BASE/'input.sha256').read_text()==PIN, 'Finish staging first')
    dest=OUTPUT/path
    require(dest.resolve().is_relative_to(OUTPUT.resolve()),'Unexpected output')
    dest.write_bytes(data)
    EDITED.add(path)

def encode(obj):
    return json.dumps(obj,indent=2,ensure_ascii=False).encode()
def adjust_metadata(path, lines, reason):
    text=read(path).decode()
    for field in lines:
        text,n=re.subn('^Requires-Dist: '+re.escape(field)+r'\r?\n','',text,flags=re.M)
        require(n==1, 'Review requirement '+field)
    first,rest=text.split('\n',1)
    write(path,(first+'\nX-OpenStage-Change: '+reason+'\n'+rest).encode())

def reconcile(root,folder):
    key=root+folder+'/RECORD'
    buff=io.StringIO(newline='')
    writer=csv.writer(buff,lineterminator='\n')
    for row in csv.reader(io.StringIO(read(key).decode())):
        path=root+row[0]
        if (path in OMIT or path==SITE+'distutils-precedence.pth' or row[0].startswith('../../bin/')
                or (path not in INDEX and ('/test/' in row[0] or '/tests/' in row[0] or '__pycache__' in row[0]
                or row[0] in {'../Scripts/f2py.exe','../Scripts/numpy-config.exe','scipy-1.18.1-cp315-cp315-win_amd64.whl',
                               'bin/wheel','../../share/man/man1/isympy.1'}))):
            continue
        if path in EDITED:
            data=(OUTPUT/path).read_bytes()
            row[1]='sha256='+base64.urlsafe_b64encode(bytes.fromhex(sha(data))).decode().rstrip('=')
            row[2]=str(len(data))
        writer.writerow(row)
    write(key,buff.getvalue().encode())

def metadata():
    vendor=SITE+'setuptools/_vendor/'
    jar='jaraco.text-4.0.0.dist-info'
    mis='misaki-0.9.4.dist-info'
    adjust_metadata(vendor+jar+'/METADATA',['autocommand'],
                    'Two command-line utilities and their autocommand dependency omitted from this runtime.')
    adjust_metadata(SITE+mis+'/METADATA',["espeakng-loader; extra == 'en'","phonemizer-fork; extra == 'en'"],
                    'English runtime uses dictionary spelling. eSpeak adapter and dependencies omitted.')
    desktop='Avatar/Runtime/Python/Lib/site-packages/'
    for root,folder in ((vendor,jar),(vendor,'wheel-0.46.3.dist-info'),(SITE,'setuptools-84.2.1.dist-info'),
                        (SITE,mis),(SITE,'kokoro-0.9.4.dist-info'),(SITE,'sympy-1.14.0.dist-info'),
                        (desktop,'numpy-2.5.5.dist-info'),(desktop,'scipy-1.18.1.dist-info')):
        reconcile(root,folder)
    for key in INDEX:
        if key.startswith(SITE) and key.count('/')==SITE.count('/')+1 and key.endswith('.dist-info/RECORD') and key not in OMIT|EDITED:
            if b'../../bin/' in read(key):
                reconcile(SITE,key[len(SITE):].split('/')[0])

def source_texts():
    pattern=re.compile(r'^(?:licen[cs]es?|notice|copying|authors|copyright)(?:[._-]|$)|_licen[cs]e\.txt$',re.I)
    for path in sorted(INDEX.keys()-OMIT):
        if not path.startswith('Avatar/'):continue
        leaf=Path(path).name
        if pattern.search(leaf) and not leaf.endswith(('.py','.pyi','.exe','.dll')):
            yield path[7:], read(path)
        if path.lower().endswith('.zip'):
            with zipfile.ZipFile(io.BytesIO(read(path))) as z:
                for name in z.namelist():
                    if pattern.search(Path(name).name) and not name.endswith('.py'):
                        yield path[7:]+'!/'+name,z.read(name)

def bundle_notices():
    notices=json.loads(read('Avatar/Notices.json'))
    entries=[row for row in notices['entries'] if row['name'].casefold()!='soundfile']
    require(len(entries)==103,'Review baseline viewer')
    def add(name,role,text,version=''):
        entries.append(dict(name=name,version=version,role=role,text=text))
    for row in entries:
        if row['name'].casefold()=='misaki':
            row['text']='OpenStage adjusted the English runtime requirements to match the omitted adapter.\n'+row['text']
        if row['name'].casefold()=='setuptools':
            row['text']='OpenStage omitted autocommand and two jaraco.text command-line utilities. The runtime metadata and file lists reflect this change.\n'+row['text']
    extra="""OpenStage Avatar includes its own offline speech runtime, with Kokoro 0.9.4, the Kokoro-82M v1.0 model, 28 English voice files and 28 local sample recordings. The language model is en_core_web_sm 3.8.0. Its license and source acknowledgments are available in About. The dictionary pipeline replaces the original eSpeak fallback. Use Pronunciation to adjust unfamiliar words.

The speech runtime loads the num2words 0.5.14 Python library for numbers. Its source is included under Runtime/Voice/site-packages/num2words. Its GNU Lesser General Public License version 2.1 or later notice is in About and in num2words-0.5.14.dist-info/COPYING. The source and license files for certifi and tqdm are included alongside the Python packages in Runtime/Voice/site-packages.

FFmpeg and FFprobe are separate programs supplied by the user. They are not included in this distribution. Avatar uses the verified Gyan 8.1.1 full build for Windows as external programs. See https://www.gyan.dev/ffmpeg/builds/ and https://ffmpeg.org/legal.html."""
    add('Avatar speech and media','Application',extra)
    sample=json.loads(read('Avatar/Runtime/Samples/index.json'))['samples']
    speech=json.loads(read('Avatar/Runtime/manifest.json'))['speech']
    url='https://huggingface.co/hexgrad/Kokoro-82M/tree/'+speech['revision']
    add('Kokoro English voice files','Narration',url+'/voices\n\n'+
        '\n'.join(f'{v}.pt   /   {v}.wav' for v in sorted(sample)),speech['revision'][:12])
    normalize=lambda s:' '.join(s.split())
    corpus=normalize('\n'.join(e['text'] for e in entries))
    coverage=[]
    for path,data in source_texts():
        raw=data.decode('utf-8-sig').strip()
        require(raw and '\x00' not in raw, 'Review notice '+path)
        normalized=normalize(raw)
        present=normalized in corpus
        if not present:
            label=path.split('site-packages/')[-1].replace('setuptools/_vendor/','').split('/')[0]
            if path.startswith('Runtime/Python/tcl/'):label='Tcl/Tk'
            elif label=='Runtime':label='Runtime'
            add(label+' / '+Path(path).name,'Additional notices',path+'\n\n'+raw)
            corpus+=' '+normalized
        coverage.append([path,sha(data),'Already present' if present else 'Added'])
    entries.sort(key=lambda row:row['name'].casefold())
    notices['entries']=entries
    data=encode(notices)
    require(len(data)<8000000 and len(entries)<2000,'Notice UI limit')
    write('Avatar/Notices.json',data)
    with (BASE/'notice-coverage.csv').open('w',newline='',encoding='utf-8-sig') as file:
        writer=csv.writer(file)
        writer.writerow(['Source','SHA-256','Viewer text'])
        writer.writerows(coverage)
    print(len(coverage),'notice sources;',sum(r[2]=='Added' for r in coverage),'additional texts;',len(entries),'viewer entries')
    return extra

def host(extra):
    doc=read('NOTICE').decode('utf8').replace('\r\n','\n')
    a=doc.index('Speech engine (')
    b=doc.index('  Spoken narration',a)
    doc=doc[:a]+'OpenStage Avatar for Windows\n\n'+extra+'\n\nSee Avatar/Notices.json or About in Avatar for licenses and credits. The Avatar runtime is separate from the optional Author narration engine described below.\n\nOptional narration engine for the Author editor\n'+doc[b:]
    a=doc.index('Speech recognition for captions (')
    b=doc.index('OpenStage Capture (',a)
    require('speech/whisper-cli.exe' in INDEX and 'speech/whisper.cpp-LICENSE.txt' in INDEX,'Check recognizer')
    doc=doc[:a]+"""Speech recognition for captions
  This Windows package includes whisper.cpp and ggml binaries in speech/.
  Copyright (c) 2023-2026 The ggml authors. See speech/whisper.cpp-LICENSE.txt for the MIT license.
  The user chooses a Whisper recognition model separately. See https://huggingface.co/ggerganov/whisper.cpp.
  OpenAI's Whisper weights carry the MIT License, Copyright (c) 2022 OpenAI.
  The Hugging Face card of the related whisper-small model lists Apache License 2.0.

"""+doc[b:]
    license=BUILD/'v74/probe/.tauri/WixTools314/LICENSE.TXT'
    require(sha(license.read_bytes())=='4004370957cfc16afa52582f0cbd56c98a2f00846d6dadc51c7c7ab0500c0000','WiX license changed')
    doc+='\n\nWindows setup built with WiX Toolset 3.14.1\n'+license.read_text(encoding='utf8')
    write('NOTICE',doc.encode())

def finalize():
    manifest=json.loads(read('Avatar/Runtime/manifest.json'))
    manifest['notices']=sha((AV/'Notices.json').read_bytes())
    write('Avatar/Runtime/manifest.json',encode(manifest))
    bridge=json.loads(read('Avatar/AuthorBridge.json'))
    require(len(bridge['files'])==79,'Check launch coverage')
    for path,old in bridge['files'].items():
        require(old==INDEX['Avatar/'+path]['sha256'], 'Unexpected original bridge')
        bridge['files'][path]=sha((AV/path).read_bytes())
    write('Avatar/AuthorBridge.json',json.dumps(bridge,sort_keys=True,separators=(',',':')).encode('ascii'))
    snapshot={k:v for k,v in INDEX.items() if k not in OMIT and k!='openstage-editor.exe'}
    for key in sorted(EDITED):
        raw=(OUTPUT/key).read_bytes()
        snapshot[key]=dict(bytes=len(raw),sha256=sha(raw))
    (BASE/'trial-index.json').write_bytes(encode(snapshot))
    (BASE/'avatar-index.json').write_bytes(encode({k[7:]:v for k,v in snapshot.items() if k.startswith('Avatar/')}))
    print('Updated inputs',sorted(EDITED))
    print('Requires new editor pin',snapshot['Avatar/AuthorBridge.json']['sha256'])
if __name__=='__main__':
    metadata()
    host(bundle_notices())
    finalize()
