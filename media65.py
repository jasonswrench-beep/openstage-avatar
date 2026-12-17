# SPDX-License-Identifier: Apache-2.0
"""Bounded cleanup of Avatar-generated media. Recovery and presenter libraries are separate."""
from contextlib import contextmanager
import os,re,stat,time
from uuid import uuid4
import queue37

GROUPS=('narration','takes','projects','author','previews')
VIDEO=('takes','previews')
DAYS=30
_LEASE=None
_BAD='Unexpected link or file in cached media. Review the Avatar data folder.'
_BUSY='Finish rendering and close other Avatar windows before clearing cached media.'

def plain(p):
    try:s=p.lstat()
    except FileNotFoundError:return None
    if (getattr(s,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT or
            not (stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode))):
        raise ValueError(_BAD)
    return s

@contextmanager
def locked(cache):
    plain(cache.parent)
    plain(cache)
    cache.mkdir(parents=True,exist_ok=True)
    path=cache/'render.lock'
    plain(path)
    with path.open('a+b') as lock:
        if not queue37.acquire(lock):raise ValueError(_BUSY)
        yield

def check_sessions(cache):
    for p in cache.glob('media-*.lock'):
        if not re.fullmatch('media-[a-f0-9]{32}[.]lock',p.name) or (_LEASE and p==_LEASE[0]):continue
        plain(p)
        with p.open('r+b') as f:
            if not queue37.acquire(f):raise ValueError(_BUSY)
        p.unlink()

def register(cache):
    # A process keeps its lease even while it is only viewing an open project.
    global _LEASE
    if _LEASE:return
    p=cache/('media-'+uuid4().hex+'.lock')
    f=p.open('x+b')
    if not queue37.acquire(f):
        f.close()
        raise ValueError(_BUSY)
    _LEASE=(p,f)

def tree(p):
    s=plain(p)
    if s is None:raise ValueError('Cached media changed. Try again.')
    if stat.S_ISDIR(s.st_mode):
        for child in p.iterdir():yield from tree(child)
    yield p,s

def inventory(cache,groups,cutoff=None,*,skipped=None):
    selected=[]
    if groups not in (GROUPS,VIDEO):raise ValueError('Unexpected cache selection.')
    for name in groups:
        folder=cache/name
        try:
            if not plain(folder):continue
            candidates=list(folder.iterdir())
        except (ValueError,OSError):
            if skipped is None:raise
            skipped.append(folder)
            continue
        for p in candidates:
            try:
                s=plain(p)
                if not s:continue
                if stat.S_ISDIR(s.st_mode):
                    if not re.fullmatch(r'(?:[a-f0-9]{64}|damaged-[a-f0-9]{32}|tmp[a-z0-9_]{8})',p.name):continue
                elif name!='previews' or not re.fullmatch(r'(?:Lesson_)?Avatar_\d{8}_\d{6}_\d{6}\.(?:mp4|webm)',p.name):
                    continue
                items=list(tree(p))
                if cutoff is None or max(v.st_mtime for _,v in items)<cutoff:selected.extend(items)
            except (ValueError,OSError,RecursionError):
                if skipped is None:raise
                skipped.append(p)
    return selected

def remove(cache,items):
    # Never follow a redirect or recursively erase uninspected additions.
    for p,s in items:
        for parent in p.relative_to(cache).parents:
            if not plain(cache/parent):raise ValueError(_BAD)
        now=plain(p)
        if not now or (s.st_ino,s.st_size,s.st_mtime_ns)!=(now.st_ino,now.st_size,now.st_mtime_ns):
            if not now or not stat.S_ISDIR(s.st_mode) or now.st_ino!=s.st_ino:raise ValueError(_BAD)
        if stat.S_ISDIR(s.st_mode):p.rmdir()
        else:p.unlink()

def startup(cache,warn=None):
    # Register first so another instance cannot clean files used by this one.
    try:
        with locked(cache):
            register(cache)
            check_sessions(cache)
            skipped=[]
            for item in inventory(cache,GROUPS,time.time()-DAYS*86400,skipped=skipped):
                try:remove(cache,[item])
                except (OSError,ValueError):skipped.append(item[0])
        if skipped:
            if warn:warn()
            return False
    except (ValueError,OSError) as exc:
        # A busy renderer may hold the lock when another window opens.
        try:
            plain(cache.parent)
            plain(cache)
            register(cache)
        except (OSError,ValueError):pass
        if warn and str(exc)!=_BUSY:warn()
        return False
    return True

def clear(cache,confirm,groups=GROUPS):
    with locked(cache):
        check_sessions(cache)
        items=inventory(cache,groups)
        size=sum(s.st_size for _,s in items if stat.S_ISREG(s.st_mode))
        if not items:return 0
        if not confirm(size):return None
        remove(cache,items)
        return len(items)

def dialog(app,video=False,parent=None):
    import studio20
    from tkinter import messagebox
    parent=parent or app.w
    title='Clear cached videos' if video else 'Clear cached media'
    if app.busy:
        messagebox.showinfo(title,_BUSY,parent=parent)
        return
    if not video and any(getattr(app,k,None) is not None for k in ('recording','previous_recording')):
        messagebox.showinfo(title,'Save your work and open a new project first. This project is using a cached recording.',parent=parent)
        return
    def ask(n):
        scope='all cached videos and previews for all presenters' if video else 'cached scripts, recordings, videos and previews'
        return messagebox.askyesno(title,f'Delete {scope} ({n:,} bytes)?\n\nSaved projects, exports, photos and recovery copies stay on this computer. '
            f'Avatar removes cached media older than {DAYS} days at startup when idle.',default='no',parent=parent)
    try:result=clear(studio20.CACHE,ask,VIDEO if video else GROUPS)
    except (OSError,ValueError) as e:
        messagebox.showerror(title,str(e)+'\nSome files may remain. Close media players and try again.',parent=parent)
        return
    if result is not None and (result or not video):
        messagebox.showinfo(title,'Cached media cleared.' if result else 'No cached media to clear.',parent=parent)
