# SPDX-License-Identifier: Apache-2.0
"""Stop a real packaged Author batch, change one completed slide and retry."""
from pathlib import Path
import json,os,sys,threading,time

def run(root):
    session=root/'avatar-53-1'
    session.mkdir(parents=True)
    os.environ['OPENSTAGE_AVATAR_DATA']=str(root)
    import studio20 as studio,clips46,projects27,runtime34,runner12
    assert runtime34.PACKAGED
    os.chdir(runtime34.ROOT)
    lines=['Welcome back.','Read the brief.','Find a partner.','Choose a role.',
           'Compare notes.','Take a minute.','Share an idea.','Listen closely.',
           'Ask a question.','Review the options.','Make a decision.','Record the result.',
           'Consider the risks.','Test your plan.','Discuss the outcome.','Reflect on the lesson.']
    (session/'slides.json').write_text(json.dumps([dict(number=i+3,title=s,occupied=False) for i,s in enumerate(lines)]))
    for flag in ('supports-half-height','supports-webm'):(session/flag).touch()
    targets=clips46.read_targets(session)
    stop=threading.Event()
    dest=session/'batch'
    for retry in (False,True):
        start=time.monotonic()
        scores=[]
        hits=[]
        def report(message,n):
            assert n<=100 and (not scores or n>=scores[-1])
            scores.append(n)
            if 'Reusing verified WebM' in message:hits.append(int(message.split()[1]))
            if 'Verified' in message or 'Reusing verified' in message:print(round(time.monotonic()-start,2),message,flush=True)
            if not retry and message.startswith('Clip 7 of') and 'Frame' in message:stop.set()
        job=studio.Job('\n\n'.join(lines),presenter='Aisyah',voice='Bella',cues=((4,'',500,'Emphasized'),))
        try:
            clips46.send(job,'At blank lines',session,targets,'Half height','Left',report,stop,'Course presenter',None)
        except runner12.Cancelled:
            assert not retry and not dest.exists()
            assert len(list((studio.CACHE/'takes').glob('*/speaker.webm')))==6
            stop.clear()
            lines[2]='Work in pairs.'
            print('PASS stopped during clip seven with six complete, no partial handoff',flush=True)
            continue
        assert retry and hits==[1,2,4,5,6] and scores[-1]==100,hits
        assert json.loads((dest/'batch.json').read_text())==dict(count=len(lines),size='Half height',side='Left')
        for i,line in enumerate(lines,1):
            folder=dest/str(i)/'result'
            doc=projects27.open_project(folder/'source.osavatar')
            assert doc.presenter_ok and doc.job.script()==line and doc.job.recording.matches(doc.job)
            assert (folder/'transcript.txt').read_text()==line and line in (folder/'clip.vtt').read_text()
            assert (folder/'clip.webm').stat().st_size>10000
            if i==4:assert doc.job.cues==((1,'',500,'Emphasized'),)
        print('PASS 16 ordered slides, five verified hits, changed slide replaced, captions and editable sources',flush=True)

if __name__=='__main__':run(Path(sys.argv[1]).resolve())
