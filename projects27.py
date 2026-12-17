# SPDX-License-Identifier: Apache-2.0
"""Versioned, local OpenStage Avatar projects. Only known data files are read."""
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile,ZIP_DEFLATED
import hashlib,json,os,re,io,recovery66
import lessons26 as cards
import studio20 as studio
import runner12,portable33,speech45,stage44,queue37

EXT='.osavatar'
FORMAT='OpenStage Avatar'
AUDIO=('voice.wav','timing.json')
LIMITS={'project.json':2_000_000,'voice.wav':speech45.MAX_SECONDS*48000+4096,'timing.json':6_000_000}

@dataclass
class Document:
    job:studio.Job
    deck:dict|None
    revision:str
    presenter_ok:bool
    description:str|None=None

def fingerprint(name):
    if name not in studio.PRESENTERS:return None
    actor,profile=studio.PRESENTERS[name]
    files=([profile/n for n in ('skin.rgb','profile.txt','fit.json')] if profile else
           [Path(runner12.ACTORS[actor][0])])
    if not all(f.is_file() for f in files):return None
    if profile and portable33.eligible(name):
        try:stage44.find(profile)
        except (ValueError,OSError,KeyError,TypeError):return None
    return hashlib.sha256(''.join(runner12.digest(f) for f in files).encode()).hexdigest()

def settings(job,deck):
    return dict(script=job.text,presenter=job.presenter,voice=job.voice,style=job.style,
                speed=job.speed,reading=[list(row) for row in job.cues],include_portrait=job.include_portrait,author=job.imported is not None,lesson=deck)

def check(data):
    if not isinstance(data,dict) or data.get('format')!=FORMAT or type(data.get('version')) is not int or data['version'] not in (1,2,3):
        raise ValueError('Choose a supported OpenStage Avatar project.')
    if data.get('include_portrait',False) is not (data['version'] in (2,3)):raise ValueError('Invalid portrait options.')
    if 'description' in data:
        alt=data['description']
        if not isinstance(alt,str) or '\x00' in alt or len(alt.encode('utf8'))>32000:
            raise ValueError('Invalid video alt text. Use at most 32,000 UTF-8 bytes.')
    for k in ('script','presenter','voice','style'):
        if not isinstance(data.get(k),str) or '\x00' in data[k]:raise ValueError('Invalid project settings.')
    if not data['presenter'].strip() or len(data['presenter'])>100 or not data['presenter'].isprintable():
        raise ValueError('Invalid presenter name.')
    if data['voice'] not in studio.VOICES or data['style'] not in studio.MODES or type(data.get('speed')) not in (int,float) or data['speed'] not in tuple(map(float,studio.SPEEDS)):
        raise ValueError('Unknown voice, delivery or reading speed.')
    if type(data.get('author'))!=bool or not isinstance(data.get('media'),dict):
        raise ValueError('Invalid recording settings.')
    if set(data['media']) not in (set(),set(AUDIO)) or (data['author'] and not data['media']):
        raise ValueError('The project is missing part of its recording.')
    if any(not isinstance(h,str) or not re.fullmatch('[0-9a-f]{64}',h) for h in data['media'].values()):
        raise ValueError('Invalid recording fingerprints. Open an intact project copy.')
    speech45.checked(data.get('reading',[]),data['script'],data['author'])
    if data.get('lesson') is not None:cards.validate(data['lesson'],cards.lines(data['script']),draft=True)

def check_audio(folder,data):
    meta,_=runner12.validate(folder)
    if meta.get('reading',[])!=data.get('reading',[]):
        raise ValueError('Recording uses different pronunciation or timing. Regenerate the narration.')
    if [c['text'].strip() for c in meta['captions']]!=cards.lines(data['script']):
        raise ValueError('Project captions do not match the narration.')
    if data['author']:
        if meta.get('source')!='Author Kokoro':raise ValueError('Expected an Author recording.')
    elif meta.get('voice')!=studio.VOICES[data['voice']] or meta.get('speed')!=data['speed']:
        raise ValueError('The project recording does not match the selected voice or speed.')
    for p in meta['phonemes']:
        if not (isinstance(p.get('ph'),str) and 0<=p['start']<=p['end']<=meta['duration']+.001):
            raise ValueError('Invalid speech timing in the project.')

def save(path,job,deck=None,expected=None,*,description=None,protected=False):
    path=Path(path)
    if path.suffix.lower()!=EXT:raise ValueError('Use the .osavatar extension for a project.')
    if expected is None and path.exists():raise FileExistsError('Choose a new project filename.')
    audio=studio.available_audio(job) if job.script() else None
    media={name:runner12.digest(audio/name) for name in AUDIO} if audio else {}
    data=dict(format=FORMAT,version=2 if job.include_portrait else 1,portrait=fingerprint(job.presenter),media=media,**settings(job,deck))
    if description is not None:data['description']=description
    check(data)
    portrait=portable33.collect(job.presenter,data["portrait"]) if job.include_portrait else {}
    if 'portrait/full.rgba' in portrait:data['version']=3
    if audio:check_audio(audio,data)
    raw=json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False).encode('utf8')
    if len(raw)>LIMITS['project.json']:raise ValueError('This project exceeds the supported text size.')
    with TemporaryDirectory(dir=path.parent) as temp:
        stage=Path(temp)/'save.osavatar'
        output=io.BytesIO() if protected else stage
        with ZipFile(output,'w' if protected else 'x',compression=ZIP_DEFLATED,compresslevel=3) as archive:
            archive.writestr('project.json',raw)
            for name,content in portrait.items():archive.writestr(name,content)
            for name in media:
                if (audio/name).stat().st_size>LIMITS[name]:raise ValueError('This recording is too large.')
                archive.write(audio/name,name)
        if (output.tell() if protected else stage.stat().st_size)>24_000_000:
            raise ValueError('This project is too large. Shorten the script or save without the fitted photo.')
        with ZipFile(output) as archive:
            if any(archive.read(n)!=v for n,v in portrait.items()):raise ValueError('Could not verify portrait.')
            if archive.read('project.json')!=raw or any(hashlib.sha256(archive.read(f)).hexdigest()!=h for f,h in media.items()):
                raise ValueError('The project changed while saving. Save again.')
        if protected:stage.write_bytes(recovery66.seal(output.getvalue()))
        revision=runner12.digest(stage)
        if expected is None:
            if path.exists():raise FileExistsError('Choose a new project filename.')
            stage.rename(path)
        else:
            if not path.is_file() or runner12.digest(path)!=expected:
                raise ValueError('This project changed on disk. Use Save as to keep both copies.')
            os.replace(stage,path)
    return revision

def _install_audio(stage,folder,hashes):
    """Keep healthy recordings in place. Only replace a known project cache entry."""
    if folder.is_symlink() or getattr(folder,'is_junction',lambda:False)():
        raise ValueError('Unexpected link in the project cache. Check the Avatar data folder.')
    if folder.exists():
        if not folder.is_dir() or any(p.name not in AUDIO or p.is_symlink() or not p.is_file()
                                      for p in folder.iterdir()):
            raise ValueError('Unexpected files in the project cache. Check the Avatar data folder.')
        if all((folder/name).is_file() and (folder/name).stat().st_size<=LIMITS[name]
               and runner12.digest(folder/name)==h for name,h in zip(AUDIO,hashes)):
            return
    queue37.commit(stage,folder)

def open_project(path):
    path=Path(path)
    if path.stat().st_size>recovery66.STORED:raise ValueError('This project exceeds the supported size.')
    revision=runner12.digest(path)
    with ZipFile(recovery66.reader(path)) as archive:
        names=archive.namelist()
        limits={**LIMITS,**portable33.LIMITS}
        if len(names)!=len(set(names)) or 'project.json' not in names or not set(names)<=limits.keys():
            raise ValueError('Unexpected or missing files in the project.')
        for info in archive.infolist():
            recovery66.check_member(info,limits[info.filename])
        def read(name):return recovery66.read_member(archive,name,limits[name])
        data=json.loads(read('project.json').decode('utf8'))
        check(data)
        included=data['version'] in (2,3)
        required={'project.json',*data['media']}
        parts=list(portable33.SIZES)
        if data['version']==3:parts.append('full.rgba')
        if included:required.update('portrait/'+k for k in parts)
        if set(names)!=required:raise ValueError('Incomplete or unexpected project assets.')
        if included:
            portrait={k:read('portrait/'+k) for k in parts}
            if data['media']:portable33.validate(portrait,data.get('portrait'))
        cues=speech45.checked(data.get('reading',[]),data['script'],data['author'])
        recording=None
        if data['media']:
            hashes=tuple(data['media'][name] for name in AUDIO)
            base=studio.CACHE/'projects'
            if base.is_symlink() or getattr(base,'is_junction',lambda:False)():
                raise ValueError('Unexpected link in the project cache. Check the Avatar data folder.')
            base.mkdir(exist_ok=True,parents=True)
            key=hashlib.sha256(''.join(hashes).encode()).hexdigest()
            folder=base/key
            with TemporaryDirectory(dir=base) as temp:
                stage=Path(temp)/'audio'
                stage.mkdir()
                for name,h in zip(AUDIO,hashes):
                    content=read(name)
                    if hashlib.sha256(content).hexdigest()!=h:raise ValueError('The saved recording has changed.')
                    (stage/name).write_bytes(content)
                check_audio(stage,data)
                if runner12.digest(path)!=revision:raise ValueError('The project changed while opening. Open it again.')
                _install_audio(stage,folder,hashes)
            recording=studio.Recording(folder,'\n'.join(cards.lines(data['script'])),data['voice'],
                                       data['speed'],data['author'],hashes,cues)
            recording.verify()
    if runner12.digest(path)!=revision:raise ValueError('The project changed while opening. Open it again.')
    if included:data['presenter']=portable33.restore(portrait,data.get('portrait'),fingerprint)
    current=fingerprint(data['presenter'])
    if not current or current!=data.get('portrait'):
        alias=studio.STOCK_ALIASES.get(data['presenter'])
        if alias and data.get('portrait') and fingerprint(alias)==data['portrait']:
            data['presenter']=alias
            current=data['portrait']
    job=studio.Job(data['script'],data['presenter'],data['voice'],data['style'],data['speed'],
                   recording.folder/'voice.wav' if data['author'] else None,recording,included,cues)
    return Document(job,data.get('lesson'),revision,bool(current and current==data.get('portrait')),data.get('description'))
