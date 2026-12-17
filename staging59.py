# SPDX-License-Identifier: Apache-2.0
"""Build a private, relative-path file list. Never archive the preview tree recursively."""
from pathlib import Path
from collections import Counter
import json,os,site,sys,tempfile
import bundle34 as build

EXCLUDED={'.pyc','.pyo','.pdb','.log','.osproj','.osavatar','.openscroll','.mp4',
          '.webm','.srt','.vtt','.pfx','.key','.p12','.docx','.pptx','.xlsx','.wav'}
PRIVATE={'__pycache__','.git','.cache','recovery','presenters','drafts','exports','.ssh','.aws'}

def linked(path):
    return path.is_symlink() or getattr(path,'is_junction',lambda:False)()

def runtime_files(root,original,ignore,skip=None):
    """Only consider paths also present in the corresponding runtime source."""
    if not original.is_dir():raise ValueError('Runtime input unavailable for '+root.name)
    def failed(error):raise error
    for directory,dirs,files in os.walk(root,onerror=failed):
        base=Path(directory)
        if linked(base):raise ValueError('Unexpected link in runtime')
        for name in dirs.copy():
            if base/name==skip:
                dirs.remove(name)
            elif name.casefold() in PRIVATE:
                dirs.remove(name)
                ignore['ignored folders']+=1
            elif linked(base/name):raise ValueError('Unexpected link in runtime')
        for name in files:
            p=base/name
            if linked(p):raise ValueError('Unexpected link in runtime')
            if name.endswith('._pth'):continue
            if p.suffix.casefold() in EXCLUDED or name.casefold() in {'.env','preferences.json','rendering.json'}:
                ignore['excluded files']+=1
                continue
            source=original/p.relative_to(root)
            if not source.is_file():
                ignore['outside input set']+=1
                continue
            yield p

def fixed_files():
    import stock29,studio20
    yield from build.app_files()
    yield from ('Notices.json','OpenStage Avatar.exe','branding/OpenStage_Avatar.ico',
                'Stock/Catalog/index.json','Stock/Stage/index.json','Runtime/manifest.json',
                'Runtime/Samples/index.json','Runtime/Speech/python312._pth',
                f'Runtime/Python/python{sys.version_info.major}{sys.version_info.minor}._pth')
    for n in (16,24,32,48,64,128,256):yield f'branding/{n}x{n}.png'
    catalog=stock29.approved(build.ROOT/'Stock')
    if len(catalog)!=15:raise ValueError('Review the stock selection.')
    for slug in catalog:
        for part in stock29.FILES:yield f'Stock/Catalog/{slug}/{part}'
        yield f'Stock/Stage/{slug}.rgba'
    for sample in ('listen','listen_b'):
        for part in ('voice.wav','timing.json'):yield f'build/v9/{sample}/{part}'
    for motion in ('standard','soft-neutral'):yield f'Runtime/Engines/{motion}.exe'
    for app in ('ffmpeg','ffprobe'):
        for ext in ('txt','exe'):yield f'Runtime/Media/{app}.{ext}'
    for key in studio20.VOICES.values():yield f'Runtime/Samples/{key}.wav'
    import voices34
    model=voices34.snapshot(build.RUNTIME/'Voice')
    yield 'Runtime/Voice/huggingface/hub/models--hexgrad--Kokoro-82M/refs/main'
    for name in ['config.json','kokoro-v1_0.pth']+[f'voices/{k}.pt' for k in studio20.VOICES.values()]:
        yield (model/name).relative_to(build.OUT).as_posix()

def plan():
    exclusions=Counter()
    paths=set(fixed_files())
    for rel in paths:
        path=build.OUT/rel
        if not path.is_file() or linked(path) or not path.resolve().is_relative_to(build.OUT.resolve()):
            raise ValueError('Missing or redirected application file '+rel)
    prefix=Path(sys.base_prefix)
    voice=Path(os.environ.get('OPENSTAGE_VOICE_HOME',Path.home()/'AppData/Local/com.openstageauthor.editor/narration-engine'))
    speech=Path(os.environ.get('OPENSTAGE_NARRATION_PYTHON',build.ROOT.parent/'openstage-author/dist/installer-staging/payload/python-narration/python.exe')).parent
    sections=[('Python',prefix),('Speech',speech),('Voice/site-packages',voice/'site-packages')]
    desktop=build.RUNTIME/'Python/Lib/site-packages'
    for section,source in sections:
        dest=build.RUNTIME/section
        if linked(dest) or not dest.resolve().is_relative_to(build.OUT.resolve()):raise ValueError('Redirected runtime')
        for p in runtime_files(dest,source,exclusions,desktop):paths.add(p.relative_to(build.OUT).as_posix())
    for p in runtime_files(desktop,Path(site.getusersitepackages()),exclusions):
        paths.add(p.relative_to(build.OUT).as_posix())
    data=json.loads(build.OUT.with_suffix('.inventory.json').read_text('utf8'))
    required=set(data['files'])|{f for pkg in data['packages'] for f in pkg['notices']}
    if not required<=paths:raise ValueError('Staging omitted a recorded component or notice.')
    if exclusions['outside input set']:raise ValueError('Review unexpected runtime files before staging.')
    return dict(schema=1,purpose='Local build review only',excluded=dict(exclusions),files=sorted(paths))

if __name__=='__main__':
    data=plan()
    target=build.OUT.with_suffix('.files.json')
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        p=Path(tmp)/target.name
        p.write_text(json.dumps(data,indent=2),encoding='utf8')
        os.replace(p,target)
    print(len(data['files']),'files selected for local review.',data['excluded'])
