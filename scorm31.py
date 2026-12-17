# SPDX-License-Identifier: Apache-2.0
"""Build a single ungraded, resumable lesson for the OpenStage LMS contracts."""
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED,ZIP_STORED
import hashlib,json
import web30,studio20 as studio

RUNTIME=Path(__file__).with_name('tracking31.js')
CONTENT=('index.html','lesson.mp4','captions.vtt','transcript.txt')
VERSIONS={'SCORM 1.2':'1.2','SCORM 2004 (4th edition)':'2004'}
RULES={'Watch 90% of the video':90,'Watch 75% of the video':75,
       'Watch the entire video':100,'Learner selects Mark complete':None}

@dataclass(frozen=True)
class Options:
    version:str='1.2'
    percent:int|None=90
    def __post_init__(self):
        if self.version not in VERSIONS.values() or self.percent not in RULES.values():
            raise ValueError('Choose a supported LMS format and completion rule.')

def manifest(title,key,options):
    modern=options.version=='2004'
    ims='www.imsglobal.org/xsd/imscp_v1p1' if modern else 'www.imsproject.org/xsd/imscp_rootv1p1p2'
    adl='adlcp_v1p3' if modern else 'adlcp_rootv1p2'
    kind='scormType' if modern else 'scormtype'
    edition='2004 4th Edition' if modern else '1.2'
    extra=' xmlns:imsss="http://www.imsglobal.org/xsd/imsss"' if modern else ''
    controls=('<imsss:sequencing><imsss:deliveryControls completionSetByContent="true" '
              'objectiveSetByContent="true"/></imsss:sequencing>') if modern else ''
    title=escape(title)
    files='\n'.join(f'      <file href="{name}"/>' for name in CONTENT)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<manifest identifier="avatar-{key}" version="1.0" xmlns="http://{ims}"
 xmlns:adlcp="http://www.adlnet.org/xsd/{adl}"{extra}>
  <metadata><schema>ADL SCORM</schema><schemaversion>{edition}</schemaversion></metadata>
  <organizations default="org">
    <organization identifier="org" structure="hierarchical">
      <title>{title}</title>
      <item identifier="lesson" identifierref="resource" isvisible="true">
        <title>{title}</title>
        {controls}
      </item>
    </organization>
  </organizations>
  <resources>
    <resource identifier="resource" type="webcontent" adlcp:{kind}="sco" href="index.html">
{files}
    </resource>
  </resources>
</manifest>
'''.encode('utf8')

PANEL="""<section aria-label="Lesson progress" class="panel tools" style="margin-bottom:18px">
<progress id="coverage" max="100" value="0" aria-label="Video watched" style="accent-color:#10685c" hidden></progress>
<span id="progressMessage" role="status">Connecting to the learning platform…</span>
<button id="completeLesson" hidden>Mark complete</button>
<button id="unwatched" hidden>Go to first unwatched section</button>
<button id="retrySave" hidden>Retry save</button>
</section>"""

def prepare_files(deck,meta,options):
    data=web30.lesson_data(deck,meta)
    raw=json.dumps([data,meta['duration'],options.percent],sort_keys=True,ensure_ascii=True).encode('ascii')
    key=hashlib.sha256(raw).hexdigest()[:24]
    data['tracking']=dict(id=key,duration=meta['duration'],version=options.version,percent=options.percent)
    template=web30.TEMPLATE.read_text(encoding='utf8')
    if any(template.count('<!-- tracking-'+s+' -->')!=1 for s in ['panel','runtime']):
        raise ValueError('Reinstall the lesson player template for this version.')
    template=template.replace('<!-- tracking-panel -->',PANEL)
    template=template.replace('<!-- tracking-runtime -->','<script>\n'+RUNTIME.read_text(encoding='utf8')+'\n</script>')
    template=template.replace('</style>','.warning{color:#933216;font-weight:600}</style>')
    title=deck['course']
    head,tail=web30.page_parts(template,data,title)
    transcript=title+'\n\n'+'\n'.join(web30.vtt_stamp(c['start'])+'  '+c['text'] for c in data['cues'])+'\n'
    return {'imsmanifest.xml':manifest(title,key,options),'index.html':(head+tail).encode('utf8'),
            'captions.vtt':data['vtt'].encode('utf8'),'transcript.txt':transcript.encode('utf8')}

def verify(pack,video,cancel):
    with ZipFile(pack) as z:
        if sorted(z.namelist())!=sorted(['imsmanifest.xml',*CONTENT]):raise ValueError('Unexpected package contents.')
        manifest=ET.fromstring(z.read('imsmanifest.xml'))
        res=manifest.find('.//{*}resource')
        if res.get('href')!='index.html' or sorted(item.get('href') for item in res.findall('{*}file'))!=sorted(CONTENT):
            raise ValueError('The launch file or resource list is missing.')
        for name in ('index.html','transcript.txt','captions.vtt'):
            if not z.read(name).decode('utf8').strip():raise ValueError('An LMS resource is empty.')
        with z.open('lesson.mp4') as stored,video.open('rb') as source:
            while True:
                studio.ensure_active(cancel)
                chunk=source.read(1024*1024)
                if stored.read(1024*1024)!=chunk:raise ValueError('The packaged movie changed.')
                if not chunk:break

def pack(dest,video,deck,meta,options,cancel):
    files=prepare_files(deck,meta,options)
    with ZipFile(dest,'x',compression=ZIP_DEFLATED) as z:
        for name,data in files.items():z.writestr(name,data)
        info=ZipInfo('lesson.mp4')
        info.compress_type=ZIP_STORED
        with video.open('rb') as source,z.open(info,'w') as target:
            while chunk:=source.read(1024*1024):
                studio.ensure_active(cancel)
                target.write(chunk)
    verify(dest,video,cancel)

def create(job,out,notify,cancel,lesson,options):
    studio.ensure_active(cancel)
    if not isinstance(options,Options) or not lesson or out.suffix.lower()!='.zip':
        raise ValueError('Choose an LMS format and a ZIP filename.')
    if out.exists():raise FileExistsError('Choose another name to keep the existing package.')
    if not out.parent.is_dir():raise ValueError('Choose an existing output folder.')
    with TemporaryDirectory(dir=out.parent) as temp:
        movie=Path(temp)/'lesson.mp4'
        archive=Path(temp)/'result.zip'
        def progress(label,value):
            if value<100:notify(label,value*.95)
        take=studio.create(job,movie,progress,cancel,lesson)
        studio.ensure_active(cancel)
        meta=json.loads((take/'timing.json').read_text(encoding='utf8'))
        notify('Checking the LMS package',96)
        pack(archive,movie,lesson,meta,options,cancel)
        studio.ensure_active(cancel)
        if out.exists():raise FileExistsError(out)
        archive.rename(out)
        flags=json.loads((take/'manifest.json').read_text())['flags']
        notify(f'Review {flags} possible contact issues' if flags else 'LMS package ready',100)
        return take
