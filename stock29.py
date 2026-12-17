# SPDX-License-Identifier: Apache-2.0
"""Prepare local stock candidates and build an explicitly selected presenter pack."""
import argparse,hashlib,json,re,sys,zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import portraits24 as portraits

ROOT=Path(__file__).resolve().parent/'Stock'
FILES=('skin.rgb','profile.txt','fit.json')
ID=re.compile(r'stock-(?:0[1-9]|[1-9][0-9]{1,5})')
SHA=re.compile('[a-f0-9]{64}')

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def write(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False),encoding='utf8')

def digest(data):
    return hashlib.sha256(data).hexdigest()

def title(slug):
    if not isinstance(slug,str) or not ID.fullmatch(slug):raise ValueError('Invalid stock ID')
    return 'Stock '+slug[6:]

def check_folder(d):
    name=title(d.name)
    info=read(d/'fit.json')
    if not isinstance(info,dict) or info.get('name')!=name or info.get('motion')!='soft-neutral':
        raise ValueError('Wrong stock profile')
    points=np.asarray(info['points'],dtype=float)
    q,scale,crop=portraits.geometry(info['size'],points)
    x,y,w,h=crop
    if info['crop']!=[w,h,x,y] or abs(scale-info['scale'])>1e-6:
        raise ValueError('Invalid stock crop')
    if (d/'skin.rgb').stat().st_size!=1200*1490*3:raise ValueError('Incomplete texture')
    v=np.array((d/'profile.txt').read_text(encoding='ascii').split(),float)
    if (v.shape!=(47,) or not np.isfinite(v).all() or not np.allclose(v[:4],q[:2].flatten(),atol=.001)
            or not 65<=v[4]<=119 or abs(v[5]-q[5,1])>.001 or np.max(abs(v[6:]-796))>34):
        raise ValueError('Invalid stock landmarks')
    return name

def approved(root):
    try:
        data=read(root/'Catalog'/'index.json')
        if not isinstance(data,dict) or data['version']!=1:return {}
        return {row['id']:row['files'] for row in data['presenters']
                if title(row['id'])==row['name']}
    except (OSError,ValueError,TypeError,KeyError):return {}

def entries(root=ROOT):
    items={}
    index=approved(root)
    for area in ('Catalog','Review'):
        for folder in sorted((root/area).glob('stock-*')):
            try:
                if area=='Catalog':
                    if folder.name not in index:continue
                    if index[folder.name]!={n:digest((folder/n).read_bytes()) for n in FILES}:continue
                name=check_folder(folder)
                items.setdefault(name,('man',folder))
            except (OSError,ValueError,TypeError,KeyError,IndexError,OverflowError):
                continue
    return items

def register(presenters,name,entry):
    for other,existing in presenters.items():
        if entry==existing:return other
    used={n.casefold() for n in presenters}
    suffix=1
    candidate=name
    while candidate.casefold() in used:
        candidate=f'{name} (stock {suffix})'
        suffix+=1
    presenters[candidate]=entry
    return candidate

def stage(source,root=ROOT,points=None):
    source=Path(source)
    review=root/'Review'
    review.mkdir(parents=True,exist_ok=True)
    sha=digest(source.read_bytes())
    used=set()
    for area in ('Review','Catalog'):
        for d in (root/area).glob('stock-*'):
            if not ID.fullmatch(d.name):continue
            used.add(int(d.name[6:]))
            if area=='Review' and (d/'review.json').is_file() and read(d/'review.json')['sha256']==sha:
                check_folder(d)
                return d,False
    im=portraits.load_photo(source)
    if digest(source.read_bytes())!=sha:raise ValueError('The source changed. Retry after download.')
    fit=portraits.fit(im,portraits.suggest(im) if points is None else points)
    dest=review/f'stock-{max(used,default=0)+1:02}'
    with TemporaryDirectory(dir=review) as tmp:
        _,folder=portraits.save(Path(tmp),title(dest.name),fit,[])
        write(folder/'review.json',dict(source=source.name,sha256=sha))
        fit.framed().resize((262,325)).save(folder/'thumb.png')
        preview=Path(tmp)/dest.name
        folder.rename(preview)
        check_folder(preview)
        preview.rename(dest)
    return dest,True

def signature(folder):
    check_folder(folder)
    src=read(folder/'review.json')['sha256']
    if not isinstance(src,str) or not SHA.fullmatch(src):raise ValueError('Missing source digest')
    return dict(id=folder.name,source_sha256=src,files={name:digest((folder/name).read_bytes()) for name in FILES})

def checklist(root=ROOT):
    installed=approved(root)
    return [dict(**signature(d),visual_review=False,distribution_reference='')
            for d in sorted((root/'Review').glob('stock-*')) if ID.fullmatch(d.name) and d.name not in installed]

def package(approvals,out,root=ROOT):
    """No filename, review note, source path, script or personal folder enters the pack."""
    if not isinstance(approvals,list) or not approvals:raise ValueError('Choose approved stock presenters.')
    if out.exists():raise FileExistsError(out)
    seen=set()
    sources=set()
    catalog=[]
    with TemporaryDirectory(dir=out.parent) as tmp:
        target=Path(tmp)/'stock.zip'
        with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED) as z:
            for row in approvals:
                if not isinstance(row,dict):raise ValueError('Expected a checklist item')
                slug=row.get('id')
                name=title(slug)
                ref=row.get('distribution_reference')
                if row.get('visual_review') is not True or not isinstance(ref,str) or not ref.strip():
                    raise ValueError(f'{name} needs visual review and a distribution reference.')
                folder=root/'Review'/slug
                sig=signature(folder)
                if any(row.get(k)!=v for k,v in sig.items()):raise ValueError('The reviewed fit changed. '+name)
                if slug in seen or sig['source_sha256'] in sources:raise ValueError('Duplicate stock entry')
                seen.add(slug)
                sources.add(sig['source_sha256'])
                for filename,sha in sig['files'].items():
                    data=(folder/filename).read_bytes()
                    if digest(data)!=sha:raise ValueError('Asset changed while packing')
                    z.writestr(f'Stock/Catalog/{slug}/{filename}',data)
                catalog.append(dict(id=slug,name=name,files=sig['files']))
            z.writestr('Stock/Catalog/index.json',json.dumps(dict(version=1,presenters=catalog),indent=2))
        with zipfile.ZipFile(target) as z:
            if z.testzip():raise ValueError('Corrupt presenter pack')
        target.rename(out)

def extend(batches,out,root=ROOT):
    """Rebuild the cumulative stock pack from reviewed batches and activate it locally."""
    catalog=root/'Catalog'
    current=approved(root)
    index=catalog/'index.json'
    previous=index.read_bytes() if index.exists() else None
    if previous is not None and not current:
        raise ValueError('Check the existing catalog index before extending it.')
    rows=[]
    for batch in batches:
        if not isinstance(batch,list) or not all(isinstance(row,dict) for row in batch):
            raise ValueError('Expected approval lists.')
        rows.extend(batch)
    proposed={title(row.get('id')):row.get('files') for row in rows}
    for slug,files in current.items():
        if proposed.get(title(slug))!=files:
            raise ValueError('Include the original approvals for '+title(slug))
    if out.exists():raise FileExistsError(out)
    with TemporaryDirectory(dir=out.parent) as tmp:
        pack=Path(tmp)/'stock.zip'
        package(rows,pack,root)
        catalog.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=root) as staging:
            with zipfile.ZipFile(pack) as z:z.extractall(staging)
            fresh=Path(staging)/'Stock'/'Catalog'
            ready=approved(fresh.parent)
            if len(ready)!=len(rows):raise ValueError('Incomplete pack')
            additions=[]
            for slug,files in ready.items():
                folder=catalog/slug
                if folder.exists():
                    if {f:digest((folder/f).read_bytes()) for f in FILES}!=files:
                        raise ValueError('Existing stock files differ for '+title(slug))
                else:additions.append(slug)
            # Deploy assets first. Only the final index replacement exposes new IDs.
            for slug in additions:(fresh/slug).rename(catalog/slug)
            if (index.read_bytes() if index.exists() else None)!=previous:
                raise ValueError('Catalog changed during preparation. Retry the build.')
            pack.rename(out)
            (fresh/'index.json').replace(index)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='cmd',required=True)
    scan=commands.add_parser('scan')
    scan.add_argument('portraits',nargs='*',type=Path)
    commands.add_parser('checklist').add_argument('out',type=Path)
    pack=commands.add_parser('pack')
    pack.add_argument('checklist',type=Path)
    pack.add_argument('out',type=Path)
    add=commands.add_parser('extend')
    add.add_argument('out',type=Path)
    add.add_argument('batches',type=Path,nargs='+')
    args=parser.parse_args()
    if args.cmd=='pack':
        package(read(args.checklist),args.out)
    elif args.cmd=='extend':
        extend([read(path) for path in args.batches],args.out)
    elif args.cmd=='checklist':
        with args.out.open('x',encoding='utf8') as f:json.dump(checklist(),f,indent=2)
    else:
        incoming=ROOT/'Incoming'
        incoming.mkdir(exist_ok=True,parents=True)
        failed=0
        for path in args.portraits or sorted(p for p in incoming.iterdir() if p.suffix.lower() in ('.jpg','.jpeg','.png','.webp')):
            try:
                marks=path.with_suffix('.marks.json')
                folder,new=stage(path,points=read(marks) if marks.exists() else None)
                print(folder.name,'staged' if new else 'already staged',path.name)
            except (ValueError,KeyError,TypeError,OSError,IndexError) as e:
                print(path.name,'skipped:',e,file=sys.stderr)
                failed+=1
        return int(bool(failed))
    return 0

if __name__=='__main__':sys.exit(main())
