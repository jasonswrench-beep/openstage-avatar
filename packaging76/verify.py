# SPDX-License-Identifier: Apache-2.0
"""Verify a trial against pinned inputs and report remaining evidence gaps."""
import csv,io,hashlib,base64,re,zipfile,sys,json,collections,email,subprocess
from pathlib import Path
from stage import *
from prepare import source_texts

FILES=json.loads((BASE/'trial-index.json').read_bytes())
NATIVE=('.exe','.pyd','.dll','.so','.node','.dylib')
def csvout(file,headers,rows):
    with (BASE/file).open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.writer(out)
        writer.writerow(headers)
        writer.writerows(rows)
def blocked(path,record):
    leaf=path.casefold().rsplit('/',1)[-1]
    components=path.casefold().split('/')
    return (any(k in components for k in ('espeak-ng-data','espeakng_loader','phonemizer','autocommand','_soundfile_data'))
        or leaf in {'ffmpeg.exe','ffprobe.exe','ffplay.exe','espeak-ng.dll','libespeak-ng.dll','phonemize.exe','soundfile.py'}
        or re.fullmatch(r'(?:lib)?(?:x264|x265|sndfile)[^/]*\.dll',leaf)
        or path.casefold().startswith((SITE.casefold()+'bin/','avatar/runtime/media/'))
        or any(k.startswith(('phonemizer_fork-','espeakng_loader-','autocommand-','soundfile-')) and k.endswith('.dist-info') for k in components)
        or record['sha256'] in forbidden)
forbidden=set(json.loads(read('Avatar/Runtime/manifest.json'))['tools'].values())
forbidden.update(INDEX[k]['sha256'] for k in OMIT if k.lower().endswith(NATIVE))
def verify():
    sys.path.insert(0,str(BUILD/'v69/author/tools'))
    import avatar_payload
    idx=avatar_payload.read_index(BASE/'avatar-index.json')
    avatar_payload._check_tree(AV,idx)
    pin=avatar_payload._check_catalog(AV,idx)
    require(idx=={k[7:]:v for k,v in FILES.items() if k.startswith('Avatar/')},'Manifest disagreement')
    require(set(FILES)==set(INDEX)-OMIT-{'openstage-editor.exe'}, 'Trial set mismatch')
    require(set(p.relative_to(OUTPUT).as_posix() for p in OUTPUT.rglob('*') if p.is_file())==set(FILES),'Unexpected trial file')
    print('PASS Author tree and catalog checks',pin,flush=True)
    for k,r in FILES.items():
        f=OUTPUT/k
        require(not f.lstat().st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT,k)
        require(not blocked(k,r),'Restricted: '+k)
        with f.open('rb') as stream:
            require(f.stat().st_size==r['bytes'] and hashlib.file_digest(stream,'sha256').hexdigest()==r['sha256'],k)
        if k.endswith(('.zip','.whl')):
            with zipfile.ZipFile(f) as z:
                for entry in z.namelist():
                    require(not blocked(entry,{'sha256':sha(z.read(entry))}),'Archive: '+entry)
    print('PASS',len(FILES),'files checked, restricted file markers absent, archives inspected',flush=True)
    notices=json.loads((AV/'Notices.json').read_bytes())['entries']
    require(json.loads((AV/'Runtime/manifest.json').read_bytes())['notices']==sha((AV/'Notices.json').read_bytes()),'catalog pin')
    corpus=[' '.join(item['text'].split()) for item in notices]
    for path,raw in source_texts():
        norm=' '.join(raw.decode('utf-8-sig').split())
        require(any(norm in t for t in corpus),path)
    script='import about59; data=about59.load(); assert len(data)=='+str(len(notices))+'; print("PASS About reads",len(data),"catalog entries")'
    subprocess.run([AV/'Runtime/Python/python.exe','-I','-B','-c',script],cwd=AV,check=True)
    print('PASS catalog text coverage')
    for bad in ['Avatar/Runtime/Voice/site-packages/espeak-ng-data/en','python/foo/FFPROBE.EXE','Avatar/Runtime/Media/test','libx264-164.dll',SITE+'bin/dummy.exe','phonemizer_fork-3.dist-info/METADATA','tools/libsndfile_x64.dll']:
        require(blocked(bad,{'sha256':'not-a-match'}),'Negative test '+bad)
    require(blocked('renamed.exe',{'sha256':next(iter(forbidden))}),'Renamed media')
    print('PASS 8 policy regression fixtures')
if __name__=='__main__':verify()
