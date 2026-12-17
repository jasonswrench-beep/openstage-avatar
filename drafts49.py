# SPDX-License-Identifier: Apache-2.0
"""Windows-only recovery for unfinished Author script edits."""
from pathlib import Path
from tempfile import TemporaryDirectory
import ctypes as ct
import hashlib,json,os,re,time

WEEK=7*24*60*60
LIMIT=16_000_000
KEY=re.compile('[0-9a-f]{64}')

class Blob(ct.Structure):
    _fields_=[('size',ct.c_uint32),('ptr',ct.c_void_p)]

def protect(data,project,*,read=False):
    # Use the signed-in local account, disallow prompts, and bind the data to this project.
    if os.name!='nt':raise OSError('Windows recovery unavailable.')
    def wrap(value):
        buf=ct.create_string_buffer(value)
        return Blob(len(value),ct.cast(buf,ct.c_void_p))
    source=wrap(data)
    entropy=wrap(('OpenStage Avatar scripts 1 '+project).encode('ascii'))
    out=Blob()
    api=ct.WinDLL('crypt32',use_last_error=True)
    fn=api.CryptUnprotectData if read else api.CryptProtectData
    fn.argtypes=[ct.POINTER(Blob),ct.c_void_p,ct.POINTER(Blob),ct.c_void_p,ct.c_void_p,ct.c_uint32,ct.POINTER(Blob)]
    fn.restype=ct.c_int
    if not fn(ct.byref(source),None,ct.byref(entropy),None,None,1,ct.byref(out)):
        raise ct.WinError(ct.get_last_error())
    try:return ct.string_at(out.ptr,out.size)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(out.ptr))

def available(folder):
    return not (folder/'author-recovery-off').exists()

def script_key(identity,src,text):
    return hashlib.sha256(json.dumps([identity,src,text],ensure_ascii=False).encode('utf8')).hexdigest()

def prune(root):
    for path in root.glob('*.draft'):
        if not KEY.fullmatch(path.stem) or path.is_symlink():continue
        try:
            if time.time()-path.stat().st_mtime>WEEK:path.unlink()
        except OSError:pass

class Draft:
    def __init__(self,folder,project):
        if not KEY.fullmatch(project):raise ValueError('Unrecognized project.')
        self.folder=Path(folder)
        self.project=project
        self.path=self.folder/'Scripts'/(project+'.draft')
        self.lease=None
        self.saved={}
        self.unmatched={}
        self.returned=set()

    def open(self,rows):
        if not available(self.folder):raise ValueError('Recovery disabled.')
        if os.name!='nt':raise OSError('Windows recovery unavailable.')
        import msvcrt
        root=self.path.parent
        root.mkdir(parents=True,exist_ok=True)
        if root.is_symlink() or self.path.is_symlink():raise OSError('Invalid draft location.')
        self.lease=self.path.with_suffix('.lock').open('a+b')
        try:
            self.lease.seek(0)
            msvcrt.locking(self.lease.fileno(),msvcrt.LK_NBLCK,1)
            prune(root)
            if not self.path.exists():return {}
            if self.path.stat().st_size>LIMIT+16384:raise ValueError('Draft too large.')
            if time.time()-self.path.stat().st_mtime>WEEK:raise ValueError('Expired draft.')
            values=json.loads(protect(self.path.read_bytes(),self.project,read=True))
            if not isinstance(values,dict):raise ValueError('Damaged draft.')
            now=time.time()
            records={}
            for key,item in values.items():
                # Preview 49 stored plain script strings inside the protected container.
                if isinstance(item,str):item={'text':item,'when':self.path.stat().st_mtime,'next':''}
                if (not KEY.fullmatch(key) or not isinstance(item,dict)
                        or not isinstance(item.get('text'),str) or '\0' in item['text']
                        or type(item.get('when')) not in (float,int) or not 0<=item['when']<=now+86400
                        or not isinstance(item.get('next'),str) or (item['next'] and not KEY.fullmatch(item['next']))):
                    raise ValueError('Damaged draft.')
                if now-item['when']<=WEEK:records[key]=item
            # A successful save acknowledges the specific returned clip and its predecessors.
            # A newer, unsent edit starting from that clip still needs recovery.
            parents={item['next']:key for key,item in records.items() if item['next']}
            for r in rows:
                if r.error or not r.saved:continue
                key=r.key
                while key in parents:
                    key=parents.pop(key)
                    records.pop(key,None)
            self.saved=values
            self._write(records)
            self.unmatched=dict(records)
            recovered={}
            for r in rows:
                key=r.key
                if r.error:continue
                # Follow multiple returns before a project save to the latest narration.
                while key in self.unmatched:
                    item=self.unmatched.pop(key)
                    recovered[r.key]=item['text']
                    if item['next']:self.returned.add(r.key)
                    key=item['next']
            return recovered
        except Exception:
            self.close()
            raise

    def flush(self,rows,*,sent=None):
        if self.lease is None or not available(self.folder):raise ValueError('Recovery unavailable.')
        current=dict(self.unmatched)
        for n,row in enumerate((r for r in rows if r.changed),1):
            previous=self.saved.get(row.key)
            if previous and previous['text']==row.text and not sent:
                # Keep the chain through a recovered edit until it is changed or discarded.
                key=row.key
                while key in self.saved and key not in current:
                    current[key]=self.saved[key]
                    key=current[key]['next']
                continue
            target=''
            if sent:
                # Same numbered file convention used by Author's receive_group.
                src=f'assets/video/{sent.name}{n:07}.{row.fmt}'
                target=script_key(row.identity,src,row.text)
            current[row.key]=dict(text=row.text,when=time.time(),next=target)
        self._write(current)

    def _write(self,current):
        if current==self.saved:return
        if current:
            data=json.dumps(current,ensure_ascii=False).encode('utf8')
            if len(data)>LIMIT:raise ValueError('Draft too large.')
            encrypted=protect(data,self.project)
            with TemporaryDirectory(dir=self.path.parent) as tmp:
                stage=Path(tmp)/'pending'
                with stage.open('xb') as f:
                    f.write(encrypted)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(stage,self.path)
        else:self.path.unlink(missing_ok=True)
        self.saved=current

    def close(self):
        if self.lease is not None:
            self.lease.close()
            self.lease=None
