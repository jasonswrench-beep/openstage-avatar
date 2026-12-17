# SPDX-License-Identifier: Apache-2.0
"""Build a local, text-only component catalog from the staged Windows files."""
from pathlib import Path
import hashlib,json,os,tempfile
import inventory38

SOURCES=Path(__file__).resolve().parent/'third-party'
SUPPLEMENTS={
    ('espeakng-loader','0.2.4'):('espeakng-loader-0.2.4.txt','espeakng_loader/__init__.py','61dba6efbe6cc5ede2ab56fc9c1c4bcef36eced4'),
    ('tokenizers','0.23.3'):('tokenizers-0.23.3.txt','tokenizers/tokenizers.pyd','bce39d0bdde490fc64c707bb0320c3cca0612f95')
}
ENGINE='646d387acbc7ac2aa45e3625aa00a6835ae5d446ff8b0748298c3900b4dde258'
MODEL='f3ff3571791e39611d31c381e3a41a3af07b4987'

def blob(data):
    # Compare with GitHub's blob identifier after checkout newline conversion.
    return hashlib.sha1(b'blob '+str(len(data)).encode('ascii')+b'\0'+data,usedforsecurity=False).hexdigest()

def upstream(name,root=SOURCES):
    info=json.loads((root/'sources.json').read_text('utf8'))[name]
    data=(root/name).read_bytes().replace(b'\r\n',b'\n')
    if not data.strip() or blob(data)!=info['git_blob']:
        raise ValueError('Review changed notice '+name)
    return info['source']+'\n\n'+data.decode('utf8')

def local(root,rel):
    path=(root/rel).resolve()
    if not path.is_relative_to(root.resolve()) or not 0<path.stat().st_size<=2_000_000:
        raise ValueError('Invalid notice file')
    value=path.read_text('utf-8-sig')
    if not value.strip() or '\x00' in value:raise ValueError('Unreadable notice '+path.name)
    return value

def supplement(package,site):
    key=(package['component'].lower(),package['version'])
    if key not in SUPPLEMENTS:
        raise ValueError('Review missing notice for '+' '.join(key))
    name,rel,expected=SUPPLEMENTS[key]
    data=(site/rel).read_bytes()
    if rel.endswith('.py'):data=data.replace(b'\r\n',b'\n')
    if blob(data)!=expected:raise ValueError('Review changed component '+key[0])
    return name,upstream(name)

def catalog(root,data):
    site=root/'Runtime/Voice/site-packages'
    entries=[]
    def add(name,version,role,text):
        entries.append(dict(name=name,version=version,role=role,text=text))
    for p in data['packages']:
        role=p['role'].title()
        if p['notices']:
            parts=[rel.split('.dist-info/',1)[-1]+'\n\n'+local(root,rel) for rel in p['notices']]
        else:
            if p['role']!='narration':raise ValueError('Review missing desktop notice')
            name,text=supplement(p,site)
            parts=[text]
            p['supplement']=name
        add(p['component'],p['version'],role,'\n\n'.join(parts))
    add('OpenStage Avatar','','Application',local(root,'LICENSE'))
    for role,folder in [('Desktop','Python'),('Narration','Speech')]:
        add('Python','',role,local(root,'Runtime/'+folder+'/LICENSE.txt'))
    icons=json.loads(local(root,'avatar-icons.json'))
    add('Lucide',icons['version'],'Interface',icons['licence'])
    if inventory38.file_hash(site/'espeakng_loader/espeak-ng.dll')!=ENGINE:
        raise ValueError('Review the installed eSpeak NG engine and notices.')
    gpl=upstream('GPL-3.0.txt')
    add('eSpeak NG','1.52.0','Narration',
        'Speech engine and data supplied with espeakng-loader. The loader has a separate entry.\n'
        'https://github.com/espeak-ng/espeak-ng/tree/1.52.0\n\n'
        'Windows getopt compatibility notice\n'+upstream('espeak-ng-BSD2.txt')+'\n\n'+gpl)
    for tool in ('ffmpeg','ffprobe'):
        evidence=local(root,'Runtime/Media/'+tool+'.txt')
        if 'GNU General Public License' not in evidence or 'version 3' not in evidence:
            raise ValueError('Review the license of '+tool)
        add('FFmpeg' if tool=='ffmpeg' else 'FFprobe',evidence.splitlines()[0].split()[2],
            'Media',evidence+'\n\n'+gpl)
    if data['model_revision']!=MODEL:raise ValueError('Review the speech model revision.')
    add('Kokoro-82M',MODEL[:12],'Speech model',
        'https://huggingface.co/hexgrad/Kokoro-82M/tree/'+MODEL+'\n\n'+local(root,'LICENSE'))
    return dict(schema=1,entries=sorted(entries,key=lambda p:(p['name'].casefold(),p['role'])))

def prepare(root):
    inventory=inventory38.collect(root)
    result=catalog(root,inventory)
    raw=json.dumps(result,ensure_ascii=False,indent=2).encode('utf8')
    if len(raw)>8_000_000:raise ValueError('Review notice catalog size.')
    return raw

def install(root,raw):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage=Path(tmp)/'Notices.json'
        stage.write_bytes(raw)
        os.replace(stage,root/stage.name)
    return hashlib.sha256(raw).hexdigest()
