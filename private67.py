# SPDX-License-Identifier: Apache-2.0
"""Stage an unsigned Windows test payload from the frozen review input, without a media redistributable."""
from pathlib import Path
import concurrent.futures,hashlib,json,shutil,sys
import private65 as tools
from private65 import bundle,link

ROOT=bundle.ROOT
OLD=ROOT/'build/v66'
BASE=tools.BASE=link.QA=ROOT/'build/v67'
APP=link.APP=BASE/'OpenStage Author'
AV=link.PREVIEW=tools.PREVIEW=link.AVATAR=APP/'Avatar'
tools.RECORD=BASE/'Avatar-content.json'
link.PLAN_PATH=BASE/'Avatar.files.json'
SITE='Avatar/Runtime/Voice/site-packages/'
SOURCE='334e240fe33bdcc4f0a0418b9df8380a87b025029f60a4d6b7687fdf67f5c88e'
def excluded(key):
    name=key.casefold()
    if name.startswith('avatar/runtime/media/'):return True
    if name.startswith(SITE.casefold()):
        part=name[len(SITE):]
        return part.startswith(('espeakng_loader/','espeakng_loader-','phonemizer/','phonemizer_fork-','bin/phonemiz','misaki/espeak.py'))
    return False

def seed():
    src=OLD/'OpenStage Author'
    manifest=OLD/'Combined-content.json'
    if link.digest(manifest)!=SOURCE: raise ValueError('Changed review manifest')
    data=json.loads(manifest.read_bytes())
    APP.mkdir(parents=True,exist_ok=False)
    def copy(name):
        if excluded(name) or name in ('Avatar/AuthorBridge.json','openstage-editor.exe'):return
        dest=APP/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src/name,dest)
        if link.digest(dest)!=data[name]['sha256']:raise ValueError('Changed input '+name)
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        for i,_ in enumerate(pool.map(copy,sorted(data)),1):
            if i%5000==0:print('Checked',i,flush=True)
    print('Base copied',flush=True)

if __name__=='__main__' and sys.argv[1:]==['seed']: seed()

SITE_DIR=APP/SITE
PATCHED="Modified by OpenStage Avatar for offline English speech. The original eSpeak fallback is replaced with dictionary spelling."
def patch_speech():
    import base64,csv
    src='Runtime/Voice/site-packages/kokoro/pipeline.py'
    path=AV/src
    raw=(OLD/'OpenStage Author/Avatar'/src).read_bytes()
    if hashlib.sha256(raw).hexdigest()!='09da32aab781f7a163cbf9f6e379d53db40957cbbab50bc26a21c8440c0eabd6':
        raise ValueError('Review the updated Kokoro module')
    code=raw.decode().replace('from misaki import en, espeak','from misaki import en')
    start=code.index("        if lang_code in 'ab':")
    end=code.index('    def load_single_voice',start)
    code='# '+PATCHED+'\n'+code[:start]+'''        if lang_code not in ('a', 'b'):
            raise ValueError('This voice pack supports American and British English.')
        self.g2p = en.G2P(trf=trf, british=lang_code=='b', unk='')
        self.g2p.fallback = self._spell_unknown

    def _spell_unknown(self, token):
        import unicodedata
        # Preserve normal dictionary pronunciations. Unknown Latin names can be
        # overridden by the author's pronunciation settings before this step.
        text = unicodedata.normalize("NFKD", token.text)
        letters = "".join(c for c in text if c.isascii() and c.isalpha())
        if not letters:
            if any(c.isalpha() for c in token.text):
                raise ValueError("Use Pronunciation to enter an English reading for an unsupported word.")
            return "", 0
        if len(letters) > 64:
            raise ValueError("Use Pronunciation to shorten a long unrecognized word.")
        return self.g2p.lexicon.get_NNP(letters)

'''+code[end:]
    compile(code,str(path),'exec')
    path.write_bytes(code.encode())
    changed=hashlib.sha256(path.read_bytes()).digest()
    # Reconcile package records to shipped files. Upstream pip recorded missing
    # bytecode under a user profile that must not appear in a redistribution.
    for site in (SITE_DIR,AV/'Runtime/Python/Lib/site-packages',APP/'python-narration/Lib/site-packages',APP/'python/Lib/site-packages'):
        for record in site.glob('*.dist-info/RECORD'):
            with record.open(encoding='utf8',newline='') as f: rows=list(csv.reader(f))
            keep=[]
            for row in rows:
                name=row[0].replace('\\','/')
                if name.endswith('.pyc') or '/users/' in name.lower():continue
                if site==SITE_DIR and excluded(SITE+name):continue
                if name=='kokoro/pipeline.py':
                    row[1:]=['sha256='+base64.urlsafe_b64encode(changed).decode().rstrip('='),str(path.stat().st_size)]
                keep.append(row)
            if keep!=rows:
                with record.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows(keep)
    print('English fallback',changed.hex(),flush=True)

def prepare():
    import inventory38,notices59
    for name in ('runtime34.py','gpu54.py'):shutil.copyfile(ROOT/name,AV/name)
    patch_speech()
    source=OLD/'OpenStage Author/Avatar'
    info=json.loads((source/'Runtime/manifest.json').read_bytes())
    info['media_provider']='external-winget-8.1.1'
    notices=json.loads((source/'Notices.json').read_bytes())
    notices['entries']=[e for e in notices['entries'] if e['name'].lower() not in
                         {'phonemizer-fork','espeak ng','espeakng-loader','ffmpeg','ffprobe'}]
    for e in notices['entries']:
        if e['name'].lower()=='kokoro':e['text']=PATCHED+'\n\n'+e['text']
        if e['name'].lower()=='misaki':e['text']='OpenStage Avatar omits the optional espeak.py adapter.\n\n'+e['text']
    raw=json.dumps(notices,ensure_ascii=False,indent=2).encode()
    info['notices']=notices59.install(AV,raw)
    (AV/'Runtime/manifest.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    inv=inventory38.collect(AV)
    inv['external_media']=info['tools']
    inv['notices']={'entries':len(notices['entries']),'sha256':info['notices']}
    names={e['name'].lower() for e in notices['entries']}
    assert all(z['component'].lower() in names for z in inv['packages'])
    assert 'phonemizer-fork' not in names and 'espeak ng' not in names
    (BASE/'WindowsPreview.inventory.json').write_text(json.dumps(inv,indent=2),encoding='utf8')
    print(len(inv['packages']),'distributions',len(notices['entries']),'notices',flush=True)

def guard(files):
    for key in files:
        if excluded(key) or Path(key).name.lower() in {'ffmpeg.exe','ffprobe.exe','phonemize.exe','espeak-ng.dll'}:
            raise ValueError('Unexpected media or speech program '+key)
    for name in ('Avatar/Runtime/Voice/site-packages/kokoro/pipeline.py','Avatar/Runtime/manifest.json','Avatar/Notices.json'):
        if name not in files:raise ValueError('Missing required input '+name)

def freeze():
    snap=tools.snapshot(AV)
    snap.pop(link.BRIDGE,None)
    guard(['Avatar/'+k for k in snap])
    tools.RECORD.write_text(json.dumps(snap,sort_keys=True,indent=1),encoding='utf8')
    link.PLAN_PATH.write_text(json.dumps(dict(schema=1,purpose='Local build review only',files=sorted(snap))),encoding='utf8')
    (AV/link.BRIDGE).write_bytes(link.descriptor(link.plan()))
    print('Pinned',len(snap),'files and bridge',link.digest(AV/link.BRIDGE),flush=True)

def verify():
    data=json.loads((BASE/'built.json').read_bytes())
    if link.digest(AV/link.BRIDGE)!=data['bridge'] or link.digest(BASE/'openstage-editor.exe')!=data['editor']:
        raise RuntimeError('Rebuild the matching editor first')
    expected=json.loads(tools.RECORD.read_bytes())
    expected[link.BRIDGE]=dict(bytes=(AV/link.BRIDGE).stat().st_size,sha256=data['bridge'])
    shutil.copyfile(BASE/'openstage-editor.exe',APP/'openstage-editor.exe')
    full=tools.snapshot(APP)
    guard(full)
    tools.diff(expected,{k[7:]:v for k,v in full.items() if k.startswith('Avatar/')})
    if full['openstage-editor.exe']['sha256']!=data['editor']:raise ValueError('Wrong editor')
    out=BASE/'Combined-content.json'
    out.write_text(json.dumps(full,sort_keys=True,indent=1),encoding='utf8')
    print('Checked',len(full),'files',sum(x['bytes'] for x in full.values()),'bytes',link.digest(out))

if __name__=='__main__':
    for action in sys.argv[1:]:
        if action!='seed':{'prepare':prepare,'freeze':freeze,'build':link.build,'verify':verify}[action]()

def review_shortcuts():
    folder=BASE/'Review67'
    data=json.loads((BASE/'Combined-content.json').read_bytes())
    guard(data)
    tools.diff(data,tools.snapshot(folder))
    print('Verified all',len(data),'installed files after testing.',flush=True)
    for name,extra in [('Launch_Avatar.exe',()),('Launch_Author_Avatar.exe',('author_launcher',))]:
        bundle.launcher(ROOT/name,'dev_launcher','stage67',*extra)
        print(name,link.digest(ROOT/name),flush=True)
