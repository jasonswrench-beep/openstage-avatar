# SPDX-License-Identifier: Apache-2.0
"""Apply a separately verified pure Python wheel to an unsigned private stage only."""
import hashlib,json,shutil,zipfile
from pathlib import Path,PurePosixPath
import private66 as p
import notices59,inventory38
from private66 import BASE,PREVIEW,link,bundle,tools
PIN='a03c1dac54ffe24bd0e8478b37aa19d8f89186a9ccc90e2acac88ad809deb3b3'
OLD='9479aaeb4db20b5a53e3da28493edd24720b66b8a0b84030aa56ccdf243d6857'
WHEEL=BASE/'filelock-4.3.3-py3-none-any.whl'
PREFIX='Runtime/Voice/site-packages/'
old=('filelock','filelock-4.2.10.dist-info')
new=('filelock','filelock-4.3.3.dist-info')

def change_pin(path):
    a=f'filelock==4.2.10 --hash=sha256:{OLD}'.encode()
    b=f'filelock==4.3.3 --hash=sha256:{PIN}'.encode()
    raw=path.read_bytes()
    if raw.count(a)==1:path.write_bytes(raw.replace(a,b))
    elif raw.count(b)!=1:raise ValueError('Unexpected narration lock')

def apply():
    if bundle.digest(WHEEL)!=PIN:raise ValueError('Unexpected wheel')
    saved=BASE/'before-filelock'
    saved.mkdir()
    for f in ('WindowsPreview.files.json','WindowsPreview.inventory.json','Avatar-content.json','Combined-content.json'):
        shutil.copyfile(BASE/f,saved/f)
    frozen=json.loads(tools.RECORD.read_bytes())
    before=set(link.plan())
    if set(frozen)!=before:raise ValueError('Incomplete baseline')
    removed={n for n in before if any(n.startswith(PREFIX+d+'/') for d in old)}
    entries={}
    with zipfile.ZipFile(WHEEL) as z:
        for n in z.namelist():
            rel=PurePosixPath(n)
            if (rel.parts[0] not in new or rel.as_posix()!=n or ':' in n or '\\' in n or '..' in rel.parts
                or n.lower().endswith(('.pth','.exe','.dll','.pyd'))):raise ValueError(n)
            entries[PREFIX+n]=z.read(n)
    for tag,app in [('preview',PREVIEW),('staged',link.AVATAR)]:
        target=app/PREFIX
        actual={f.relative_to(app).as_posix() for name in old for f in (target/name).rglob('*') if f.is_file()}
        if actual!=removed or any(bundle.digest(app/file)!=frozen[file]['sha256'] for file in actual):
            raise ValueError('Package differs from baseline')
        if (target/new[1]).exists():raise ValueError('Unexpected parallel package')
        for d in old:
            src=target/d
            if src.resolve()!=src.absolute() or src.is_junction():raise ValueError('Refusing redirect')
            src.rename(saved/(tag+'-'+d))
        for n,b in entries.items():
            file=app/n
            file.parent.mkdir(exist_ok=True,parents=True)
            with file.open('xb') as out:out.write(b)
    change_pin(link.HOST/'tools/narration-requirements.txt')
    change_pin(link.APP/'tools/narration-requirements.txt')
    data=inventory38.collect(PREVIEW)
    matches=[d for d in data['packages'] if d['component'].lower()=='filelock']
    if len(matches)!=1 or matches[0]['version']!='4.3.3' or not matches[0]['notices']:raise ValueError('Invalid metadata')
    digest=notices59.install(PREVIEW,notices59.prepare(PREVIEW))
    notice=PREVIEW/'Notices.json'
    if digest!=bundle.digest(notice):raise ValueError('Missing notice digest')
    data['notices']={'entries':len(json.loads(notice.read_bytes())['entries']),'sha256':digest,
                     'upstream':json.loads((notices59.SOURCES/'sources.json').read_bytes())}
    PREVIEW.with_suffix('.inventory.json').write_text(json.dumps(data,indent=2),encoding='utf8')
    manifest=PREVIEW/'Runtime/manifest.json'
    config=json.loads(manifest.read_bytes())
    config['notices']=digest
    manifest.write_text(json.dumps(config,indent=2),encoding='utf8')
    for f in (notice,manifest):shutil.copyfile(f,link.AVATAR/f.relative_to(PREVIEW))
    plan=PREVIEW.with_suffix('.files.json')
    catalog=json.loads(plan.read_bytes())
    catalog['files']=sorted((before-removed)|set(entries))
    catalog['verified_wheel']={'file':WHEEL.name,'sha256':PIN}
    plan.write_text(json.dumps(catalog,indent=2),encoding='utf8')
    # Derive the new hash set solely from the prior manifest, verified wheel and rebuilt notices.
    for n in removed:del frozen[n]
    for n,b in entries.items():frozen[n]=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
    for f in (notice,manifest):
        frozen[f.relative_to(PREVIEW).as_posix()]=dict(bytes=f.stat().st_size,sha256=bundle.digest(f))
    tools.RECORD.write_text(json.dumps(frozen,sort_keys=True,indent=1),encoding='utf8')
    (link.AVATAR/link.BRIDGE).write_bytes(link.descriptor(link.plan()))
    print('Verified filelock 4.3.3',PIN,'files',len(entries),'candidate',len(frozen),flush=True)
    print('Regenerated bridge',bundle.digest(link.AVATAR/link.BRIDGE),flush=True)
if __name__=='__main__':apply()
