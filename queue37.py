# SPDX-License-Identifier: Apache-2.0
"""One active synthesis/render step per workspace. A crashed process releases its OS lock."""
from contextlib import contextmanager
from uuid import uuid4
import os,errno

def acquire(file):
    file.seek(0)
    try:
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(file.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(file,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError as exc:
        if exc.errno in (errno.EACCES,errno.EAGAIN,errno.EDEADLK):return False
        raise
    return True

@contextmanager
def slot(cache,notify,cancel):
    from runner12 import Cancelled
    if cancel.is_set():raise Cancelled()
    cache.mkdir(parents=True,exist_ok=True)
    with (cache/'render.lock').open('a+b') as lock:
        waiting=False
        while not acquire(lock):
            if not waiting and notify:notify('Waiting for another Avatar job. You can cancel.',0)
            waiting=True
            if cancel.wait(.2):raise Cancelled()
        if cancel.is_set():raise Cancelled()
        yield

def commit(fresh,dest):
    """Only switch away from a damaged cache entry once a replacement passes verification."""
    if not dest.exists():
        fresh.rename(dest)
        return
    if not dest.is_dir() or dest.is_symlink() or getattr(dest,'is_junction',lambda:False)():
        raise ValueError('Unexpected cache entry. Check the Avatar data folder.')
    prior=dest.with_name('damaged-'+uuid4().hex)
    dest.rename(prior)
    try:fresh.rename(dest)
    except Exception:
        if not dest.exists():prior.rename(dest)
        raise
