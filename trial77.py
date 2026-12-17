# SPDX-License-Identifier: Apache-2.0
"""Private standalone companion built against the reviewed redistribution trial."""
import json,shutil,sys,hashlib
from pathlib import Path
import bundle34,pathcheck77

ROOT=Path(__file__).resolve().parent
BASE=ROOT/'build/v77'
SOURCE=ROOT/'build/redistribution76'
OUT=BASE/'Trial'
APP=OUT/'Avatar'
CHANGES='projects27.py returns40.py recovery66.py media65.py OpenStage_Avatar.pyw portraits24.py clips46.py scroll56.py clips_ui46.py workspace77.py'.split()
def record(path):
    return dict(bytes=path.stat().st_size,sha256=bundle34.digest(path))
def encode(data):return json.dumps(data,sort_keys=True,separators=(',',':')).encode('ascii')
def stage():
    if bundle34.digest(SOURCE/'trial-index.json')!='2ef54cd6643771db5db70aacf9af1445d668023558015cbb1833ce04d44dca02':
        raise ValueError('Review the incoming Phase 76 index')
    table=json.loads((SOURCE/'trial-index.json').read_bytes())
    if not OUT.exists():shutil.copytree(SOURCE/'Trial',OUT,copy_function=shutil.copyfile)
    bridge=json.loads((SOURCE/'Trial/Avatar/AuthorBridge.json').read_bytes())
    for name in CHANGES:
        data=(ROOT/name).read_bytes()
        compile(data,name,'exec')
        (APP/name).write_bytes(data)
    exe='OpenStage Avatar.exe'
    bundle34.launcher(APP/exe)
    if str(ROOT).encode().lower() in (APP/exe).read_bytes().lower():raise ValueError('Unmapped launcher')
    for name in CHANGES+[exe]:
        info=record(APP/name)
        table['Avatar/'+name]=info
        bridge['files'][name]=info['sha256']
    (APP/'AuthorBridge.json').write_bytes(encode(bridge))
    table['Avatar/AuthorBridge.json']=record(APP/'AuthorBridge.json')
    (BASE/'trial-index.json').write_bytes(encode(table))
    (BASE/'avatar-index.json').write_bytes(encode({k[7:]:v for k,v in table.items() if k.startswith('Avatar/')}))
    print('Built trial',len(bridge['files']),'launch records',table['Avatar/AuthorBridge.json'])

def verify():
    sys.path.insert(0,str(ROOT/'build/v69/author/tools'))
    import avatar_payload as host
    table=json.loads((BASE/'trial-index.json').read_bytes())
    idx=host.read_index(BASE/'avatar-index.json')
    if idx!={k[7:]:v for k,v in table.items() if k.startswith('Avatar/')}:raise ValueError('Index mismatch')
    if {p.relative_to(OUT).as_posix() for p in OUT.rglob('*') if p.is_file()}!=set(table):
        raise ValueError('Unexpected trial contents')
    host._check_tree(APP,idx)
    print('PASS launch catalog',host._check_catalog(APP,idx),flush=True)
    for name,info in table.items():
        if record(OUT/name)!=info:raise ValueError(name)
    print('PASS all',len(table),'content hashes',flush=True)
    for name in CHANGES:
        if record(ROOT/name)!=idx[name]:raise ValueError(name)
    pathcheck77.check(OUT,table)

if __name__=='__main__':
    for action in sys.argv[1:]:{'stage':stage,'verify':verify}[action]()
