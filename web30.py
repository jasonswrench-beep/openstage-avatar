# SPDX-License-Identifier: Apache-2.0
"""A self-contained lesson player using the verified MP4 and its original timing."""
import base64,html,json,tempfile
from pathlib import Path
import lesson13,studio20 as studio

TEMPLATE=Path(__file__).with_name('lesson_player30.html')

def encode(f):
    return base64.b64encode(f).decode('ascii')

def vtt_stamp(t):
    ms=round(t*1000)
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}.{ms%1000:03}'

def lesson_data(deck,meta):
    captions=meta['captions']
    marks=lesson13.starts(deck,captions)
    cues=[dict(text=c['text'],start=c['start'],end=c['end']) for c in captions]
    vtt=['WEBVTT\n']
    for cue in cues:
        vtt.append(vtt_stamp(cue['start'])+' --> '+vtt_stamp(cue['end'])+'\n'+
                   html.escape(cue['text'],quote=False)+'\n')
    chapters=[]
    for i,c in enumerate(deck['cards']):
        chapters.append(dict(section=c['section'],title=c['title'],detail=c.get('detail',''),
                             steps=c.get('steps',[]),start=marks[i]/30))
    return dict(chapters=chapters,cues=cues,vtt='\n'.join(vtt)+'\n')

def page_parts(template,data,course):
    head,tail=template.split('@@MOVIE@@')
    if head.count('@@DATA@@')!=1:raise ValueError('Invalid offline player template.')
    payload=json.dumps(data,ensure_ascii=True,allow_nan=False).replace('<',r'\u003c')
    before,after=head.split('@@DATA@@')
    head=before.replace('@@COURSE@@',html.escape(course))+payload+after
    return head,tail

def write_player(out,video,data,course,cancel):
    head,tail=page_parts(TEMPLATE.read_text(encoding='utf8'),data,course)
    with out.open('x',encoding='utf8',newline='\n') as f,video.open('rb') as src:
        f.write(head)
        while chunk:=src.read(3*256*1024):
            studio.ensure_active(cancel)
            f.write(encode(chunk))
        f.write(tail)

def create(job,out,notify,cancel,lesson):
    studio.ensure_active(cancel)
    if not lesson or out.suffix.lower()!='.html':raise ValueError('Choose an HTML filename for your lesson.')
    if out.exists():raise FileExistsError('Choose a fresh name to keep the existing file.')
    if not out.parent.is_dir():raise ValueError('Choose an existing output folder.')
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        video=Path(tmp)/'lesson.mp4'
        player=Path(tmp)/'lesson.html'
        def progress(text,value):
            if value<100:notify(text,value*.95)
        take=studio.create(job,video,progress,cancel,lesson)
        studio.ensure_active(cancel)
        notify('Adding chapters and transcript',96)
        data=lesson_data(lesson,json.loads((take/'timing.json').read_text(encoding='utf8')))
        write_player(player,video,data,lesson['course'],cancel)
        studio.ensure_active(cancel)
        if out.exists():raise FileExistsError(out)
        player.rename(out)
        flags=json.loads((take/'manifest.json').read_text())['flags']
        notify(f'Review {flags} possible contact issues' if flags else 'Web lesson ready',100)
        return take
