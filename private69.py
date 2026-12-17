"""Rehearse the private integration using only checked local inputs."""
from pathlib import Path
import json, os, sys, shutil
import integration62 as link

ROOT = Path(__file__).resolve().parent
BASE = ROOT/'build/v69'
HOST = BASE/'author'
APP = BASE/'OpenStage Author'
AV = APP/'Avatar'
OLD = ROOT/'build/v68'
INDEX = BASE/'Avatar-index.json'
PLAN = BASE/'Avatar.files.json'
sys.path.insert(0,str(HOST/'tools'))
import avatar_payload, build_installer as installer

def configure():
    link.PREVIEW=link.AVATAR=AV
    link.PLAN_PATH=PLAN
    link.QA=BASE
    link.APP=APP
    link.HOST=HOST
    os.environ['CARGO_BUILD_JOBS']='2'
    os.environ['PYTHONDONTWRITEBYTECODE']='1'

def original():
    path=OLD/'MSI-content.json'
    if link.digest(path)!='b2a368acc3f7cc7b5adaeae0a1481c14e7e8a9db9806493a93ed6fcc96187252':
        raise ValueError('Original index mismatch')
    return json.loads(path.read_bytes())

def stage():
    full=original()
    index={k[7:]:v for k,v in full.items() if k.startswith('Avatar/')}
    INDEX.write_text(json.dumps(index,sort_keys=True,indent=2),encoding='utf8')
    source=OLD/'Inspected'
    args=installer.avatar_inputs(['--avatar-from',str(source/'Avatar'),'--avatar-index',str(INDEX)])
    print('Preparing',len(index),'companion files',flush=True)
    pin=installer.include_avatar(*args,APP)
    PLAN.write_text(json.dumps(dict(schema=1,purpose='Local build review only',
                                  files=sorted(set(index)-{link.BRIDGE}))),encoding='utf8')
    if link.descriptor(link.plan())!=(AV/link.BRIDGE).read_bytes():
        raise ValueError('Launch catalog does not match stage')
    current=[]
    for key,row in full.items():
        if key.startswith('Avatar/') or key=='openstage-editor.exe':continue
        path=source/key
        if key.startswith('player/src/') or key in ('player/package.json','player/publish.ts','player/scorm-test.html','player/tsconfig.json','tools/player-text.json'):
            if (HOST/key).is_file():
                path=HOST/key
                current.append(key)
        dest=APP/key
        dest.parent.mkdir(exist_ok=True,parents=True)
        if link.digest(path)!=row['sha256']:
            if path.read_bytes().replace(b'\r\n',b'\n')!=(source/key).read_bytes().replace(b'\r\n',b'\n'):
                raise ValueError('Different Author input '+key)
            path=source/key
        shutil.copyfile(path,dest)
        if link.digest(dest)!=row['sha256']:raise ValueError(key)
    print('Verified',len(current),'current player inputs and frozen Author prerequisites',pin,flush=True)

def verify():
    link.verify()
    full=original()
    actual={p.relative_to(APP).as_posix():dict(bytes=p.stat().st_size,sha256=link.digest(p))
            for p in APP.rglob('*') if p.is_file()}
    full['openstage-editor.exe']=dict(bytes=(BASE/'openstage-editor.exe').stat().st_size,
                                      sha256=link.digest(BASE/'openstage-editor.exe'))
    if actual!=full:
        raise ValueError([k for k in set(full)|set(actual) if full.get(k)!=actual.get(k)][:8])
    (BASE/'Combined-content.json').write_text(json.dumps(actual,sort_keys=True,indent=2),encoding='utf8')
    print('Verified',len(actual),'files')

if __name__=='__main__':
    configure()
    for step in sys.argv[1:]:
        {'stage':stage,'build':link.build,'verify':verify}[step]()
