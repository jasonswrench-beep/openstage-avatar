# SPDX-License-Identifier: Apache-2.0
"""Frame-accurate lesson rehearsal using the recording and the exporter's card clock."""
import runtime34
import ctypes,io,math,subprocess as sp,tempfile
from bisect import bisect_right
from contextlib import suppress
import wave
from PIL import Image
import lesson13,lessons26,studio20 as studio,runner12

FPS=30
SIZE=(440,540)

def stamp(seconds):
    t=max(0,int(seconds*100))
    return f'{t//6000}:{t//100%60:02}.{t%100:02}'

class Timeline:
    def __init__(self,deck,lines,meta,samples):
        self.samples=samples
        self.duration=samples/24000
        self.frames=(samples+799)//800
        self.cues=meta['captions']
        self.cue_times=[q['start'] for q in self.cues]
        self.marks=lessons26.check_timing(deck,lines,meta)
        if self.marks[-1]>=self.frames:raise ValueError('The last card starts beyond the recording.')
        self.sections=[c['section'] for c in deck['cards']]
        self.pages=[lesson13.page(deck,i).resize((520,540),Image.Resampling.LANCZOS)
                    for i in range(len(self.marks))]

    def frame(self,seconds):
        return min(self.frames-1,max(0,math.floor(seconds*FPS+1e-7)))

    def card(self,frame):
        return max(0,bisect_right(self.marks,frame)-1)

    def stop(self,index):
        return self.marks[index+1]/FPS if index+1<len(self.marks) else self.duration

    def caption(self,seconds):
        n=bisect_right(self.cue_times,seconds)-1
        return self.cues[n]['text'] if n>=0 and seconds<self.cues[n]['end'] else ''

def prepare(job,deck,notify,cancel):
    studio.ensure_active(cancel)
    lines=lessons26.lines(job.text)
    lessons26.validate(deck,lines)
    studio.CACHE.mkdir(parents=True,exist_ok=True)
    folder=studio.narration(job,notify,cancel)
    studio.ensure_active(cancel)
    meta,samples=runner12.validate(folder)
    return folder,Timeline(deck,lines,meta,samples)

class _Format(ctypes.Structure):
    _pack_=1
    _layout_='ms'
    _fields_=[('format',ctypes.c_ushort),('channels',ctypes.c_ushort),('rate',ctypes.c_uint),
              ('bytes_per_second',ctypes.c_uint),('alignment',ctypes.c_ushort),
              ('bits',ctypes.c_ushort),('extra',ctypes.c_ushort)]

class _Header(ctypes.Structure):
    _fields_=[('data',ctypes.c_void_p),('length',ctypes.c_uint),('recorded',ctypes.c_uint),
              ('user',ctypes.c_size_t),('flags',ctypes.c_uint),('loops',ctypes.c_uint),
              ('next',ctypes.c_void_p),('reserved',ctypes.c_size_t)]

class Sound:
    """Private waveOut stream. Position follows the device clock, including after seeks."""
    def __init__(self,wav):
        with wave.open(str(wav),'rb') as file:
            if file.getparams()[:3]!=(1,2,24000):raise ValueError('Expected 24 kHz mono PCM16 audio.')
            self.samples=file.getnframes()
            self.buffer=ctypes.create_string_buffer(file.readframes(self.samples))
            if len(self.buffer)!=2*self.samples+1:raise ValueError('Truncated audio.')
        self.length=round(self.samples/24)
        self.driver=ctypes.WinDLL('winmm')
        self.device=ctypes.c_void_p()
        self.header=None
        fmt=_Format(1,1,24000,48000,2,16,0)
        self.check(self.driver.waveOutOpen(ctypes.byref(self.device),-1,ctypes.byref(fmt),0,0,0))

    def check(self,code):
        if code:
            reply=ctypes.create_unicode_buffer(256)
            self.driver.waveOutGetErrorTextW(code,reply,len(reply))
            raise OSError(reply.value or f'Audio error {code}')

    def play(self,start,end):
        self.stop()
        self.begin=max(0,round(start*24000))
        limit=min(self.samples,round(end*24000))
        if self.begin>=limit:return False
        h=_Header(ctypes.addressof(self.buffer)+2*self.begin,2*(limit-self.begin))
        self.check(self.driver.waveOutPrepareHeader(self.device,ctypes.byref(h),ctypes.sizeof(h)))
        self.header=h
        self.check(self.driver.waveOutWrite(self.device,ctypes.byref(h),ctypes.sizeof(h)))
        return True

    def position(self):
        if self.header is None or self.header.flags&1:return None
        pos=(ctypes.c_uint*3)(2,0,0)
        self.check(self.driver.waveOutGetPosition(self.device,ctypes.byref(pos),ctypes.sizeof(pos)))
        rate={1:1000,2:24000,4:48000}.get(pos[0])
        if not rate:raise OSError('Audio clock unavailable.')
        return self.begin/24000+pos[1]/rate

    def stop(self):
        h=self.header
        if h is None:return
        self.check(self.driver.waveOutReset(self.device))
        self.check(self.driver.waveOutUnprepareHeader(self.device,ctypes.byref(h),ctypes.sizeof(h)))
        self.header=None

    def close(self):
        if self.device.value:
            with suppress(OSError):self.stop()
            self.driver.waveOutClose(self.device)
            self.device=ctypes.c_void_p()

class Frames:
    """Seekable JPEGs in a single temporary file. Never cache a full uncompressed movie."""
    def __init__(self):
        self.data=tempfile.TemporaryFile(dir=studio.CACHE)
        self.offsets=[0]

    def close(self):
        self.data.close()

    def get(self,index):
        a,b=self.offsets[index:index+2]
        self.data.seek(a)
        with Image.open(io.BytesIO(self.data.read(b-a))) as frame:
            return frame.convert('RGB')

    def decode(self,movie,n,notify,cancel):
        args=[runtime34.media('ffmpeg'),'-nostdin','-v','error','-xerror','-threads','3','-i',movie,'-an','-sn',
              '-vf','scale=880:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=880:1080,scale=440:540,setsar=1',
              '-c:v','mjpeg','-threads','3','-q:v','3','-f','image2pipe','-']
        with sp.Popen(args,stdout=sp.PIPE,stderr=sp.DEVNULL,creationflags=studio.FLAGS) as proc:
            buf=bytearray()
            try:
                while True:
                    studio.ensure_active(cancel)
                    chunk=proc.stdout.read1(65536)
                    if not chunk:break
                    buf.extend(chunk)
                    while (end:=buf.find(b'\xff\xd9'))>=0:
                        if not buf.startswith(b'\xff\xd8') or len(self.offsets)>n:
                            raise ValueError('Unexpected preview frame.')
                        self.data.write(buf[:end+2])
                        del buf[:end+2]
                        self.offsets.append(self.data.tell())
                        done=len(self.offsets)-1
                        if done%30==0:notify('Preparing playback',90+9*done/n)
                    if len(buf)>2000000:raise ValueError('Invalid preview image.')
                if proc.wait() or buf or len(self.offsets)!=n+1:
                    raise ValueError('Could not decode every frame. Check FFmpeg and free disk space.')
            finally:
                if proc.poll() is None:proc.kill()
        studio.ensure_active(cancel)
        self.data.flush()
        if self.get(0).size!=SIZE:raise ValueError('Incorrect preview size.')

def animate(job,folder,timeline,notify,cancel):
    studio.ensure_active(cancel)
    take=studio.speaker(job,folder,notify,cancel)
    studio.ensure_active(cancel)
    frames=Frames()
    try:
        frames.decode(take/'speaker.mp4',timeline.frames,notify,cancel)
        return frames
    except BaseException:
        frames.close()
        raise
