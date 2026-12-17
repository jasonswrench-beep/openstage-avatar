"""Local redistribution worksheet. Record file evidence and open questions without making a licensing decision."""
import json, re, email, csv
from pathlib import Path
from hashlib import sha256
from collections import Counter
ROOT=Path(__file__).resolve().parent
BASE=ROOT/'build/v71'
OUT=ROOT/'build/v73'
def normal(name):
    return re.sub(r'[-_.]+','-',name.casefold())

def main():
    index=BASE/'MSI-content.json'
    files=json.loads(index.read_bytes())
    # Before extraction the host's bundle marker is the only expected change.
    source=BASE/'Inspected'
    if not (BASE/'native-passed.json').exists():
        source=ROOT/'build/v70/OpenStage Author'
    def read(name):
        data=(source/name).read_bytes()
        if sha256(data).hexdigest()!=files[name]['sha256']:raise ValueError('Recheck '+name)
        return data
    entries=json.loads(read('Avatar/Notices.json'))['entries']
    notices={(normal(e['name']),e['version']):e['role'] for e in entries}
    docs={}
    for key in files:
        if '.dist-info/' not in key:continue
        dirname,rel=key.split('.dist-info/',1)
        if re.match('licen[cs]e|copying|notice|authors',rel,re.I):
            docs.setdefault(dirname+'.dist-info',[]).append(key)
    rows=[]
    for key in sorted(files):
        if not key.endswith('.dist-info/METADATA'):continue
        info=email.message_from_bytes(read(key))
        name=info['Name']
        version=info['Version']
        role=notices.get((normal(name),version),'') if key.startswith('Avatar/') else ''
        evidence=docs.get(key.rsplit('/',1)[0],[])
        for path in evidence:read(path)
        group=('Author' if not key.startswith('Avatar/') else
               'Avatar / vendored' if '/_vendor/' in key else 'Avatar / direct')
        declared=info.get('License-Expression') or info.get('License') or ''
        declared=' '.join(declared.split())[:150]
        rows.append((group,name,version,declared,role,' | '.join(evidence),key,files[key]['sha256']))
    OUT.mkdir(exist_ok=True)
    with (OUT/'Python-components.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['Location','Distribution','Version','Metadata label (unreviewed)','Avatar notice role','Packaged attribution files','Metadata file','Metadata SHA-256'])
        for row in rows:writer.writerow(["'"+s if s.startswith(('=','-','+','@')) else s for s in row])
    unresolved=[r[1] for r in rows if r[0].startswith('Avatar') and not r[4] and not r[5]]
    counts=Counter(row[0] for row in rows)
    summary=dict(index_sha256=sha256(index.read_bytes()).hexdigest(),files=len(files),python=counts,avatar_notice_entries=len(entries),
        direct_listed=sum(r[0]=='Avatar / direct' and bool(r[4]) for r in rows),
        vendor_documents=sum(r[0]=='Avatar / vendored' and bool(r[5]) for r in rows),
        without_catalog_or_metadata_license=unresolved,
        voice_weights=sum('/voices/' in f and f.endswith('.pt') for f in files),
        stock_sets=len(json.loads(read('Avatar/Stock/Catalog/index.json'))['presenters']),
        external_media_present=[f for f in files if Path(f).name.lower() in ('ffmpeg.exe','ffplay.exe','ffprobe.exe','espeak-ng.dll')],
        non_python_review=['Author native dependencies, Node, player and recorder','Avatar rendering engines and support DLLs','Kokoro model and individual voice rights','Portrait source records and sample recordings','Redistribution approval and third-party notices'])
    (OUT/'Review-scope.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
