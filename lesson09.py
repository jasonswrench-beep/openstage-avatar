# SPDX-License-Identifier: Apache-2.0
"""A timed 16:9 demonstration lesson. Five original cues for Listening.txt."""
import runtime34
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
from compare_v8 import cmd
import json,sys,subprocess as sp
import bench
NAVY='#0C1A2E'
MINT='#88E4CF'
LIGHT='#F7F7F2'
GREY='#B8C7D7'
CORAL='#FFAB91'
PAGES=[
('The moment',['“Fine. I’ll just','do it myself.”'],'A teammate takes over the task.'),
('Listen for tone',['What did','you hear?'],'Frustration, relief, or both?'),
('Check your reading',['Ask before','giving advice.'],'Your first interpretation might be wrong.'),
('Try saying it',['“It sounds like you’re','feeling stuck. What','would help?”'],'Leave room for a different perspective.'),
('Make space',['Then pause.'],'Give them room to answer.')]
def font(n,b=False):
    return ImageFont.truetype('C:/Windows/Fonts/segoeui'+('b' if b else '')+'.ttf',n)
def slide(i):
    canvas=Image.new('RGB',(1040,1080),NAVY)
    d=ImageDraw.Draw(canvas)
    section,lines,summary=PAGES[i]
    for k,h in enumerate([16,29,50,35,20]):
        x=86+10*k
        d.rounded_rectangle((x,96-h//2,x+6,96+h//2),radius=3,fill=MINT if k!=2 else CORAL)
    d.text((156,95),'OpenStage',font=font(36,True),fill=LIGHT,anchor='lm')
    d.text((951,98),'ACTIVE LISTENING',font=font(25,True),fill=GREY,anchor='rm')
    d.line((86,163,953,163),fill='#32455C',width=2)
    y=508-len(lines)*55
    d.text((86,y-68),str(i+1).zfill(2)+'    /    '+section.upper(),font=font(26,True),fill=MINT)
    size=94
    while max(d.textlength(t,font=font(size,True)) for t in lines)>866:size-=2
    for j,t in enumerate(lines):
        d.text((80,y+int(j*size*1.16)),t,font=font(size,True),fill=LIGHT,anchor='lt')
    d.text((86,y+int(len(lines)*size*1.16)+29),summary,font=font(38),fill=GREY,anchor='lt')
    for j in range(5):
        d.rounded_rectangle((86+175*j,959,248+175*j,965),3,fill=CORAL if i==j else MINT if j<i else '#384C62')
    return canvas
def export(src,dst):
    m=json.loads((src/'timing.json').read_text(encoding='utf8'))
    assert len(m['captions'])==len(PAGES)
    inputs=['-i',src/'speaker.mp4','-i',src/'speaker.srt']
    starts=[0]+[round(c['start']*30) for c in m['captions'][1:]]
    n=int(m['duration']*30+.99999)
    graph=[]
    for i,(a,b) in enumerate(zip(starts,starts[1:]+[n])):
        f=src/f'card{i}.png'
        slide(i).save(f)
        inputs+=['-framerate','30','-loop','1','-i',f]
        graph.append(f'[{i+2}:v]trim=end_frame={b-a},setpts=PTS-STARTPTS,format=yuv420p[c{i}]')
    graph+=['[c0][c1][c2][c3][c4]concat=n=5:v=1:a=0,settb=expr=1/30,setpts=N,fps=30[deck]',
            '[0:v]scale=880:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=880:1080,setsar=1[avatar]',
            '[deck][avatar]hstack=shortest=1,fps=30,setsar=1,format=yuv420p[v]']
    cmd(*inputs,'-filter_complex',';'.join(graph),'-map','[v]','-map','0:a:0','-map','1:s:0','-c:s','mov_text','-metadata:s:s:0','language=eng','-r','30','-c:a','copy','-c:v','libx264','-threads','6','-crf','16','-preset','veryfast','-movflags','+faststart',dst)
    streams=json.loads(sp.check_output([runtime34.media('ffprobe'),'-v','error','-show_streams','-of','json',dst]))['streams']
    assert [a['codec_type'] for a in streams]==['video','audio','subtitle']
    assert int(streams[0]['nb_frames'])==n and int(streams[2]['nb_frames'])>=5
    print(n,'frames, 5 captions',dst)
if __name__=='__main__':
    export(Path(sys.argv[1]),Path(sys.argv[2]))


