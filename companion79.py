# SPDX-License-Identifier: Apache-2.0
"""Assemble the Avatar companion from the verified Phase 78 copy and upstream runtimes. Nothing in the originals is changed.

  python -B companion79.py assemble     copy and update the files (the folder must not exist yet)
  python -B companion79.py finalize     write the manifest, launch catalog and index. Run it after any signing
  python -B companion79.py verify       check every file against the finished index

Signing goes between assemble and finalize, because the manifest, catalog and index hold the hashes of the signed programs.
Inputs are in inputs79.json: exact folders with the SHA-256 of the archive each one came from."""
from pathlib import Path
import fnmatch,hashlib,json,re,shutil,subprocess as sp,sys,zipfile
import pathcheck77

ROOT=Path(__file__).resolve().parent
WORK=ROOT.parent
WORKSPACE=WORK.parents[1]
KIT=WORKSPACE/'build/v78/Claude'
APP=WORK/'Companion/Avatar'
INDEX=WORK/'Companion/Avatar-index.json'
PROGRAMS=WORK/'programs'
BASELINE='553ebebd93a6be7b1e7dc8724fc085ed9a51e48d1e764285bae4d78535304e0c'
PYTHON='Runtime/Python/'
PACKAGES=PYTHON+'Lib/site-packages/'
TOP=('python.exe','pythonw.exe','python3.dll','python315.dll','vcruntime140.dll','vcruntime140_1.dll','LICENSE.txt')
SKIP=('site-packages','test','tests','idlelib','ensurepip','__pycache__','*.pyc','*.log','.git')
PLACES={'OpenStage Avatar.exe':'OpenStage Avatar.exe','standard.exe':'Runtime/Engines/standard.exe',
        'soft-neutral.exe':'Runtime/Engines/soft-neutral.exe'}

def require(test,item):
    if not test:raise ValueError(str(item))

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def record(path):
    return dict(bytes=path.stat().st_size,sha256=digest(path))

def encode(data):
    return json.dumps(data,sort_keys=True,separators=(',',':')).encode('ascii')

def names(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file())

def inputs():
    data=json.loads((ROOT/'inputs79.json').read_bytes())
    for name in ('python','ffmpeg'):
        row=data[name]
        require(digest(WORK/row['archive'])==row['sha256'],'Changed archive '+name)
        row['folder']=WORK/row['folder']
        require(row['folder'].is_dir(),row['folder'])
    return data

def baseline():
    path=KIT/'Evidence/avatar-78.json'
    require(digest(path)==BASELINE,'Run the baseline check first')
    return json.loads(path.read_bytes())

def python_files(source):
    """The files Avatar takes from the publisher's full desktop archive, by their place in it."""
    wanted=[n for n in TOP if (source/n).is_file()]
    require(len(wanted)==len(TOP),'Incomplete Python archive')
    # Tcl and Tk carry their own script libraries inside their DLLs in this archive, so there is no separate tcl folder to take.
    require(not (source/'tcl').exists(),'Review the Tcl files in this Python archive')
    for folder in ('DLLs','Lib'):
        for name in names(source/folder):
            if not any(fnmatch.fnmatch(part,skip) for part in Path(name).parts for skip in SKIP):wanted.append(folder+'/'+name)
    return wanted

def assemble():
    require(not (ROOT/'.git').exists() or not sp.check_output(['git','-C',str(ROOT),'status','--porcelain'],text=True).strip(),
            'Commit the source first')
    require(not APP.exists(),'Choose a new Companion folder')
    source=inputs()
    old=baseline()
    for name,row in old.items():
        if name.startswith(PYTHON) and not name.startswith(PACKAGES) and name!=PYTHON+'python315._pth':continue
        target=APP/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(KIT/'Payload/Avatar'/name,target)
        require(record(target)==row,name)
    desktop=source['python']['folder']
    new=python_files(desktop)
    for name in new:
        target=APP/PYTHON/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(desktop/name,target)
        require(digest(target)==digest(desktop/name),name)
    before={n[len(PYTHON):] for n in old if n.startswith(PYTHON) and not n.startswith(PACKAGES)}-{'python315._pth'}
    difference=dict(added=sorted(set(new)-before),removed=sorted(before-set(new)))
    changed=[]
    for name in old:
        if '/' not in name and (ROOT/name).is_file() and digest(ROOT/name)!=old[name]['sha256']:
            if name.endswith(('.py','.pyw')):compile((ROOT/name).read_bytes(),name,'exec')
            shutil.copyfile(ROOT/name,APP/name)
            changed.append(name)
    native=json.loads((PROGRAMS/'native-build.json').read_bytes())
    for name,place in PLACES.items():
        require(digest(PROGRAMS/name)==native['programs'][name]['unsigned_sha256'],name)
        shutil.copyfile(PROGRAMS/name,APP/place)
    notices(source)
    (WORK/'Companion/changes.json').write_text(json.dumps(dict(python=difference,modules=changed),indent=2),encoding='utf8')
    print('Assembled',len(names(APP)),'files. Python files added',len(difference['added']),'removed',len(difference['removed']),
          'Modules updated',changed,flush=True)

def notices(source):
    path=APP/'Notices.json'
    data=json.loads(path.read_bytes())
    rows=data['entries']
    version=source['ffmpeg']['version']
    media,=[r for r in rows if r['name']=='Avatar speech and media']
    require(media['text'].count('Gyan 8.1.1')==1,'Review the media notice')
    media['text']=media['text'].replace('Gyan 8.1.1','Gyan '+version)+'\n\n'+(ROOT/'notices79.txt').read_text('utf8').strip()
    desktop,=[r for r in rows if r['name']=='Python' and r['role']=='Desktop']
    desktop['text']=(APP/PYTHON/'LICENSE.txt').read_text('utf-8-sig')
    desktop['version']=source['python']['version']
    squash=lambda text:' '.join(text.split())
    everything=squash('\n'.join(r['text'] for r in rows))
    pattern=re.compile(r'^(?:licen[cs]es?|notice|copying|authors|copyright)(?:[._-]|$)|_licen[cs]e\.txt$',re.I)
    added=[]
    texts=[]
    for name in names(APP):
        leaf=Path(name).name
        if pattern.search(leaf) and not leaf.endswith(('.py','.pyi','.exe','.dll')):texts.append((name,(APP/name).read_bytes()))
    # Tcl and Tk keep their license inside the script library at the end of each DLL.
    for dll,member in (('tcl90.dll','tcl_library/license.terms'),('tcl9tk90.dll','tk_library/license.terms')):
        with zipfile.ZipFile(APP/PYTHON/'DLLs'/dll) as z:texts.append((PYTHON+'DLLs/'+dll+'!/'+member,z.read(member)))
    for name,raw in texts:
        leaf=Path(name).name
        text=raw.decode('utf-8-sig').strip()
        require(text and '\0' not in text,name)
        if squash(text) not in everything:
            label='Tcl/Tk' if '.dll!/' in name else 'Python desktop' if name.startswith(PYTHON) else 'Runtime'
            rows.append(dict(name=label+' / '+leaf,version='',role='Additional notices',text=name+'\n\n'+text))
            everything+=' '+squash(text)
            added.append(name)
    rows.sort(key=lambda r:r['name'].casefold())
    raw=json.dumps(data,indent=2,ensure_ascii=False).encode('utf8')
    require(len(raw)<8_000_000 and len(rows)<=2000,'Notice viewer limits')
    path.write_bytes(raw)
    print('Notices',len(rows),'entries. Added',added,flush=True)

def finalize():
    source=inputs()
    sys.path.insert(0,str(ROOT))
    import media68
    require(media68.VERSION==source['ffmpeg']['version'],'FFmpeg version differs between the app and the inputs')
    path=APP/'Runtime/manifest.json'
    manifest=json.loads(path.read_bytes())
    native=json.loads((PROGRAMS/'native-build.json').read_bytes())
    manifest.update(source=digest(APP/'portrait10.rs'),compiler=native['rustc'][0],media_provider=media68.PROVIDER,
                    notices=digest(APP/'Notices.json'),
                    workers={n:digest(APP/'Runtime/Engines'/(n+'.exe')) for n in ('standard','soft-neutral')},
                    tools={n:digest(source['ffmpeg']['folder']/(n+'.exe')) for n in ('ffmpeg','ffprobe')})
    require(manifest['source']==native['programs']['standard.exe']['source_sha256'],'The renderers come from another source file')
    path.write_text(json.dumps(manifest,indent=2),encoding='utf8')
    bridge=json.loads((KIT/'Payload/Avatar/AuthorBridge.json').read_bytes())
    require(all((APP/k).is_file() for k in bridge['files']),'A launch file has gone')
    top={k for k in names(APP) if '/' not in k and k.endswith(('.py','.pyw'))}
    for k in sorted(set(bridge['files'])|top):bridge['files'][k]=digest(APP/k)
    (APP/'AuthorBridge.json').write_bytes(encode(bridge))
    INDEX.write_bytes(encode({n:record(APP/n) for n in names(APP)}))
    verify()

def verify():
    sys.path.insert(0,str(author()/'tools'))
    import avatar_payload as host
    table=host.read_index(INDEX)
    host._check_tree(APP,table)
    pin=host._check_catalog(APP,table)
    for name,row in table.items():require(record(APP/name)==row,name)
    banned=re.compile(r'(^|/)(ffmpeg|ffprobe|ffplay|espeak[^/]*)\.(exe|dll)$|(^|/)(espeakng_loader|phonemizer)(/|$)|__pycache__|\.pyc$',re.I)
    require(not [n for n in table if banned.search(n)],'A file that must not ship')
    pathcheck77.check(APP,table)
    print('PASS',len(table),'files. Index',digest(INDEX),'Catalog',pin,flush=True)

def author():
    return Path('C:/Dev/openstage-author-avatar-build')

if __name__=='__main__':
    require(len(sys.argv)==2 and sys.argv[1] in ('assemble','finalize','verify'),__doc__)
    {'assemble':assemble,'finalize':finalize,'verify':verify}[sys.argv[1]]()
