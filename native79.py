# SPDX-License-Identifier: Apache-2.0
"""Build the Avatar launcher and both renderers from committed source and record where they came from.

  python -B native79.py OUTPUT_FOLDER

The output folder must be new. Build folders, the user profile and the Rust folders are remapped out of the programs.
Each program is compiled twice in separate folders, and the record says whether the two results were identical."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess as sp,sys,tempfile
import pathcheck77

ROOT=Path(__file__).resolve().parent
PROGRAMS={'OpenStage Avatar.exe':('launcher65.rs',()),
          'standard.exe':('portrait10.rs',()),
          'soft-neutral.exe':('portrait10.rs',('soft_neutral',))}
ICON='branding/OpenStage_Avatar.ico'

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def git(*args):
    return sp.check_output(['git','-C',str(ROOT),*args],text=True).strip()

def resource_compiler():
    kits=Path(os.environ['ProgramFiles(x86)'])/'Windows Kits/10/bin'
    return max(kits.glob('*/x64/rc.exe'),key=lambda p:tuple(map(int,p.parents[1].name.split('.'))))

def remaps(work):
    # rustc takes the last match, so the broadest folder comes first.
    home=Path.home()
    sysroot=Path(sp.check_output(['rustc','--print','sysroot'],text=True).strip())
    pairs=[(home,'/home'),(Path(os.environ.get('CARGO_HOME') or home/'.cargo'),'/cargo'),
           (sysroot,'/rustup'),(ROOT,'Avatar'),(work,'Build')]
    return [arg for folder,name in pairs for arg in ('--remap-path-prefix',f'{folder}={name}')]

def compile_one(name,work):
    source,options=PROGRAMS[name]
    args=['rustc','--edition=2021','-O','-C','strip=symbols','-C','link-arg=/Brepro']
    if name=='OpenStage Avatar.exe':
        shutil.copyfile(ROOT/ICON,work/'avatar.ico')
        (work/'avatar.rc').write_text('1 ICON "avatar.ico"\n',encoding='ascii')
        sp.run([resource_compiler(),'/nologo','avatar.rc'],cwd=work,check=True)
        args+=['-C','link-arg=avatar.res']
    for option in options:args+=['--cfg',option]
    out=work/'program.exe'
    sp.run([*args,*remaps(work),ROOT/source,'-o',out],cwd=work,check=True)
    return out,[str(a) for a in args]

def build(out):
    if git('status','--porcelain'):raise SystemExit('Commit the source before building programs.')
    out.mkdir(parents=True)
    record=dict(commit=git('rev-parse','HEAD'),tags=git('tag','--points-at','HEAD').split(),
                rustc=sp.check_output(['rustc','-vV'],text=True).splitlines(),
                resource_compiler=resource_compiler().parents[1].name,programs={})
    for name,(source,options) in PROGRAMS.items():
        results=[]
        for _ in range(2):
            with tempfile.TemporaryDirectory() as tmp:
                program,args=compile_one(name,Path(tmp).resolve())
                results.append(digest(program))
                shutil.copyfile(program,out/name)
        record['programs'][name]=dict(source=source,source_sha256=digest(ROOT/source),options=list(options),arguments=args,
                                      unsigned_sha256=results[-1],bytes=(out/name).stat().st_size,repeatable=results[0]==results[1])
        print(name,results[-1],'repeatable' if results[0]==results[1] else 'NOT repeatable',flush=True)
    pathcheck77.check(out,list(PROGRAMS))
    for name in PROGRAMS:
        if str(ROOT).encode().lower() in (out/name).read_bytes().lower():raise ValueError('Build folder in '+name)
    (out/'native-build.json').write_text(json.dumps(record,indent=2),encoding='utf8')
    print('PASS no build folder or profile in the programs')

if __name__=='__main__':build(Path(sys.argv[1]).resolve())
