# SPDX-License-Identifier: Apache-2.0
"""Read the actual MSI database and verify every cabinet member without running the installer."""
from pathlib import Path
import ctypes as c,json,subprocess,sys,hashlib
from contextlib import contextmanager
from msi68 import BASE,OUT,MSI,NAME,NAMESPACE,link,older
api=c.WinDLL('msi')
DWORD=c.c_uint
ref=c.byref
def check(rc):
    if rc:raise OSError(rc,c.FormatError(rc))
@contextmanager
def handle(fn,*args):
    obj=DWORD()
    check(fn(*args,ref(obj)))
    try:yield obj
    finally:api.MsiCloseHandle(obj)
def records(db,sql):
    with handle(api.MsiDatabaseOpenViewW,db,sql) as view:
        check(api.MsiViewExecute(view,0))
        while True:
            rec=DWORD()
            rc=api.MsiViewFetch(view,ref(rec))
            if rc==259:break
            check(rc)
            try:yield rec
            finally:api.MsiCloseHandle(rec)
def field(rec,n):
    buf=c.create_unicode_buffer(2048)
    size=DWORD(len(buf))
    check(api.MsiRecordGetStringW(rec,n,buf,ref(size)))
    return buf.value
def rows(db,table,fields):
    keys=fields.split()
    query='SELECT '+','.join('['+s+']' for s in keys)+' FROM ['+table+']'
    query=query.replace('[',chr(96)).replace(']',chr(96))
    for rec in records(db,query):
        yield tuple(field(rec,i+1) for i in range(len(keys)))
def stream(db,name,out):
    sql="SELECT [Data] FROM [_Streams] WHERE [Name]='"+name+"'"
    buf=c.create_string_buffer(1024*1024)
    count=0
    for rec in records(db,sql.replace('[',chr(96)).replace(']',chr(96))):
        existing=out.exists()
        digest=hashlib.sha256()
        from contextlib import nullcontext
        with (nullcontext(None) if existing else out.open('xb')) as fp:
            while True:
                size=DWORD(len(buf))
                check(api.MsiRecordReadStream(rec,1,buf,ref(size)))
                if not size.value:break
                data=buf.raw[:size.value]
                digest.update(data)
                if fp is not None:fp.write(data)
        if link.digest(out)!=digest.hexdigest():raise ValueError('Cabinet changed '+name)
        count+=1
    if count!=1:raise ValueError('Missing cabinet '+name)

def inspect():
    expected=json.loads((BASE/'MSI-content.json').read_bytes())
    older.guard(expected)
    ids=json.loads((OUT/'ids.json').read_bytes())
    assert len(ids)==len(expected)==len(set(ids.values())) and set(ids.values())==set(expected)
    print('Reading',MSI.name,link.digest(MSI),flush=True)
    with handle(api.MsiOpenDatabaseW,str(MSI),None) as db:
        props=dict(rows(db,'Property','Property Value'))
        assert props['ProductName']==NAME and props['UpgradeCode'].strip('{}').lower()==str(NAMESPACE)
        print('PASS private product',props['ProductName'],props['ProductVersion'],props['ProductCode'],flush=True)
        dirs={d:(parent,name.split(':')[0].split('|')[-1]) for d,parent,name in rows(db,'Directory','Directory Directory_Parent DefaultDir')}
        assert dirs['INSTALLDIR']==('ProgramFiles64Folder',NAME),dirs['INSTALLDIR']
        menu=dict(rows(db,'Shortcut','Shortcut Target'))
        assert menu['ApplicationStartMenuShortcut']==menu['ApplicationDesktopShortcut']=='[!Path]'
        historical=NAME in {'OpenStage Avatar Review 68','OpenStage Avatar Review 71','OpenStage Avatar Review 74'}
        if historical:assert menu['UninstallShortcut']=='[System64Folder]msiexec.exe'
        else:assert 'UninstallShortcut' not in menu and not any('msiexec' in t.lower() for t in menu.values())
        if 'AvatarStandaloneShortcut' in menu:
            avatar_id,=(i for i,path in ids.items() if path=='Avatar/OpenStage Avatar.exe')
            assert menu['AvatarStandaloneShortcut']==f'[!{avatar_id}]' and len(menu)==3+int(historical)
            working=dict(rows(db,'Shortcut','Shortcut WkDir'))
            assert dirs[working['AvatarStandaloneShortcut']]==('INSTALLDIR','Avatar')
        else:
            assert len(menu)==3 and NAME in ('OpenStage Avatar Review 68','OpenStage Avatar Review 71')
        registry=list(rows(db,'Registry','Root Key Name'))
        assert len(registry)==4 and all(r=='2' and key=='Software\\OpenStage Author\\'+NAME for r,key,_ in registry)
        actions=dict(rows(db,'CustomAction','Action Type'))
        assert set(actions)=={'WixUIPrintEula','SetARPNOMODIFY','SetARPINSTALLLOCATION'}
        print('PASS isolated Program Files location, registry scope, shortcuts and action list',flush=True)
        components=dict(rows(db,'Component','Component Directory_'))
        features={key for _,key in rows(db,'FeatureComponents','Feature_ Component_')}
        cabinets=sorted((int(end),cab) for cab,end in rows(db,'Media','Cabinet LastSequence'))
        seen={}
        seq={}
        for fid,name,n,comp,order in rows(db,'File','File FileName FileSize Component_ Sequence'):
            parent=components[comp]
            parts=[name.split('|')[-1]]
            while parent!='INSTALLDIR':
                parent,leaf=dirs[parent]
                parts.append(leaf)
                if len(parts)>64:raise ValueError('Unexpected directory depth')
            rel='/'.join(parts[::-1])
            if not (comp in features and rel==ids[fid] and int(n)==expected[rel]['bytes']):raise ValueError('Wrong installed file '+rel)
            seen[fid]=rel
            seq[int(order)]=fid
        if seen!=ids or sorted(seq)!=list(range(1,len(ids)+1)):raise ValueError('Incomplete file map')
        print('PASS directory, feature, filename, sequence and byte counts for',len(ids),'MSI entries',flush=True)
        cabroot=BASE/'cabinets'
        cabroot.mkdir(exist_ok=True)
        prev=0
        for i,(end,name) in enumerate(cabinets,1):
            assert name==f'#app{i}.cab'
            target=cabroot/name[1:]
            stream(db,name[1:],target)
            print('Cabinet',i,end-prev,'members',target.stat().st_size,'bytes',link.digest(target),flush=True)
            prev=end
        if prev!=len(ids):raise ValueError('Cabinet coverage mismatch')
    return ids,expected,seq,cabinets

def extract():
    ids,expected,seq,cabinets=inspect()
    dest=BASE/'Inspected'
    dest.mkdir(exist_ok=False)
    start=1
    for i,(end,name) in enumerate(cabinets,1):
        cab=BASE/'cabinets'/name[1:]
        work=BASE/'cabinets'/str(i)
        work.mkdir()
        subprocess.run([Path('C:/Program Files/7-Zip/7z.exe'),'x','-y','-o'+str(work),cab],
                       check=True,stdout=subprocess.DEVNULL)
        keys={seq[j] for j in range(start,end+1)}
        if {p.name for p in work.iterdir()}!=keys:raise ValueError('Unexpected cabinet member')
        for k in keys:
            source=work/k
            file=dest/ids[k]
            if not file.resolve().is_relative_to(dest.resolve()) or not source.is_file():raise ValueError('Unexpected destination')
            file.parent.mkdir(parents=True,exist_ok=True)
            source.rename(file)
        start=end+1
        print('Expanded',end,'files',flush=True)
    post()
def post():
    data=json.loads((BASE/'MSI-content.json').read_bytes())
    older.tools.diff(data,older.tools.snapshot(BASE/'Inspected'))
    print('PASS',len(data),'extracted MSI hashes, manifest',link.digest(BASE/'MSI-content.json'),flush=True)
if __name__=='__main__':
    for step in sys.argv[1:]:{'inspect':inspect,'extract':extract,'post':post}[step]()
