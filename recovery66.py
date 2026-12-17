# SPDX-License-Identifier: Apache-2.0
"""Windows-only local recovery. Explicitly saved projects remain portable ZIP files."""
import hashlib,io,json,os,re,tempfile,time,zipfile
from pathlib import Path
import drafts49,media65,queue37

MAGIC=b'OSAVATAR-LOCAL-1\0'
LIMIT=24_000_000
STORED=LIMIT+4096
DRAFT=re.compile(r'Draft_\d{8}_\d{6}_[0-9a-f]{10}\.osavatar')
TAG='osavatar-local-v1'
def folder(path):
    path=Path(path)
    for p in (path.parent.parent,path.parent,path):media65.plain(p)
    path.mkdir(parents=True,exist_ok=True)
    return path

def seal(raw):
    if len(raw)>LIMIT:raise ValueError('The recovery copy is too large.')
    data=MAGIC+drafts49.protect(raw,TAG)
    if len(data)>STORED or unpack(data)!=raw:raise ValueError('Could not verify protected recovery.')
    return data

def unpack(data):
    if not data.startswith(MAGIC) or len(data)>STORED:raise ValueError('Invalid local recovery copy.')
    raw=drafts49.protect(data[len(MAGIC):],TAG,read=True)
    if len(raw)>LIMIT:raise ValueError('Invalid recovery size.')
    return raw

def reader(path):
    path=Path(path)
    if path.stat().st_size>STORED:raise ValueError('This project exceeds the supported size.')
    with path.open('rb') as f:
        if f.read(len(MAGIC))!=MAGIC:
            if path.stat().st_size>LIMIT:raise ValueError('This project exceeds the supported size.')
            return path
        # Only a recovery file inside the current profile may request decryption.
        import studio20,returns40
        root=studio20.CACHE/'recovery'
        if not ((path.parent==root and DRAFT.fullmatch(path.name)) or
                (path.parent==root/'Returns' and returns40.NAME.fullmatch(path.name))):
            raise ValueError('Open this local copy through Recover draft or Recent returns.')
        folder(path.parent)
        media65.plain(path)
        return io.BytesIO(unpack(MAGIC+f.read(STORED)))

def check_member(info,limit):
    if info.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED) or info.flag_bits&1:
        raise ValueError('Unsupported compression or encryption in the project.')
    if not 0<=info.file_size<=limit:
        raise ValueError('A project component is too large.')

def read_member(archive,name,limit):
    # Allow one extra byte so the decoder cannot silently truncate a longer stream.
    import copy
    info=copy.copy(archive.getinfo(name))
    check_member(info,limit)
    declared=info.file_size
    info.file_size=declared+1
    with archive.open(info) as stream:
        data=stream.read(declared+1)
    if len(data)!=declared:raise ValueError('A project component has an incorrect size.')
    return data

def owned(p):
    s=media65.plain(p)
    if not s or s.st_size>STORED or not p.is_file():return False
    with p.open('rb') as f:
        if f.read(len(MAGIC))==MAGIC:return True
    # Only recognize legacy files containing an Avatar project.
    try:
        with zipfile.ZipFile(p) as z:
            return json.loads(read_member(z,'project.json',2_000_000)).get('format')=='OpenStage Avatar'
    except (zipfile.BadZipFile,ValueError,KeyError,AttributeError,RuntimeError):return False

def upgrade(path,*,stamp=None):
    raw=path.read_bytes()
    if raw.startswith(MAGIC):return path
    protected=seal(raw)
    dest=path if stamp is None else path.with_name(f'return-{stamp}-{hashlib.sha256(protected).hexdigest()}.osavatar')
    s=path.stat()
    with tempfile.TemporaryDirectory(dir=path.parent) as d:
        staged=Path(d)/'encrypted'
        staged.write_bytes(protected)
        os.utime(staged,ns=(s.st_atime_ns,s.st_mtime_ns))
        if path.read_bytes()!=raw:raise ValueError('Recovery changed during conversion.')
        if stamp is None:os.replace(staged,path)
        else:
            staged.rename(dest)
            path.unlink()
    return dest

def drafts(root):
    if not root.exists():return []
    folder(root)
    return [p for p in root.glob('Draft_*.osavatar') if DRAFT.fullmatch(p.name) and owned(p)]

def maintain(root):
    import returns40
    if not root.exists():return
    now=time.time()
    for p in drafts(root):
        if now-p.stat().st_mtime>drafts49.WEEK:p.unlink()
        else:upgrade(p)
    for item in returns40.recent(root/'Returns'):
        if owned(item.path):upgrade(item.path,stamp=item.stamp)
    if (root/'Scripts').exists():
        folder(root/'Scripts')
        drafts49.prune(root/'Scripts')

def disable(app):
    from tkinter import messagebox
    import returns40
    root=app.recovery_dir
    app.cancel_checkpoint()
    old=drafts(root)
    items=returns40.recent(root/'Returns')
    scripts=root/'Scripts'
    pending=[]
    if scripts.exists():
        folder(scripts)
        pending=[p for p in scripts.glob('*.draft') if drafts49.KEY.fullmatch(p.stem)
                 and media65.plain(p) and p.is_file()]
    if not old and not items and not pending:return
    if messagebox.askyesno('Remove local copies?',
        'Delete existing avatar drafts and recent returns on this computer? Saved projects and cached media stay separate.',
        parent=app.w,default='no'):
        for p in old:p.unlink()
        for item in items:item.remove()
        for p in pending:
            lock=p.with_suffix('.lock')
            media65.plain(lock)
            with lock.open('a+b') as f:
                if not queue37.acquire(f):raise ValueError('Another window is editing a script.')
                p.unlink()
        app.recovery_file=app.recovery_revision=None

def setting(app):
    root=folder(app.recovery_dir)
    flag=root/'author-recovery-off'
    media65.plain(flag)
    if app.recovery_enabled.get():
        if flag.is_file() and flag.read_bytes()==b'off\n':flag.unlink()
    else:
        if not flag.exists():
            with flag.open('xb') as f:f.write(b'off\n')
        disable(app)
    app.update_project()

def attach(session):
    # An old host has no markers. New hosts require this lease before any input is read.
    session=Path(session)
    if session.parent.name!='OpenStage-Avatar-Sessions':return None
    if not re.fullmatch(r'avatar-\d+-\d+',session.name):raise ValueError('Invalid Avatar session.')
    marker=session/'.openstage-editor-v1'
    for p in (session.parent,session,marker):
        if not media65.plain(p):raise ValueError('The Author session has ended.')
    handle=marker.open('r+b')
    if not queue37.acquire(handle):
        handle.close()
        raise ValueError('This session is already in use.')
    return handle

class Portrait:
    def __init__(self,root):
        self.name=tempfile.mkdtemp(dir=folder(root),prefix='portrait-')
        self.lock=(Path(self.name)/'.openstage-portrait').open('x+b')
        if not queue37.acquire(self.lock):raise ValueError('Cannot reserve the temporary portrait.')
        import atexit
        atexit.register(self.cleanup)
    def cleanup(self):
        if self.lock.closed:return
        import atexit
        atexit.unregister(self.cleanup)
        try:
            with self.lock:
                finish_portrait(Path(self.name))
            (Path(self.name)/'.openstage-portrait').unlink()
            Path(self.name).rmdir()
        except (ValueError,OSError):
            # A reader still has a file open. Keep the marker for the next sweep.
            pass

def finish_portrait(sub):
    import stage44
    allowed={'.openstage-portrait','skin.rgb','profile.txt','fit.json',stage44.FULL}
    media65.plain(sub)
    entries=list(sub.iterdir())
    if any(p.name not in allowed or not media65.plain(p) or not p.is_file() for p in entries):
        raise ValueError('Unexpected portrait contents.')
    for p in entries:
        if p.name!='.openstage-portrait':p.unlink()

def sweep_portraits(root):
    if not root.exists():return True
    folder(root)
    complete=True
    for sub in root.glob('portrait-*'):
        if not re.fullmatch('portrait-[a-z0-9_]{8}',sub.name):continue
        try:
            media65.plain(sub)
            lock=sub/'.openstage-portrait'
            if not media65.plain(lock):continue
            with lock.open('r+b') as f:
                if not queue37.acquire(f):continue
                finish_portrait(sub)
            lock.unlink()
            sub.rmdir()
        except FileNotFoundError:continue
        except (OSError,ValueError):complete=False
    return complete
