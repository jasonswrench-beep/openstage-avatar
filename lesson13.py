# SPDX-License-Identifier: Apache-2.0
"""Compose editable JSON lesson cards with a single verified presenter take."""
import runtime34
import argparse,json,math,os,subprocess as sp,tempfile,textwrap
from pathlib import Path
from PIL import Image,ImageDraw
from lesson09 import font,NAVY,MINT,LIGHT,GREY,CORAL
from compare_v8 import audio_hash
from runner12 import verified,Cancelled
import bench,gpu54,time

def wrap(d,text,size,limit,bold=False):
    f=font(size,bold)
    rows=[]
    for word in text.split():
        if d.textlength(word,font=f)>limit:return None
        if rows and d.textlength(rows[-1]+' '+word,font=f)<=limit:
            rows[-1]+=' '+word
        else:rows.append(word)
    return rows

def page(data,i):
    pages=data['cards']
    card=pages[i]
    img=Image.new('RGB',(1040,1080),NAVY)
    d=ImageDraw.Draw(img)
    def label(x,y,text,pt,color,max_width,bold=False,anchor='lm'):
        f=font(pt,bold)
        if not text.strip() or d.textlength(text,font=f)>max_width:
            raise ValueError(f'Card {i+1} text does not fit: {text}')
        d.text((x,y),text,font=f,fill=color,anchor=anchor)
    for k,h in enumerate([16,29,50,35,20]):
        x=80+10*k
        d.rounded_rectangle((x,91-h//2,x+6,91+h//2),3,fill=MINT if k!=2 else CORAL)
    label(149,90,'OpenStage',35,LIGHT,230,True)
    label(960,92,data['course'].upper(),26,GREY,550,True,'rm')
    d.line((80,158,960,158),fill='#344962',width=2)
    steps=card.get('steps',[])
    if (steps and card.get('detail')) or len(steps)>4:
        raise ValueError('Use a detail or up to four steps')
    for size in range(94,53,-2):
        rows=wrap(d,card['title'],size,880,True)
        if rows and len(rows)<=(2 if steps else 4):break
    else:raise ValueError(f'Shorten title {i+1}')
    detail=wrap(d,card.get('detail',''),39,870)
    if detail is None or len(detail)>3:raise ValueError(f'Shorten detail {i+1}')
    total=66+len(rows)*int(size*1.16)+28+len(detail)*54+len(steps)*78
    y=538-total//2
    label(80,y,f"{i+1:02}    /    "+card['section'].upper(),27,MINT,880,True)
    y+=58
    for t in rows:
        label(76,y,t,size,LIGHT,883,True,'lt')
        y+=int(size*1.16)
    y+=27
    for t in detail:
        label(80,y,t,39,GREY,875,False,'lt')
        y+=54
    for j,t in enumerate(steps):
        d.ellipse((81,y-22,125,y+22),fill=MINT)
        d.text((103,y-1),str(j+1),font=font(26,True),fill=NAVY,anchor='mm')
        label(152,y,t,38,LIGHT,808)
        y+=78
    if y>923:raise ValueError(f'Too much text on card {i+1}')
    width=880/len(pages)
    for j in range(len(pages)):
        x=80+round(j*width)
        d.rounded_rectangle((x,954,x+round(width)-8,961),3,fill=CORAL if j==i else MINT if j<i else '#384C62')
    label(80,1008,'AI presenter',23,GREY,400)
    label(960,1008,f"{i+1}  /  {len(pages)}",23,GREY,200,False,'rm')
    return img

def starts(data,captions):
    lines=[c['line'] for c in data['cards']]
    if not 1<=len(lines)<=32 or any(type(v)!=int for v in lines) or lines[0]!=1 or lines!=sorted(set(lines)) or lines[-1]>len(captions):
        raise ValueError('Use 1 to 32 ordered cards, starting at caption 1')
    frames=[0]+[round(captions[v-1]['start']*30) for v in lines[1:]]
    if len(set(frames))!=len(lines):raise ValueError('Two cards start at the same frame')
    return frames

def export(src,deck,dest,cancel=None,notify=None):
    def check():
        if cancel is not None and cancel.is_set():raise Cancelled()
    check()
    if dest.exists():raise FileExistsError(dest)
    data=deck if isinstance(deck,dict) else json.loads(deck.read_text(encoding='utf-8-sig'))
    meta=json.loads((src/'timing.json').read_text(encoding='utf-8-sig'))
    info=json.loads((src/'manifest.json').read_text())
    if not verified(src,info['key']):raise ValueError('Presenter output changed')
    marks=starts(data,meta['captions'])
    n=info['frames']
    dest.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        tmp=Path(folder)
        chapters=tmp/'chapters.txt'
        chapter=[';FFMETADATA1']
        files=['-i',src/'speaker.mp4','-i',src/'speaker.srt','-f','ffmetadata','-i',chapters]
        graph=[]
        for i,(a,b) in enumerate(zip(marks,marks[1:]+[n])):
            check()
            if b<=a:raise ValueError('Card has no frames')
            card=tmp/f'card{i}.png'
            page(data,i).save(card)
            title=data['cards'][i]['section']
            title=''.join('\\'+ch if ch in '\\=;#' else ch for ch in ' '.join(title.split()))
            chapter.extend(['[CHAPTER]','TIMEBASE=1/30',f'START={a}',f'END={b}','title='+title])
            files+=['-framerate','30','-loop','1','-i',card]
            graph.append(f'[{i+3}:v]trim=end_frame={b-a},setpts=PTS-STARTPTS,format=yuv420p[c{i}]')
        chapters.write_text('\n'.join(chapter)+'\n',encoding='utf8')
        graph+=[''.join(f'[c{i}]' for i in range(len(marks)))+
                f'concat=n={len(marks)}:v=1:a=0,settb=expr=1/30,setpts=N,fps=30[deck]',
                '[0:v]scale=880:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=880:1080,setsar=1[actor]',
                '[deck][actor]hstack=shortest=1,fps=30,setsar=1,format=yuv420p[v]']
        def compose(backend):
            out=tmp/f'lesson-{backend}.mp4'
            args=[runtime34.media('ffmpeg'),'-v','error','-xerror','-nostdin','-filter_complex_threads','4',*files,
                    '-filter_complex',';'.join(graph),'-map','[v]','-map','0:a:0','-map','1:s:0',
                    '-map_chapters','2','-metadata','title='+data['course'],'-metadata:s:s:0','language=eng',
                    *gpu54.h264(backend,6),'-c:a','copy',
                    '-c:s','mov_text','-movflags','+faststart',out]
            check()
            with sp.Popen(args,creationflags=getattr(sp,'CREATE_NO_WINDOW',0)) as process:
                last_size=-1
                changed=time.monotonic()
                while process.poll() is None:
                    try:process.wait(timeout=.2)
                    except sp.TimeoutExpired:
                        if cancel is not None and cancel.is_set():
                            process.terminate()
                            process.wait()
                            raise Cancelled()
                        if backend!='cpu':
                            size=out.stat().st_size if out.exists() else 0
                            if size!=last_size:last_size,changed=size,time.monotonic()
                            if time.monotonic()-changed>90:
                                process.kill()
                                process.wait()
                                raise gpu54.DeviceError('Lesson encoder stopped writing frames.')
                if process.returncode:raise RuntimeError('Could not compose lesson video. Check disk space and FFmpeg.')
            check()
            if notify:notify('Checking chapters and captions',97)
            bench.check(out,info['samples']/24000,30,n)
            if audio_hash(src/'speaker.mp4')!=audio_hash(out):raise ValueError('Audio changed')
            sub=sp.check_output([runtime34.media('ffmpeg'),'-v','error','-i',out,'-map','0:s:0','-f','srt','-']).decode()
            ref=(src/'speaker.srt').read_text(encoding='utf8')
            if sub.split()!=ref.split():raise ValueError('Caption contents or timing changed')
            cues=json.loads(sp.check_output([runtime34.media('ffprobe'),'-v','error','-show_chapters','-of','json',out]))['chapters']
            if [round(float(q['start_time'])*30) for q in cues]!=marks:
                raise ValueError('Chapter times changed')

            return out
        def attempt(backend):
            try:return compose(backend)
            except (ValueError,RuntimeError,sp.SubprocessError) as exc:
                check()
                if backend=='cpu':raise
                raise gpu54.DeviceError(str(exc)) from exc
        out=gpu54.render('lesson',cancel,lambda label:notify and notify('Composing lesson  /  '+label,92),attempt)
        check()
        if dest.exists():raise FileExistsError(dest)
        out.rename(dest)
        if notify is None:print(f'{dest}: {n} frames, {len(marks)} chapters, {len(meta["captions"])} captions')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('src','deck','dest'):p.add_argument(arg,type=Path)
    export(**vars(p.parse_args()))
