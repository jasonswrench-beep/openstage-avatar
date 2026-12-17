# SPDX-License-Identifier: Apache-2.0
"""Partition the script at complete caption boundaries. Export sequentially."""
from dataclasses import dataclass,replace
from pathlib import Path
import workspace77
import json,wave
import speech45 as reading
import studio20 as studio
import projects27,batch53

PRIVATE='Keep private'
SHARE='Share with learners'

MODES={'About 1 minute':60,'About 2 minutes':120,'About 3 minutes':180,
       'At blank lines':None,'Every caption':0}
OUTPUTS={'MP4 and editable projects':'mp4','Transparent WebM and projects':'webm',
         'Editable projects only':'project'}

@dataclass(frozen=True)
class Clip:
    first:int
    last:int
    seconds:int
    job:studio.Job

def plan(job,mode):
    if job.imported:raise ValueError('Choose Edit as script before splitting a recorded voice.')
    if mode not in MODES:raise ValueError('Choose how to split the script.')
    target=MODES[mode]
    lines=reading.captions(job.text)
    if not lines:raise ValueError('Enter one or more lines of narration.')
    cues={row[0]:row[1:] for row in reading.checked(job.cues,job.text)}
    result=[]
    def finish(start,end,duration):
        rows=tuple((n-start+1,*cues[n]) for n in range(start,end+1) if n in cues)
        sub=replace(job,text='\n'.join(lines[start-1:end]),cues=rows,
                    recording=job.recording if start==1 and end==len(lines) else None)
        result.append(Clip(start,end,max(1,round(duration)),sub))
    first=1
    index=0
    seconds=.30
    boundary=False
    for line in job.text.splitlines():
        if not line.strip():
            boundary=True
            continue
        index+=1
        say,pause,style=cues.get(index,reading.DEFAULT)
        speed=max(.65,min(1.5,job.speed*reading.STYLES[style][0]))
        cost=len((say or line).split())*60/(150*speed)+pause/1000
        if index>first and (boundary or target==0 or (target is not None and seconds+cost>target)):
            finish(first,index-1,seconds)
            first=index
            seconds=.30
        seconds+=cost
        boundary=False
    finish(first,index,seconds)
    return result

def with_audio(clip,source,meta,folder):
    """Retain already recorded samples even when the voice engine is unavailable."""
    job=clip.job
    if not source or job.recording is not None:return job
    captions=meta['captions']
    first,last=clip.first-1,clip.last
    start=round(captions[first]['start']*24000)
    end=round((captions[last]['start'] if last<len(captions) else meta['duration'])*24000)
    prefix=7200
    offset=(start-prefix)/24000
    def shift(row):
        return dict(row,start=round(row['start']-offset,6),end=round(row['end']-offset,6))
    phones=[dict(shift(item),line=item['line']-first) for item in meta['phonemes'] if first<=item.get('line',-1)<last]
    if not phones:raise ValueError('Missing word timing. Check the recording for this clip.')
    folder.mkdir()
    with wave.open(str(source/'voice.wav'),'rb') as src,wave.open(str(folder/'voice.wav'),'wb') as out:
        out.setparams(src.getparams())
        src.setpos(start)
        out.writeframes(bytes(prefix*2)+src.readframes(end-start))
    data=dict(meta,reading=job.cues,duration=(prefix+end-start)/24000,phonemes=phones,
              captions=[shift(c) for c in captions[first:last]])
    studio.runner12.write(folder/'timing.json',data)
    hashes=tuple(studio.runner12.digest(folder/f) for f in ('voice.wav','timing.json'))
    audio=studio.Recording(folder,job.script(),job.voice,job.speed,False,hashes,job.cues)
    return replace(job,recording=audio)

SIZES=('Corner','Medium','Full height')
SIDES=('Right','Center','Left')

def placement_sizes(session):
    # Older Author builds only accept the original three values in batch.json.
    if session and (session/'supports-half-height').is_file():
        return ('Corner','Half height','Medium','Full height')
    return SIZES

def read_targets(session):
    file=session/'slides.json'
    if not file.is_file():return ()
    if file.stat().st_size>2_000_000:raise ValueError('Too many slide titles to preview.')
    data=json.loads(file.read_text('utf8'))
    if not isinstance(data,list):raise ValueError('Invalid slide list.')
    for i,row in enumerate(data):
        if (not isinstance(row,dict) or type(row.get('number')) is not int or row['number']<1
                or row['number']!=data[0]['number']+i or not isinstance(row.get('title'),str)
                or type(row.get('occupied')) is not bool):
            raise ValueError('Check the slide list in Author.')
    return tuple(data)

def conflict(targets,count):
    for slide in targets[:count]:
        if slide['occupied']:
            return f"Slide {slide['number']} already has an avatar. Choose another starting slide or fewer clips."
    if count>len(targets):
        return f'Only {len(targets)} slides available from here. Use fewer clips or add slides in Author.'
    return ''

def author_format(job,session):
    import stage44
    return 'webm' if (session/'supports-webm').is_file() and stage44.find(studio.PRESENTERS[job.presenter][1]) else 'mp4'

def send(job,mode,session,targets,size,side,notify,cancel,description,history):
    import bridge32
    session=bridge32.checked(session)
    if (session/'input.osavatar').exists() or not targets or targets!=read_targets(session):
        raise ValueError('Open Add talking avatar on the intended slide in Author.')
    if size not in placement_sizes(session) or side not in SIDES:raise ValueError('Check the avatar placement.')
    count=len(plan(job,mode))
    problem=conflict(targets,count)
    if problem:raise ValueError(problem)
    placement=dict(count=count,size=size,side=side)
    return export(job,mode,author_format(job,session),session/'batch',notify,cancel,description,
                  placement=placement,history=history)

def export(job,mode,kind,destination,notify,cancel,description=None,*,placement=None,history=None):
    """Commit all clips together. The project being edited stays untouched."""
    import bridge32
    dest=Path(destination)
    studio.ensure_active(cancel)
    if dest.exists():raise FileExistsError('A folder with that name already exists. Choose a new folder.')
    if not dest.parent.is_dir():raise ValueError('Choose an existing destination folder.')
    if kind not in OUTPUTS.values():raise ValueError('Choose an output format.')
    if job.presenter not in studio.PRESENTERS:raise ValueError('Choose a presenter first.')
    clips=plan(job,mode)
    if kind=='webm':
        import transparent43
        transparent43.check_green(job.presenter)
    count=len(clips)
    digits=max(2,len(str(count)))
    with workspace77.staging(dest.parent,workspace77.EXPORT) as tmp, batch53.Batch(
            [clip.seconds for clip in clips],notify) as batch:
        root=Path(tmp)
        ready=root/'ready'
        private=ready if placement else ready/PRIVATE
        share=ready if placement else ready/SHARE
        editable=private/'Editable'
        editable.mkdir(parents=True)
        if not placement and kind!='project':(share/'Captions').mkdir(parents=True)
        notify('Saving the full script and reading settings',0)
        revision=projects27.save(editable/'Full script.osavatar',job,description=description)
        if not placement:
            (private if kind=='project' else share).joinpath('Transcript.txt').write_text(job.text,encoding='utf8',newline='\n')
        sound=studio.available_audio(job) if count>1 else None
        meta=studio.runner12.validate(sound)[0] if sound else None
        index=[]
        for i,clip in enumerate(clips,1):
            studio.ensure_active(cancel)
            label=f'Clip {i} of {count}'
            stem=f'Clip {i:0{digits}d}'
            project=editable/(stem+'.osavatar')
            progress=batch.progress(i-1,label)
            progress('Preparing captions',0)
            try:
                current=with_audio(clip,sound,meta,root/f'audio-{i}')
                if kind=='project':
                    projects27.save(project,current,description=description)
                else:
                    session=root/f'avatar-46-{i}'
                    session.mkdir()
                    bridge32.render(session,current,progress,cancel,description,output=kind)
                    packet=session/'result'
                    if placement:
                        session.rename(ready/str(i))
                        # bridge32.render already verified this editable project and its recording.
                        progress('Verified',100)
                        continue
                    (packet/('clip.'+kind)).rename(share/(stem+'.'+kind))
                    (packet/'clip.vtt').rename(share/'Captions'/(stem+'.vtt'))
                    (packet/'source.osavatar').rename(project)
                doc=projects27.open_project(project)
                if not doc.presenter_ok or doc.job.script()!=clip.job.script() or doc.job.cues!=clip.job.cues:
                    raise ValueError('Could not verify the saved clip.')
                index.append({'clip':stem,'first_caption':clip.first,'last_caption':clip.last,
                              'project':project.relative_to(ready).as_posix(),
                              'video':None if kind=='project' else f'{SHARE}/{stem}.{kind}'})
            except (ValueError,OSError,RuntimeError) as exc:
                raise ValueError(f'{label}, captions {clip.first} to {clip.last}. {exc}') from exc
            progress('Verified',100)
        manifest='batch.json' if placement else 'Clips.json'
        (private/manifest).write_text(json.dumps(placement or index,indent=2),encoding='utf8')
        studio.ensure_active(cancel)
        if dest.exists():raise FileExistsError('The output folder is now in use.')
        ready.rename(dest)
        if placement:
            notify('Clips ready for Author',100)
            if history is not None:
                import returns40
                try:returns40.remember(history,dest/'Editable'/'Full script.osavatar',revision)
                except (OSError,ValueError) as err:return str(err)
            return None
    notify('Editable projects saved. Keep these files private.' if kind=='project' else
           'Clips ready. Send only the Share with learners folder.',100)
    return dest

