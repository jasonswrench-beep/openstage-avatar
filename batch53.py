# SPDX-License-Identifier: Apache-2.0
"""Batch-local speech process and duration-weighted progress for sequential exports."""
from contextvars import ContextVar
from pathlib import Path
from itertools import accumulate
import json,subprocess as sp,sys

active=ContextVar('avatar_batch',default=None)

class Batch:
    def __init__(self,weights,notify):
        self.edges=list(accumulate((max(1,w) for w in weights),initial=0))
        self.notify=notify
        self.last=0
        self.process=None

    def __enter__(self):
        self.token=active.set(self if len(self.edges)>2 else None)
        return self

    def __exit__(self,*exc):
        active.reset(self.token)
        self.stop()

    def progress(self,index,label):
        start,end=self.edges[index:index+2]
        def update(message,value):
            # A renderer can finish before its editable source has been checked.
            fraction=max(0,min(100,value))/100
            self.last=max(self.last,99*(start+(end-start)*fraction)/self.edges[-1])
            self.notify(f'{label}  /  {message}',self.last)
        return update

    def stop(self):
        proc,self.process=self.process,None
        if proc is not None:
            if proc.poll() is None:proc.kill()
            proc.wait()
            proc.stdin.close()

    def record(self,python,folder,voice,speed,cancel):
        # Only private, freshly created narration folders cross this pipe.
        # The parent retains the normal audio validation and atomic cache commit.
        from runner12 import Cancelled
        if cancel.is_set():raise Cancelled()
        if self.process is None or self.process.poll() is not None:
            self.stop()
            self.process=sp.Popen([python,'-I','-B',Path(__file__).resolve()],stdin=sp.PIPE,
                                  stdout=sp.DEVNULL,stderr=sp.DEVNULL,bufsize=0,
                                  creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
        proc=self.process
        try:
            request=json.dumps([str(folder.resolve()),voice,speed])+'\n'
            proc.stdin.write(request.encode('ascii'))
            while not (folder/'complete').exists():
                if cancel.wait(.1):raise Cancelled()
                if proc.poll() is not None:
                    error=folder/'error.txt'
                    reason=error.read_text('utf8') if error.exists() else 'Check that the selected voice is installed.'
                    raise ValueError('Narration failed. '+reason)
        except BaseException:
            # Release any open files before TemporaryDirectory removes this clip.
            self.stop()
            raise

def serve():
    from functools import lru_cache
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import narrate09,voices34
    # This interpreter serves just one batch. Keep only the last voice pipeline.
    voices34.pipeline=lru_cache(maxsize=1)(voices34.pipeline)
    for line in sys.stdin.buffer:
        path,voice,speed=json.loads(line)
        folder=Path(path)
        reading=folder/'reading.json'
        try:
            narrate09.synthesize(folder/'lines.txt',folder/'voice',voice,speed,
                                 reading if reading.is_file() else None)
        except (ValueError,RuntimeError,FileNotFoundError) as exc:
            (folder/'error.txt').write_text(str(exc)[:1000],encoding='utf8')
            raise
        (folder/'complete').touch()

if __name__=='__main__':serve()
