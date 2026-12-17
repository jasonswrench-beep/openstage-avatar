"""Private guided media setup candidate. Reuse the locked Author checkout and offline caches."""
import private69 as prev
from private69 import ROOT, HOST, link, installer, avatar_payload
import json, shutil, sys, os
BASE=ROOT/'build/v70'
APP=BASE/'OpenStage Author'
AV=APP/'Avatar'
INDEX=BASE/'Avatar-index.json'
PLAN=BASE/'Avatar.files.json'
def configure():
    prev.configure()
    link.QA=BASE
    link.PREVIEW=link.AVATAR=AV
    link.PLAN_PATH=PLAN
    link.APP=APP

def record(path):
    return dict(bytes=path.stat().st_size,sha256=link.digest(path))

def prepare():
    frozen=BASE/'Frozen'
    if not frozen.exists():
        frozen.mkdir()
        for k,recorded in prev.original().items():
            if not k.startswith('Avatar/') or k in ('Avatar/media68.py','Avatar/AuthorBridge.json'):continue
            target=frozen/k[7:]
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(prev.AV/k[7:],target)
    compile((ROOT/'media68.py').read_bytes(),'media68.py','exec')
    shutil.copyfile(ROOT/'media68.py',frozen/'media68.py')
    index={k[7:]:v for k,v in prev.original().items() if k.startswith('Avatar/')}
    files=sorted(set(index)-{link.BRIDGE})
    link.PREVIEW=frozen
    (frozen/link.BRIDGE).write_bytes(link.descriptor(files))
    for k in ('media68.py', link.BRIDGE):index[k]=record(frozen/k)
    INDEX.write_text(json.dumps(index,sort_keys=True,indent=2),encoding='utf8')
    PLAN.write_text(json.dumps(dict(schema=1,purpose='Local build review only',files=files)),encoding='utf8')
    configure()
    installer.include_avatar(frozen,INDEX,APP)
    for k,row in prev.original().items():
        if k.startswith('Avatar/') or k=='openstage-editor.exe':continue
        out=APP/k
        out.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(prev.APP/k,out)
        if record(out)!=row:raise ValueError(k)
    print('Checked host prerequisites',flush=True)

def update_player():
    name='player/src/player.css'
    dest=APP/name
    if record(dest)!=prev.original()[name] and record(dest)!=record(HOST/name):
        raise ValueError('Unexpected player input')
    shutil.copyfile(HOST/name,dest)

def compare():
    data=json.loads((BASE/'Combined-content.json').read_bytes())
    old=json.loads((prev.BASE/'Combined-content.json').read_bytes())
    changes={k for k in set(data)|set(old) if data.get(k)!=old.get(k)}
    if changes!={'openstage-editor.exe','Avatar/media68.py','Avatar/AuthorBridge.json','player/src/player.css'}:raise ValueError(changes)
    print('Verified change list',sorted(changes),flush=True)

def verify():
    link.verify()
    expected=prev.original()
    expected['player/src/player.css']=record(HOST/'player/src/player.css')
    expected.update({'Avatar/'+k:v for k,v in avatar_payload.read_index(INDEX).items()})
    expected['openstage-editor.exe']=record(BASE/'openstage-editor.exe')
    actual={p.relative_to(APP).as_posix():record(p) for p in APP.rglob('*') if p.is_file()}
    if actual!=expected:raise ValueError([k for k in actual.keys()|expected.keys() if actual.get(k)!=expected.get(k)][:8])
    (BASE/'Combined-content.json').write_text(json.dumps(actual,sort_keys=True,indent=2),encoding='utf8')
    compare()

if __name__=='__main__':
    configure()
    for step in sys.argv[1:]:
        {'prepare':prepare,'player':update_player,'build':link.build,'verify':verify,'compare':compare}[step]()
