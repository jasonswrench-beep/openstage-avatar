# SPDX-License-Identifier: Apache-2.0
"""Bounded project-local portrait data. Never install a project into the user's gallery."""
import hashlib,json,tempfile
from pathlib import Path
import numpy as np
import portraits24,studio20 as studio,stage44

SIZES={'skin.rgb':1200*1490*3,'profile.txt':4096,'fit.json':16384}
LIMITS={'portrait/'+k:v for k,v in {**SIZES,stage44.FULL:stage44.LENGTH}.items()}
_sessions={}

def eligible(name):
    folder=studio.PRESENTERS.get(name,(None,None))[1]
    return bool(folder and (folder.parent==studio.PERSONAL or folder in _sessions))

def validate(files,expected):
    digests=''.join(hashlib.sha256(files[n]).hexdigest() for n in SIZES)
    if hashlib.sha256(digests.encode()).hexdigest()!=expected:
        raise ValueError('The fitted portrait changed. Reopen an intact copy.')
    try:
        if len(files['skin.rgb'])!=SIZES['skin.rgb']:raise ValueError()
        info=json.loads(files['fit.json'].decode('utf8'))
        size=info['size']
        name=info['name']
        if not isinstance(name,str) or not name.strip() or len(name)>30 or not name.isprintable():raise ValueError()
        if len(size)!=2 or not all(type(v) is int and 1<=v<=100000 for v in size):raise ValueError()
        q,scale,(x,y,w,h)=portraits24.geometry(size,info['points'])
        import framing42
        if (info['motion']!='soft-neutral' or info['scale']!=scale or
                not framing42.valid([w,h,x,y],q[:2].flatten(),q[5,1],info['crop'])):raise ValueError()
        v=np.array(files['profile.txt'].decode('ascii').split(),float)
        target=np.r_[q[:2].flatten(),max(65,(q[4,0]-q[2,0])*.48),q[5,1]]
        if (v.shape!=(47,) or not np.isfinite(v).all() or not np.allclose(v[:6],target,atol=.001,rtol=0)
                or np.max(abs(v[6:]-796))>34):raise ValueError()
        if ('full_sha256' in info)!=(stage44.FULL in files):raise ValueError()
        if stage44.FULL in files:stage44.validate(files[stage44.FULL],info)
        return name
    except (KeyError,IndexError,ValueError,TypeError,OverflowError,AttributeError) as exc:
        raise ValueError('Invalid fitted portrait data.') from exc

def collect(name,expected):
    if not eligible(name):raise ValueError('Only a personal portrait can be included in a project.')
    folder=studio.PRESENTERS[name][1]
    files={}
    for key,limit in SIZES.items():
        with (folder/key).open('rb') as f:files[key]=f.read(limit+1)
        if len(files[key])>limit:raise ValueError('Portrait component is too large.')
    if 'full_sha256' in json.loads(files['fit.json']):
        path=stage44.find(folder)
        if not path:raise ValueError('Missing full presenter image.')
        with path.open('rb') as f:files[stage44.FULL]=f.read(stage44.LENGTH+1)
    validate(files,expected)
    return {'portrait/'+key:data for key,data in files.items()}

def restore(files,expected,fingerprint):
    name=validate(files,expected)
    for other in studio.PRESENTERS:
        if eligible(other) and fingerprint(other)==expected:return other
    # A fresh directory is owned by this process, not by any path specified in the archive.
    import recovery66
    temp=recovery66.Portrait(studio.CACHE/'PortraitSessions')
    folder=Path(temp.name)
    try:
        for key in SIZES:(folder/key).write_bytes(files[key])
        if stage44.FULL in files:(folder/stage44.FULL).write_bytes(files[stage44.FULL])
        used={n.casefold() for n in studio.PRESENTERS}
        label=name
        i=1
        while label.casefold() in used:
            label=f'{name} (project {i})'
            i+=1
        _sessions[folder]=temp
        studio.PRESENTERS[label]=('man',folder)
        return label
    except Exception:
        temp.cleanup()
        raise
