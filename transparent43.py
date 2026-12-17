# SPDX-License-Identifier: Apache-2.0
"""VP9 alpha output for full portraits and green-screen presenters."""
import runtime34
import json,os,subprocess as sp,tempfile
from pathlib import Path
import numpy as np
from PIL import Image
import studio20 as studio,queue37,stage44,runner12,shutil

GUIDE=('Choose a transparent PNG and keep Full transparent portrait selected. For a plain photo, '
       'choose Green screen under Background. Save the new presenter and try again. '
       'Avoid bright green clothing or accessories.')

def check_green(name):
    folder=studio.PRESENTERS[name][1]
    if stage44.find(folder):return True
    if not folder:raise ValueError(GUIDE)
    w,h,x,y=json.loads((folder/'fit.json').read_text('utf8'))['crop']
    if not (0<=x<x+w<=1200 and 0<=y<y+h<=1490):raise ValueError('Invalid framing.')
    texture=Image.frombytes('RGB',(1200,1490),(folder/'skin.rgb').read_bytes())
    a=np.asarray(texture.crop((x,y,x+w,y+h)).resize((120,149)))
    green=(a[:,:,0]<36)&(a[:,:,1]>220)&(a[:,:,2]<36)
    if not (.015<green.mean()<.85 and (green[:,:5].any() or green[:,-5:].any())):
        raise ValueError(GUIDE)

def probe(movie,frames,captions,samples=None):
    data=json.loads(sp.check_output([runtime34.media('ffprobe'),'-v','error','-show_entries',
        'stream=codec_name,codec_type,width,height:stream_tags=alpha_mode:packet=stream_index,pts_time,duration_time',
        '-of','json',movie],creationflags=studio.FLAGS))
    streams=data['streams']
    if [s['codec_name'] for s in streams]!=['vp9','opus','webvtt']:
        raise ValueError('Expected transparent video, speech and WebVTT captions.')
    v=streams[0]
    times=[[p for p in data['packets'] if p['stream_index']==i] for i in range(3)]
    if (not times[1] or (v['width'],v['height'])!=(960,1192) or len(times[0])!=frames or
            len(times[2])!=len(captions)):raise ValueError('The WebM export is incomplete.')
    # WebM muxing can shift the timeline slightly for the Opus pre-skip.
    start=float(times[0][0]['pts_time'])
    if (v.get('tags',{}).get('alpha_mode')!='1' or abs(start)>.01 or
            any(abs(float(p['pts_time'])-start-i/30)>.0011 for i,p in enumerate(times[0]))):
        raise ValueError('Transparent video timing or alpha channel changed.')
    audio=times[1]
    end=float(audio[-1]['pts_time'])+float(audio[-1]['duration_time'])
    if (abs(float(audio[0]['pts_time'])-start)>.02 or
            any(abs(float(b['pts_time'])-float(a['pts_time'])-float(a['duration_time']))>.002
                for a,b in zip(audio,audio[1:])) or
            (samples is not None and abs(end-start-samples/24000)>.022)):
        raise ValueError('Unexpected WebM soundtrack duration or timing.')
    for packet,c in zip(times[2],captions):
        if (abs(float(packet['pts_time'])-start-c['start'])>.003 or
                abs(float(packet['duration_time'])-(c['end']-c['start']))>.003):
            raise ValueError('WebM caption timing changed.')
    alpha=sp.check_output([runtime34.media('ffmpeg'),'-nostdin','-v','error','-c:v','libvpx-vp9','-i',movie,
         '-frames:v','1','-vf','alphaextract,scale=120:149','-pix_fmt','gray','-f','rawvideo','-'],
         creationflags=studio.FLAGS)
    if len(alpha)!=120*149 or min(alpha)>10 or max(alpha)<245:
        raise ValueError('Could not verify a transparent background.')
    return dict(video=dict(v,duration=frames/30),audio=dict(streams[1],duration=end-start),subtitle=streams[2])

def create(job,out,notify,cancel):
    studio.ensure_active(cancel)
    if out.suffix.lower()!='.webm':raise ValueError('Choose a WebM filename.')
    if out.exists():raise FileExistsError('Choose a new filename to keep the existing video.')
    if not out.parent.is_dir():raise ValueError('Choose an existing destination folder.')
    native=check_green(job.presenter)
    studio.CACHE.mkdir(parents=True,exist_ok=True)
    src=studio.narration(job,notify,cancel)
    take=studio.speaker(job,src,notify,cancel,alpha=bool(native))
    with queue37.slot(studio.CACHE,notify,cancel),tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        movie=Path(tmp)/'speaker.webm'
        data=json.loads((take/'manifest.json').read_text('utf8'))
        if native:
            notify('Copying verified transparent video',95)
            shutil.copyfile(take/'speaker.webm',movie)
            if runner12.digest(movie)!=data['outputs']['speaker.webm']:
                raise ValueError('Transparent video changed during export.')
        else:
            notify('Removing green and encoding transparent video',92)
            graph='format=rgba,colorkey=0x00ff00:0.105:0.30,despill=type=green,format=yuva420p'
            args=[runtime34.media('ffmpeg'),'-nostdin','-v','error','-xerror','-i',take/'speaker.mp4','-i',src/'voice.wav',
                  '-i',take/'speaker.srt','-map','0:v','-map','1:a','-map','2:s','-vf',graph,
                  '-c:v','libvpx-vp9','-pix_fmt','yuva420p','-auto-alt-ref','0','-row-mt','1',
                  '-threads','4','-deadline','realtime','-cpu-used','5','-b:v','0','-crf','22',
                  '-c:a','libopus','-b:a','96k','-c:s','webvtt','-metadata:s:s:0','language=eng',movie]
            with sp.Popen(args,creationflags=studio.FLAGS) as proc:
                try:
                    while proc.poll() is None:
                        if cancel.wait(.2):studio.ensure_active(cancel)
                    if proc.returncode:raise ValueError('Transparent WebM encoding failed. Check disk space and the media tools.')
                finally:
                    if proc.poll() is None:proc.kill()
            studio.ensure_active(cancel)
            notify('Checking transparency and captions',99)
            captions=json.loads((take/'timing.json').read_text('utf-8-sig'))['captions']
            probe(movie,data['frames'],captions,data['samples'])
        studio.ensure_active(cancel)
        if out.exists():raise FileExistsError(out)
        if os.name=='nt':movie.rename(out)
        else:os.link(movie,out)
    notify('Transparent WebM ready. Some players show black behind the presenter.',100)

    return take
