# SPDX-License-Identifier: Apache-2.0
"""Collect local evaluation component evidence. This does not authorize redistribution."""
from importlib import metadata
from pathlib import Path
import json,hashlib,sys

def file_hash(file):
    with file.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def collect(folder):
    runtime=folder/'Runtime'
    versions=[]
    for role,site in [('desktop',runtime/'Python/Lib/site-packages'),('narration',runtime/'Voice/site-packages')]:
        for d in metadata.distributions(path=[str(site)]):
            data=d.metadata
            text=data.get('License-Expression') or data.get('License') or ''
            records=[]
            for rel in (d.files or []):
                parts=rel.as_posix().split('/')
                if not parts[0].endswith('.dist-info') or '..' in parts:continue
                if not any(tag in '/'.join(parts[1:]).casefold() for tag in ('license','licence','copying','notice')):continue
                path=Path(d.locate_file(rel))
                if path.resolve().is_relative_to((site/parts[0]).resolve()) and path.resolve().is_relative_to(site.resolve()) and path.is_file():
                    records.append(path.relative_to(folder).as_posix())
            versions.append(dict(component=data['Name'],version=d.version,role=role,
                declared_license=text.splitlines()[0][:100] if text else None,notices=sorted(records)))
    model=runtime/'Voice/huggingface/hub/models--hexgrad--Kokoro-82M'
    rev=(model/'refs/main').read_text().strip()
    snapshot=model/'snapshots'/rev
    binaries=[*sorted((runtime/'Engines').glob('*.exe')),*sorted((runtime/'Media').glob('*.exe')),
              *sorted((runtime/'Python').glob('python*.exe')),runtime/'Speech/python.exe',
              snapshot/'config.json',snapshot/'kokoro-v1_0.pth',*sorted((snapshot/'voices').glob('*.pt'))]
    assert len(list((snapshot/'voices').glob('*.pt')))==28
    return dict(purpose='Internal Windows evaluation. Component metadata requires review before release.',
                model_revision=rev,packages=sorted(versions,key=lambda p:(p['role'],p['component'].casefold())),
                media_versions={f.stem:f.read_text(errors='replace').splitlines()[0] for f in (runtime/'Media').glob('*.txt')},
                files={f.relative_to(folder).as_posix():dict(sha256=file_hash(f),size=f.stat().st_size) for f in binaries},
                stock_index_sha256=file_hash(folder/'Stock/Catalog/index.json'))

if __name__=='__main__':
    import notices59
    root=Path(__file__).resolve().parent
    folder=root/'build/WindowsPreview'
    data=collect(folder)
    catalog=notices59.catalog(folder,data)
    target=folder/'Notices.json'
    if json.loads(target.read_text('utf8'))!=catalog or file_hash(target)!=json.loads((folder/'Runtime/manifest.json').read_text('utf8')).get('notices'):
        raise ValueError('The installed notices differ from this build. Refresh the app first.')
    data['notices']={'entries':len(catalog['entries']),'sha256':file_hash(target),
                     'upstream':json.loads((notices59.SOURCES/'sources.json').read_text('utf8'))}
    file=root/'build/WindowsPreview.inventory.json'
    file.write_text(json.dumps(data,indent=2,ensure_ascii=True),encoding='utf8')
    print(len(data['packages']),'Python distributions,',len(data['files']),'primary files,',
          len(catalog['entries']),'notice entries,',
          sum('supplement' in d for d in data['packages']),'supplemental notices')
