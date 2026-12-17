# SPDX-License-Identifier: Apache-2.0
"""Private Windows integration build. No installer, signing, downloads or publication."""
from pathlib import Path, PurePosixPath
import concurrent.futures, hashlib, json, os, shutil, subprocess, sys
ROOT=Path(__file__).resolve().parent
HOST=ROOT/'build/v39/author'
PREVIEW=ROOT/'build/WindowsPreview'
QA=ROOT/'build/v62'
APP=QA/'OpenStage Author'
AVATAR=APP/'Avatar'
BRIDGE='AuthorBridge.json'
PAYLOAD=ROOT.parent/'openstage-author/dist/installer-staging/payload'

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def plan():
    manifest=json.loads((globals().get('PLAN_PATH') or PREVIEW.with_suffix('.files.json')).read_bytes())
    if manifest['schema']!=1 or manifest['purpose']!='Local build review only':
        raise ValueError('Rebuild the private Windows file list.')
    files=manifest['files']
    seen=set()
    for name in files:
        p=PurePosixPath(name)
        if (not p.parts or p.is_absolute() or p.as_posix()!=name or '..' in p.parts
                or ':' in name or '\\' in name or name.casefold() in seen):
            raise ValueError('Invalid staging path')
        seen.add(name.casefold())
    return files

def launch_files(files):
    extra={'Runtime/Speech/python312._pth','OpenStage Avatar.exe',
           'Stock/Catalog/index.json','Stock/Stage/index.json'} if 'OpenStage Avatar.exe' in files else set()
    return sorted(name for name in files if (
        ('/' not in name and name.endswith(('.py','.pyw'))) or name=='Runtime/manifest.json' or name in extra or
        (name.startswith('Runtime/Python/') and name.count('/')==2 and name.endswith(('.dll','.exe','._pth')))))

def descriptor(files):
    return json.dumps(dict(protocol=1,files={name:digest(PREVIEW/name) for name in launch_files(files)}),
                      sort_keys=True,separators=(',',':')).encode('ascii')

def stage():
    files=plan()
    if APP.exists():raise FileExistsError('Keep the existing staging folder. Use build or verify to reuse it.')
    APP.mkdir(parents=True)
    # Reuse the sibling Author build's local prerequisite payload. Update the player and its strings.
    print('Staging Author dependencies',flush=True)
    shutil.copytree(PAYLOAD,APP,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    for folder in ('player/src','player'):
        for p in (HOST/folder).iterdir():
            if not p.is_file() or p.name.endswith('.test.ts'):continue
            if folder=='player' and p.name not in ('package.json','publish.ts','scorm-test.html','tsconfig.json'):continue
            shutil.copyfile(p,APP/folder/p.name)
    shutil.copyfile(HOST/'tools/player-text.json',APP/'tools/player-text.json')
    print('Staging',len(files),'selected Avatar files',flush=True)
    AVATAR.mkdir()
    def copy(name):
        src=PREVIEW/name
        dest=AVATAR/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dest)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for i,_ in enumerate(pool.map(copy,files),1):
            if i%5000==0:print(i,flush=True)
    (AVATAR/BRIDGE).write_bytes(descriptor(files))
    print('Staged',APP,flush=True)

def refresh():
    """Refresh first-party code after a fix without recopying dependencies."""
    files=plan()
    catalog=AVATAR/BRIDGE
    if not catalog.is_file() or not (QA/'built.json').is_file():
        raise ValueError('Only refresh a previously built private stage.')
    if digest(catalog)!=json.loads((QA/'built.json').read_bytes())['bridge']:
        raise ValueError('The staged catalog changed. Use a fresh stage.')
    for name in launch_files(files):
        if digest(PREVIEW/name)==digest(AVATAR/name):continue
        if '/' in name or not name.endswith(('.py','.pyw')):
            raise ValueError('A runtime dependency changed. Use a fresh stage.')
        print('Refreshing',name,flush=True)
        shutil.copyfile(PREVIEW/name,AVATAR/name)
    catalog.write_bytes(descriptor(files))

def build():
    sys.path.insert(0,str(HOST/'tools'))
    import build_installer as author
    pin=hashlib.sha256(descriptor(plan())).hexdigest()
    env=author.rust_environment(author.TAURI,OPENSTAGE_AVATAR_BRIDGE_SHA256=pin)
    for var in ('OPENSTAGE_AVATAR_DEV','OPENSTAGE_AVATAR_PYTHON','CARGO_TARGET_DIR'):
        env.pop(var,None)
    def cargo(*args,**kw):
        return subprocess.run(['cargo',args[0],'--offline','--locked','--release',
                               '--features','tauri/custom-protocol','-j',os.environ.get('CARGO_BUILD_JOBS','2'),*args[1:]],
                              cwd=author.TAURI,env=env,check=True,**kw)
    subprocess.run(['node','build.mjs'],cwd=HOST/'editor',check=True)
    cargo('build','--bin','openstage-editor')
    binary=author.TAURI/'target/release/openstage-editor.exe'
    subprocess.run([sys.executable,'-B',str(HOST/'tools/check_imports.py'),str(binary)],check=True)
    if author.personal_paths([binary]):raise RuntimeError('Unexpected build-machine path in editor')
    shutil.copyfile(binary,QA/binary.name)
    print('Built uninstalled editor for',pin,flush=True)
    result=cargo('test','--lib','--no-run','--message-format=json',stdout=subprocess.PIPE,text=True)
    matches=[item['executable'] for item in map(json.loads,result.stdout.splitlines())
             if item.get('executable') and item['target']['name']=='openstage_editor_lib']
    if len(matches)!=1:raise RuntimeError('Missing release tests')
    shutil.copyfile(matches[0],QA/'check62.exe')
    subprocess.run([QA/'check62.exe','avatar::','--test-threads=1'],check=True)
    (QA/'built.json').write_text(json.dumps(dict(bridge=pin,editor=digest(binary))),encoding='utf8')

def verify():
    files=plan()
    catalog=AVATAR/BRIDGE
    data=json.loads((QA/'built.json').read_bytes())
    if data['bridge']!=digest(catalog) or descriptor(files)!=catalog.read_bytes():
        raise ValueError('Launch catalog mismatch. Rebuild from the staged inputs.')
    if data['editor']!=digest(QA/'openstage-editor.exe'):raise ValueError('Editor changed')
    if any(digest(AVATAR/n)!=sha for n,sha in json.loads(catalog.read_bytes())['files'].items()):
        raise ValueError('Staged launch files changed.')
    actual={str(p.relative_to(AVATAR).as_posix()) for p in AVATAR.rglob('*') if p.is_file()}
    if actual!=set(files)|{BRIDGE}:raise ValueError('Staging file list differs from plan')
    shutil.copyfile(QA/'openstage-editor.exe',APP/'openstage-editor.exe')
    print('Verified local stage',len(files),'Avatar files. No installer or signature created.')

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step',choices=('stage','refresh','build','verify'))
    args=parser.parse_args()
    {'stage':stage,'refresh':refresh,'build':build,'verify':verify}[args.step]()
