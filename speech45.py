# SPDX-License-Identifier: Apache-2.0
"""Caption-bound reading instructions, shared by the editor and local speech worker."""
from collections import Counter
from dataclasses import replace

MAX_SECONDS=300

# Speed multiplier, target gain. The worker limits gain against the actual peak.
STYLES={'Normal':(1.,1.),'Emphasized':(.90,1.18),'Softer':(.96,.78)}
PAUSES={'Default (0.19 s)':190,'No added pause':0,'0.25 s':250,'0.5 s':500,'0.75 s':750,
        '1 second':1000,'1.5 seconds':1500,'2 seconds':2000,'3 seconds':3000}
DEFAULT=('',190,'Normal')

def captions(text):
    return [s.strip() for s in text.splitlines() if s.strip()]

def keys(text):
    lines=captions(text)
    counts=Counter(lines)
    seen=Counter()
    for line in lines:
        seen[line]+=1
        yield (line,seen[line],counts[line])

def checked(rows,text,imported=False):
    if not isinstance(rows,(tuple,list)) or (imported and rows):
        raise ValueError('Reading instructions require an editable script.')
    lines=captions(text)
    result=[]
    for row in rows:
        if not isinstance(row,(tuple,list)) or len(row)!=4:raise ValueError('Invalid reading instructions.')
        index,spoken,pause,style=row
        if (type(index) is not int or not 1<=index<=len(lines) or (result and index<=result[-1][0])
            or not isinstance(spoken,str) or len(spoken)>2000 or spoken!=spoken.strip()
            or (spoken and not spoken.isprintable()) or type(pause) is not int or pause not in PAUSES.values()
            or not isinstance(style,str) or style not in STYLES or tuple(row[1:])==DEFAULT):
            raise ValueError('Check spoken text, pause and emphasis for each caption.')
        result.append(tuple(row))
    return tuple(result)

def restore(text,rows):
    anchors=list(keys(text))
    return {anchors[index-1]:tuple(values) for index,*values in checked(rows,text)}

def collect(text,mapping):
    if not mapping:return ()
    return tuple((i,*mapping[key]) for i,key in enumerate(keys(text),1) if key in mapping)

def single(job,index):
    line=job.script().splitlines()[index-1]
    rows=tuple((1,*row[1:]) for row in job.cues if row[0]==index)
    return replace(job,text=line,cues=rows)

def duration(text,cues,speed):
    lines=captions(text)
    table={i:(say,pause,style) for i,say,pause,style in cues}
    seconds=0
    for i,line in enumerate(lines,1):
        say,pause,style=table.get(i,DEFAULT)
        seconds+=len((say or line).split())*60/(150*speed*STYLES[style][0])
        if i<len(lines) or pause!=190:seconds+=pause/1000
    return round(seconds)

