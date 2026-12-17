# SPDX-License-Identifier: Apache-2.0
"""Temporary staging areas. Only the unfinished work stays beneath the marker."""
from contextlib import contextmanager
from pathlib import Path
import re,os
from uuid import uuid4
import media65,queue37,drafts49

MARK='.openstage-staging-v1'
IMPORT='avatar-import-'
EXPORT='avatar-export-'

def identity(path):
    return os.fsencode(os.path.normcase(str(path.resolve(strict=True))))

def contents(path,kind):
    media65.plain(path)
    items=[]
    for child in path.iterdir():
        if child.name==MARK:continue
        items.extend(media65.tree(child))
    if kind==IMPORT:
        import stage44
        allowed={'ready','ready/skin.rgb','ready/profile.txt','ready/fit.json','ready/'+stage44.FULL}
        if any(p.relative_to(path).as_posix() not in allowed for p,_ in items):
            raise ValueError('Unexpected import files.')
    return items

def finish(path):
    # Only drop the marker after all staged files have gone.
    media65.plain(path)
    if set(path.iterdir())!={path/MARK}:raise ValueError('Staging contents changed.')
    (path/MARK).unlink()
    path.rmdir()

@contextmanager
def staging(parent,kind):
    if kind not in (IMPORT,EXPORT):raise ValueError('Unexpected staging area.')
    parent=Path(parent)
    media65.plain(parent)
    path=parent/(kind+uuid4().hex)
    path.mkdir()
    marker=path/MARK
    done=False
    try:
        with marker.open('x+b') as lock:
            if not queue37.acquire(lock):raise ValueError('Cannot reserve temporary files.')
            lock.seek(1)
            lock.write(drafts49.protect(identity(path),MARK))
            lock.flush()
            try:
                yield path
            finally:
                try:
                    media65.remove(path,contents(path,kind))
                    done=True
                except (ValueError,OSError):pass
    finally:
        if done:
            try:finish(path)
            except (OSError,ValueError):pass

def sweep(parent,kind,confirm=None):
    if kind not in (EXPORT,IMPORT) or (kind==EXPORT and confirm is None):
        raise ValueError('Export cleanup needs confirmation.')
    parent=Path(parent)
    if not media65.plain(parent):return True
    complete=True
    for path in parent.glob(kind+'*'):
        if not re.fullmatch(kind+'[0-9a-f]{32}',path.name):continue
        try:
            if not media65.plain(path) or not path.is_dir():continue
            marker=path/MARK
            info=media65.plain(marker)
            if not info or not marker.is_file() or info.st_nlink!=1 or not 1<info.st_size<=65536:continue
            with marker.open('r+b') as lock:
                if not queue37.acquire(lock):continue
                lock.seek(1)
                if drafts49.protect(lock.read(65536),MARK,read=True)!=identity(path):continue
                items=contents(path,kind)
                if kind==EXPORT and not confirm(path):continue
                media65.remove(path,items)
            finish(path)
        except FileNotFoundError:continue
        except (ValueError,OSError):complete=False
    return complete
