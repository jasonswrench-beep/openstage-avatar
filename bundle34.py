# SPDX-License-Identifier: Apache-2.0
"""Build an isolated Windows evaluation copy. No network, installers or signing."""
import ast,hashlib,json,os,shutil,site,subprocess as sp,sys,tempfile
from pathlib import Path
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'build/WindowsPreview'
RUNTIME=OUT/'Runtime'
SPEECH_PATH='python312.zip\n.\n../Voice/site-packages\n'
def launcher(target,*options):
    kits=Path(os.environ['ProgramFiles(x86)'])/'Windows Kits/10/bin'
    rc=max(kits.glob('*/x64/rc.exe'),key=lambda p:tuple(map(int,p.parents[1].name.split('.'))))
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work=Path(tmp)
        shutil.copyfile(ROOT/'branding/OpenStage_Avatar.ico',work/'avatar.ico')
        (work/'avatar.rc').write_text('1 ICON "avatar.ico"\n',encoding='ascii')
        sp.run([rc,'/nologo','avatar.rc'],cwd=work,check=True)
        flags=[arg for option in options for arg in ('--cfg',option)]
        sp.run(['rustc','--edition=2021','-O','-C','strip=symbols','-C','link-arg=avatar.res',
                '--remap-path-prefix',str(ROOT)+'=Avatar',*flags,ROOT/'launcher65.rs','-o','launch.exe'],cwd=work,check=True)
        (work/'launch.exe').replace(target)
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def copy_tree(src,dest,omit=(),*,omit_root=()):
    # Only copy interpreter files, installed dependencies and specific offline model assets.
    if not src.is_dir():raise FileNotFoundError(src)
    ignore=shutil.ignore_patterns('__pycache__','*.pyc','.git','*.log',*omit)
    def filter_entries(folder,names):
        entries=ignore(folder,names)
        if Path(folder)==src:entries.update(omit_root)
        return entries
    shutil.copytree(src,dest,ignore=filter_entries,copy_function=shutil.copyfile)

def stage_runtime():
    if RUNTIME.exists():raise FileExistsError('Choose --app to refresh the app without replacing its runtime.')
    prefix=Path(sys.base_prefix)
    version=f'python{sys.version_info.major}{sys.version_info.minor}'
    packages=Path(site.getusersitepackages())
    speech=Path(os.environ.get('OPENSTAGE_NARRATION_PYTHON',ROOT.parent/'openstage-author/dist/installer-staging/payload/python-narration/python.exe')).parent
    voice=Path(os.environ.get('OPENSTAGE_VOICE_HOME',Path.home()/'AppData/Local/com.openstageauthor.editor/narration-engine'))
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        stage=Path(tmp)/'Runtime'
        py=stage/'Python'
        py.mkdir(parents=True)
        print('Preparing isolated desktop interpreter',flush=True)
        for file in ('python.exe','pythonw.exe','python3.dll',version+'.dll','vcruntime140.dll','vcruntime140_1.dll','LICENSE.txt'):
            shutil.copyfile(prefix/file,py/file)
        for sub in ('DLLs','tcl','Lib'):copy_tree(prefix/sub,py/sub,('site-packages','test','tests','idlelib','ensurepip'))
        for item in packages.iterdir():
            if item.is_dir() and (item.name in ['scipy','numpy','PIL','numpy.libs','scipy.libs','pillow.libs'] or
                    item.name.startswith(('numpy-','scipy-','pillow-')) and item.name.endswith('.dist-info')):
                copy_tree(item,py/'Lib/site-packages'/item.name,('tests',))
        (py/(version+'._pth')).write_text('.\nDLLs\nLib\nLib/site-packages\n..\\..\\\nimport site\n',encoding='ascii')
        print('Preparing offline speech runtime',flush=True)
        copy_tree(speech,stage/'Speech',('Lib',))
        (stage/'Speech/python312._pth').write_text(SPEECH_PATH,encoding='ascii')
        copy_tree(voice/'site-packages',stage/'Voice/site-packages',('*.pth','bin-unused'),omit_root=('bin',))
        model=Path('huggingface/hub/models--hexgrad--Kokoro-82M')
        src=voice/model
        rev=(src/'refs/main').read_text().strip()
        if len(rev)!=40 or not all(c in '0123456789abcdef' for c in rev):raise ValueError('Unexpected Kokoro revision')
        import studio20 as studio
        for item in ['refs/main']+[f'snapshots/{rev}/'+n for n in ['config.json','kokoro-v1_0.pth']+['voices/'+v+'.pt' for v in studio.VOICES.values()]]:
            target=stage/'Voice'/model/item
            target.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(src/item,target)
        print('Preparing media tools',flush=True)
        media=stage/'Media'
        media.mkdir()
        for tool in ['ffmpeg','ffprobe']:
            source=Path(shutil.which(tool))
            shutil.copyfile(source,media/(tool+'.exe'))
            (media/(tool+'.txt')).write_bytes(sp.check_output([source,'-version'])+sp.check_output([source,'-L'],stderr=sp.STDOUT))
        stage.rename(RUNTIME)

def app_files():
    seen=set()
    def visit(f):
        if f in seen:return
        seen.add(f)
        for node in ast.walk(ast.parse((ROOT/f).read_text(encoding='utf-8-sig'))):
            for name in ([node.module] if isinstance(node,ast.ImportFrom) else [x.name for x in node.names] if isinstance(node,ast.Import) else []):
                part=name.split('.')[0]+'.py'
                if (ROOT/part).is_file():visit(part)
    for entry in ['OpenStage_Avatar.pyw','narrate09.py','runner12.py','samples35.py']:visit(entry)
    return sorted(seen|{'Listening.txt','Feedback.txt','Feedback.json','presenters32.json','portrait10.rs','lesson_player30.html','tracking31.js','avatar-icons.json','LICENSE'})

def runtime_inputs(runtime,voices,previous,inventory=None):
    """An app refresh must preserve the existing model and tool fingerprints."""
    import voices34
    model=voices34.snapshot(runtime/'Voice')
    inputs=[runtime/'Speech/python.exe',model/'config.json',model/'kokoro-v1_0.pth']
    inputs.extend(voices34.voice_file(model,key) for key in voices)
    speech=dict(revision=model.name,files={p.name:digest(p) for p in inputs})
    tools={n:digest(runtime/'Media'/(n+'.exe')) for n in ('ffmpeg','ffprobe')}
    if previous is None:return tools,speech
    if not isinstance(previous,dict) or previous.get('tools')!=tools:
        raise ValueError('The installed media tools differ from the previous build. Restore the runtime.')
    if previous.get('schema')==1:
        # One-time Preview 57 migration, using the separately recorded inventory.
        baseline=json.loads(inventory.read_text('utf8'))
        if model.name!=baseline['model_revision'] or any(
                speech['files'][p.name]!=baseline['files'][p.relative_to(runtime.parent).as_posix()]['sha256']
                for p in inputs):
            raise ValueError('Narration differs from the previous inventory. Restore the runtime.')
    elif previous.get('schema')!=2 or speech!=previous.get('speech'):
        raise ValueError('Narration differs from the previous build. Restore the runtime.')
    return tools,speech

def stage_app(*,fresh=False):
    if not RUNTIME.is_dir():raise FileNotFoundError('Prepare the runtime first.')
    import stock29,studio20 as studio
    manifest=RUNTIME/'manifest.json'
    previous=None if fresh else json.loads(manifest.read_text('utf8'))
    if not fresh and not isinstance(previous,dict):raise ValueError('Invalid runtime manifest.')
    tools,speech=runtime_inputs(RUNTIME,studio.VOICES.values(),previous,OUT.with_suffix('.inventory.json'))
    previous=previous or {}
    print('Preparing app and stock presenters',flush=True)
    for n in app_files():shutil.copyfile(ROOT/n,OUT/n)
    (OUT/'branding').mkdir(exist_ok=True)
    for name in ['OpenStage_Avatar.ico',*[f'{n}x{n}.png' for n in (16,24,32,48,64,128,256)]]:
        shutil.copyfile(ROOT/'branding'/name,OUT/'branding'/name)
    catalog=stock29.approved(ROOT/'Stock')
    if len(catalog)!=15:raise ValueError('Expected the reviewed 15-presenter catalog.')
    for slug,files in catalog.items():
        for name in stock29.FILES:
            path=Path('Stock/Catalog')/slug/name
            if digest(ROOT/path)!=files[name]:raise ValueError('Stock profile changed')
            (OUT/path).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/path,OUT/path)
    import stage44
    stage=Path('Stock/Stage')
    (OUT/stage).mkdir(parents=True,exist_ok=True)
    for slug in catalog:
        full=stage44.find(ROOT/'Stock/Catalog'/slug)
        if not full:raise ValueError('Prepare stock cutouts with stage44.py first.')
        shutil.copyfile(full,OUT/stage/full.name)
    shutil.copyfile(ROOT/stage/'index.json',OUT/stage/'index.json')
    shutil.copyfile(ROOT/'Stock/Catalog/index.json',OUT/'Stock/Catalog/index.json')
    for sample in ('listen','listen_b'):
        dest=OUT/'build/v9'/sample
        dest.mkdir(exist_ok=True,parents=True)
        for n in ['timing.json','voice.wav']:shutil.copyfile(ROOT/'build/v9'/sample/n,dest/n)
    engines=RUNTIME/'Engines'
    engines.mkdir(exist_ok=True)
    workers={}
    compiler=sp.check_output(['rustc','--version'],text=True).strip()
    source=digest(OUT/'portrait10.rs')
    for name,flags in [('standard',[]),('soft-neutral',['--cfg','soft_neutral'])]:
        exe=engines/(name+'.exe')
        if not (previous.get('source')==source and previous.get('compiler')==compiler and
                exe.is_file() and previous.get('workers',{}).get(name)==digest(exe)):
            with tempfile.TemporaryDirectory(dir=engines) as tmp:
                target=Path(tmp)/exe.name
                sp.run(['rustc','--edition=2021','-O',*flags,'portrait10.rs','-o',target],cwd=ROOT,check=True)
                target.replace(exe)
        workers[name]=digest(exe)
    info=dict(schema=2,source=source,compiler=compiler,workers=workers,tools=tools,speech=speech)
    launcher(OUT/'OpenStage Avatar.exe')
    (OUT/'OpenStage Avatar.cmd').unlink(missing_ok=True)
    (RUNTIME/'Speech/python312._pth').write_text(SPEECH_PATH,encoding='ascii')
    samples=RUNTIME/'Samples'
    if (ROOT/'VoiceSamples/index.json').exists():
        samples.mkdir(exist_ok=True)
        for filename in ['index.json']+[k+'.wav' for k in studio.VOICES.values()]:
            shutil.copyfile(ROOT/'VoiceSamples'/filename,samples/filename)
    elif not (samples/'index.json').is_file():
        sp.run([RUNTIME/'Speech/python.exe','-I','-B','-u',OUT/'samples35.py',samples,*studio.VOICES.values()],cwd=OUT,check=True)
    import notices59
    info['notices']=notices59.install(OUT,notices59.prepare(OUT))
    with tempfile.TemporaryDirectory(dir=RUNTIME) as temp:
        ready=Path(temp)/'manifest.json'
        ready.write_text(json.dumps(info,indent=2),encoding='utf8')
        ready.replace(manifest)
    print('Prepared local evaluation build',OUT,flush=True)

if __name__=='__main__':
    os.chdir(ROOT)
    OUT.mkdir(exist_ok=True,parents=True)
    if '--app' not in sys.argv:stage_runtime()
    stage_app(fresh='--app' not in sys.argv)
