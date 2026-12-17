# SPDX-License-Identifier: Apache-2.0
"""Private unsigned security test only. Never refresh the Phase 62 review snapshot."""
from pathlib import Path
import concurrent.futures,json,sys,os,shutil,stat
import bundle34 as bundle, integration62 as link
BASE=bundle.ROOT/'build/v65'
PREVIEW=BASE/'WindowsPreview'
bundle.OUT=link.PREVIEW=PREVIEW
bundle.RUNTIME=PREVIEW/'Runtime'
link.QA=BASE
link.APP=BASE/'OpenStage Author'
link.AVATAR=link.APP/'Avatar'
RECORD=BASE/'Avatar-content.json'
BRIDGE=link.BRIDGE

def prepare():
    import inventory38,notices59,staging59
    bundle.stage_app()
    data=inventory38.collect(PREVIEW)
    target=PREVIEW/'Notices.json'
    if json.loads(target.read_bytes())!=notices59.catalog(PREVIEW,data):raise ValueError('Refresh notices')
    data['notices']={'entries':len(json.loads(target.read_bytes())['entries']),'sha256':bundle.digest(target),
                     'upstream':json.loads((notices59.SOURCES/'sources.json').read_bytes())}
    PREVIEW.with_suffix('.inventory.json').write_text(json.dumps(data,indent=2),encoding='utf8')
    plan=staging59.plan()
    PREVIEW.with_suffix('.files.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
    if any(p.lower().endswith(('.cmd','.bat')) for p in plan['files'] if '/' not in p):
        raise ValueError('Unexpected batch launcher')
    print('Prepared private candidate',len(plan['files']),flush=True)

def snapshot(folder):
    def failed(e):raise e
    def safe(p):
        s=p.lstat()
        if getattr(s,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT or p.is_symlink():
            raise ValueError('Refusing link: '+p.name)
    safe(folder)
    names=[]
    for base,dirs,files in os.walk(folder,onerror=failed):
        for d in dirs:safe(Path(base)/d)
        for name in files:
            p=Path(base)/name
            safe(p)
            names.append(p.relative_to(folder).as_posix())
    def measure(name):
        p=folder/name
        return name,dict(bytes=p.stat().st_size,sha256=bundle.digest(p))
    with concurrent.futures.ThreadPoolExecutor(5) as pool:return dict(pool.map(measure,sorted(names)))

def diff(expected,actual):
    if expected!=actual:
        bad=sorted(n for n in expected.keys()|actual.keys() if expected.get(n)!=actual.get(n))
        raise ValueError(f'{len(bad)} content differences starting at {bad[:4]}')

def freeze():
    # This is an unsigned test build. A release must sign all Avatar programs
    # before runtime digests, component inventory, full manifest and bridge pin.
    before=snapshot(PREVIEW)
    if set(before)!=set(link.plan()):raise ValueError('Unexpected or missing preview files')
    RECORD.write_text(json.dumps(before,sort_keys=True,indent=1),encoding='utf8')
    print(len(before),'private content hashes',bundle.digest(RECORD),flush=True)

def stage():
    if link.APP.exists():raise FileExistsError('Keep prior stages. Select a fresh output directory.')
    link.stage()

def verify():
    expected=json.loads(RECORD.read_bytes())
    data=json.loads((BASE/'built.json').read_bytes())
    expected[BRIDGE]=dict(bytes=len(link.descriptor(link.plan())),sha256=data['bridge'])
    diff(expected,snapshot(link.AVATAR))
    link.verify()
    complete=snapshot(link.APP)
    diff(expected,{k[7:]:v for k,v in complete.items() if k.startswith('Avatar/')})
    manifest=BASE/'Combined-content.json'
    manifest.write_text(json.dumps(complete,sort_keys=True,indent=1),encoding='utf8')
    print('Verified',len(expected),'Avatar and',len(complete),'combined files',bundle.digest(manifest))

if __name__=='__main__':
    for name in sys.argv[1:]:
        {'prepare':prepare,'freeze':freeze,'stage':stage,'build':link.build,'verify':verify}[name]()
