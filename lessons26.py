# SPDX-License-Identifier: Apache-2.0
"""Attach lesson cards to nonblank script lines without changing speech timing."""
from pathlib import Path
import hashlib,json
from PIL import Image,ImageOps
import lesson13
from lesson09 import PAGES

ROOT=Path(__file__).resolve().parent

def lines(script):
    return [line.strip() for line in script.splitlines() if line.strip()]

def signature(captions):
    return hashlib.sha256('\n'.join(captions).encode('utf8')).hexdigest()

def new_card(i,caption):
    words=caption.split()
    text=' '.join(words[:9])
    if len(words)>9 or len(text)>62:text=text[:62].rstrip()+'…'
    return dict(line=i,section=f'Line {i}',title=text,detail='')

def initial(captions):
    if not captions:raise ValueError('Add narration before creating a lesson.')
    if captions==lines((ROOT/'Listening.txt').read_text('utf-8-sig')):
        return dict(course='Active listening',cards=[
            dict(line=i,section=section,title=' '.join(title),detail=detail)
            for i,(section,title,detail) in enumerate(PAGES,1)])
    if captions==lines((ROOT/'Feedback.txt').read_text('utf-8-sig')):
        return json.loads((ROOT/'Feedback.json').read_text('utf-8-sig'))
    return dict(course='My lesson',cards=[new_card(1,captions[0])])

def validate(data,captions,*,draft=False):
    def field(value,label,optional=False):
        if not isinstance(value,str) or (not optional and not draft and not value.strip()):
            raise ValueError('Enter '+label+'.')
        if len(value)>(20000 if draft else 1200) or not all(c.isprintable() or c in '\n\t' for c in value):
            raise ValueError('Check the length or characters in '+label+'.')
    if not isinstance(data,dict) or not isinstance(data.get('cards'),list):
        raise ValueError('Choose an OpenStage lesson card file.')
    field(data.get('course'),'a lesson name')
    if 'caption_hash' in data and data['caption_hash']!=signature(captions):
        raise ValueError('The narration has changed. Open the original script before loading these cards.')
    cards=data['cards']
    if not 1<=len(cards)<=32:raise ValueError('Use 1 to 32 cards.')
    previous=0
    for i,card in enumerate(cards):
        start=card.get('line') if isinstance(card,dict) else None
        if type(start)!=int or not previous<start<=len(captions) or (i==0 and start!=1):
            raise ValueError('Start on line 1 and use each card start line only once, in order.')
        previous=start
        field(card.get('section'),f'a chapter name on line {start}')
        field(card.get('title'),f'a headline on line {start}')
        field(card.get('detail',''),f'the supporting text on line {start}',True)
        steps=card.get('steps',[])
        if not isinstance(steps,list) or len(steps)>(512 if draft else 4) or (steps and card.get('detail')):
            raise ValueError(f'Use supporting text or up to four steps on line {start}.')
        for step in steps:field(step,f'a step on line {start}')
        if draft:continue
        try:lesson13.page(data,i)
        except ValueError as e:raise ValueError(f'Line {start} — {e}') from e

def save(path,data,captions):
    validate(data,captions)
    content=json.dumps(dict(data,caption_hash=signature(captions)),ensure_ascii=False,indent=2)
    with path.open('x',encoding='utf8') as stream:stream.write(content)

def read(path,captions):
    if path.stat().st_size>512000:raise ValueError('Choose a lesson card file under 500 KB.')
    data=json.loads(path.read_text('utf-8-sig'))
    validate(data,captions)
    return data

def check_timing(data,captions,meta):
    recorded=meta['captions']
    if [q['text'].strip() for q in recorded]!=captions:
        raise ValueError('The recording and script have different captions. Check the narration.')
    return lesson13.starts(data,recorded)

def preview(data,index,portrait,width=480):
    card=lesson13.page(data,index)
    frame=Image.new('RGB',(1920,1080))
    frame.paste(card,(0,0))
    frame.paste(ImageOps.fit(portrait,(880,1080),method=Image.Resampling.LANCZOS),(1040,0))
    return frame.resize((width,round(width*9/16)),Image.Resampling.LANCZOS)
