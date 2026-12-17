# SPDX-License-Identifier: Apache-2.0
"""Build the OpenStage Avatar installer.

  python -B installer79.py trial      an unsigned copy named OpenStage Avatar Trial, from the finished Companion folder
  python -B installer79.py ready      say whether everything a signed release needs is here. Changes nothing
  python -B installer79.py release    the signed release, from start to finish. Jason runs it through his release window
  python -B installer79.py check SETUP   unpack a setup and compare every file with the index

A trial has its own name, folder, registry key and shortcuts, so it never touches an installed release."""
from pathlib import Path
import json,os,re,shutil,subprocess as sp,sys,tempfile
import companion79 as c,native79,pathcheck77
from workspace41 import RELEASE

OUT=c.WORK/'installer'
MAKENSIS=Path(os.environ.get('OPENSTAGE_MAKENSIS') or Path(os.environ['LOCALAPPDATA'])/'tauri/NSIS/makensis.exe')
SEVEN=Path(os.environ['ProgramFiles'])/'7-Zip/7z.exe'
PROGRAM_FILES=('.exe','.dll','.pyd')
RELEASE_FOLDER='v79-release'  # A release is built only here, so it never replaces a trial
sys.path.insert(0,str(c.author()/'tools'))
import sign_windows
SIGNER=f'"{sys.executable}" "{c.author()/"tools/sign_windows.py"}" --description "OpenStage Avatar"'

def git(*args):return sp.check_output(['git','-C',str(c.ROOT),*args],text=True).strip()

def tagged(release):
    c.require(not git('status','--porcelain'),'Commit the source first')
    tags=git('tag','--points-at','HEAD').split()
    c.require('v'+RELEASE in tags if release else tags,'Tag this commit first')

def owned():
    """What the uninstaller deletes: each file at the top, and the folders that hold nothing but the program.
    Also the programs that must not be running before an update or removal."""
    table=c.names(c.APP)
    lines=['!macro AVATAR_FILES']
    lines+=[f'  Delete "$INSTDIR\\{n}"' for n in table if '/' not in n]
    lines+=[f'  RMDir /r "$INSTDIR\\{d}"' for d in sorted({n.split('/')[0] for n in table if '/' in n})]
    lines+=['!macroend','!macro AVATAR_PROGRAMS']
    lines+=['  !insertmacro ASK "$INSTDIR\\'+n.replace('/','\\')+'"' for n in table if n.lower().endswith('.exe')]
    c.require(not any('$' in l.replace('$INSTDIR','') for l in lines),'A name NSIS would change')
    return '\n'.join(lines+['!macroend',''])

def pack(trial):
    c.verify()
    OUT.mkdir(exist_ok=True)
    name='OpenStage Avatar Trial' if trial else 'OpenStage Avatar'
    setup=OUT/(f'OpenStage-Avatar-Trial-{RELEASE}-unsigned-setup.exe' if trial else f'OpenStage-Avatar-{RELEASE}-Setup.exe')
    c.require(not setup.exists(),f'{setup.name} exists already. Move it away first')
    files=OUT/'files79.nsh'
    files.write_text(owned(),encoding='utf-8-sig')
    size=sum((c.APP/n).stat().st_size for n in c.names(c.APP))
    defines=dict(NAME=name,KEY='Avatar Trial' if trial else 'Avatar',VERSION=RELEASE,OUTPUT=setup,SOURCE=c.APP,FILES=files,KILOBYTES=-(-size//1024))
    if not trial:defines.update(SIGN=SIGNER,PLUGINS=plugins())
    sp.run([MAKENSIS,'/V2','/WX',*[f'/D{k}={v}' for k,v in defines.items()],c.ROOT/'avatar79.nsi'],check=True)
    return setup

def plugins():
    """Signed copies of the NSIS plugins that go into the setup. The ones in the NSIS folder stay as they are."""
    folder=OUT/'plugins'
    folder.mkdir()
    for name in ('System.dll','nsDialogs.dll'):shutil.copyfile(MAKENSIS.parent/'Plugins/x86-unicode'/name,folder/name)
    sign(sorted(folder.iterdir()))
    return folder

def check(setup,trial):
    """Unpacks the finished setup by itself and compares it with the index."""
    table=json.loads(c.INDEX.read_bytes())
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        sp.run([SEVEN,'x','-y','-bso0','-bsp0','-o'+tmp,setup],check=True)
        root=Path(tmp)
        found=c.names(root)
        extra=[n for n in found if n not in table and not n.startswith('$PLUGINSDIR/') and n!='uninstall.exe']
        # 7-Zip also lists the empty marker the setup makes while it works.
        if 'installing.tmp' in extra and not (root/'installing.tmp').stat().st_size:extra.remove('installing.tmp')
        c.require(not extra,('Not in the index',extra[:5]))
        c.require(set(table)<=set(found),'Files are missing from the setup')
        for n,row in table.items():c.require(c.record(root/n)==row,n)
        pathcheck77.check(root,found)
        if not trial:
            places={str(setup.resolve()):setup.name,**{str((root/n).resolve()):n for n in found if n.lower().endswith(PROGRAM_FILES)}}
            rows=signed([setup,*[Path(p) for p in places if p!=str(setup.resolve())]])
            listed=[dict(file=places[r['path']],**c.record(Path(r['path'])),signer=r['signer'],timestamped=r['timestamped']) for r in rows]
            (OUT/f'OpenStage-Avatar-{RELEASE}-signed-files.json').write_text(
                json.dumps(dict(tag='v'+RELEASE,commit=git('rev-parse','HEAD'),files=listed),indent=1)+'\n',encoding='utf8')
    print('PASS',len(table),'files in the setup match the index',flush=True)

def signed(files):
    publisher=os.environ.get('OPENSTAGE_SIGN_PUBLISHER')
    c.require(publisher,'OPENSTAGE_SIGN_PUBLISHER is not set')
    rows=sign_windows.signatures(files)
    own={str(Path(p).resolve()) for p in files if Path(p).name in ('OpenStage Avatar.exe',c.CARRIER,'uninstall.exe') or p==files[0]}
    for row in rows:
        why=sign_windows.problem(row,publisher if row['path'] in own else None)
        c.require(not why,(row['path'],why))
    print('PASS',len(rows),'programs signed and timestamped',flush=True)
    return rows

def sign(files):
    publisher=os.environ.get('OPENSTAGE_SIGN_PUBLISHER')
    tool,library,data=sign_windows.find_signtool(),sign_windows.find_dlib(),sign_windows.write_metadata()
    todo=[Path(r['path']) for r in sign_windows.signatures(files) if r['status']!='Valid']
    print(len(files),'programs,',len(todo),'to sign. The rest keep the signatures their makers gave them',flush=True)
    for i,path in enumerate(todo,1):
        print(f'{i}/{len(todo)} {path.name}:',sign_windows.sign_one(path,tool,library,data,'OpenStage Avatar',publisher),flush=True)

def finish(setup,trial):
    check(setup,trial)
    value=c.digest(setup)
    (OUT/(setup.name+'.sha256.txt')).write_bytes(f'{value} *{setup.name}\n'.encode())
    print(setup,setup.stat().st_size,'bytes SHA-256',value,flush=True)

def ready():
    ok,lines=sign_windows.ready()
    print('\n'.join(lines))
    c.require(ok,'Signing is not ready')
    tagged(True)
    c.inputs()
    c.require(c.WORK.name==RELEASE_FOLDER,'A release is built in a folder named '+RELEASE_FOLDER)
    c.require(MAKENSIS.is_file() and SEVEN.is_file(),'NSIS or 7-Zip is missing')
    c.require(shutil.which('rustc') and native79.resource_compiler().is_file() and c.linker().is_file(),'Rust or the Microsoft build tools are missing')
    c.require(shutil.disk_usage(c.WORK).free>8*2**30,'Less than 8 GB is free on the drive')
    c.baseline()
    for name in ('python','ffmpeg'):c.unpacked(name)
    print('READY',git('describe','--exact-match','--tags','HEAD'),git('rev-parse','HEAD'),flush=True)

def release():
    ready()
    # What an earlier run in this folder left. A finished release was already copied out of it.
    for name in ('Companion','programs','installer'):
        if (c.WORK/name).exists():shutil.rmtree(c.WORK/name)
    native79.build(c.PROGRAMS)
    c.assemble()
    sign([p for p in sorted(c.APP.rglob('*')) if p.suffix.lower() in PROGRAM_FILES])
    c.catalog()
    sign([c.APP/c.CARRIER])
    c.index()
    setup=pack(False)
    sign([setup])
    tagged(True)
    finish(setup,False)

if __name__=='__main__':
    step=sys.argv[1] if len(sys.argv)>1 else ''
    if step=='trial':
        tagged(False)
        finish(pack(True),True)
    elif step=='check' and len(sys.argv)==3:check(Path(sys.argv[2]).resolve(),'Trial' in sys.argv[2])
    elif step in ('ready','release'):{'ready':ready,'release':release}[step]()
    else:raise SystemExit(__doc__)
