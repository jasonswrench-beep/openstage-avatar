"""Create an isolated working tree from the frozen private Windows payload."""
from pathlib import Path
import hashlib, json, stat
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'build'
OUT=BUILD/'v78'
KIT=OUT/'Claude'
TRIAL=KIT/'Payload'
AV=TRIAL/'Avatar'
E=KIT/'Evidence'
V77=BUILD/'v77'
V76=BUILD/'redistribution76'
HOST=BUILD/'v69/author'
SITE=AV/'Runtime/Voice/site-packages'
def check(ok,msg):
    if not ok:raise ValueError(str(msg))
def sha(b):return hashlib.sha256(b).hexdigest()
def info(b):return {'sha256':sha(b),'bytes':len(b)}
def read(p):return json.loads(p.read_bytes())
def put(p,data):p.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n',encoding='utf8')
def stage():
    source=V77/'Trial'
    index=read(V77/'trial-index.json')
    check(len(index)==29011 and index['Avatar/AuthorBridge.json']['sha256']=='9c1eaf6cd781e13b9f653ee08b3d614906937112b999ee4d4c3373d240d00860','Needs Phase 77')
    TRIAL.mkdir(parents=True)
    E.mkdir()
    for i,(k,row) in enumerate(index.items(),1):
        p=source/k
        check(p.is_relative_to(source) and '..' not in Path(k).parts and not p.lstat().st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT,k)
        b=p.read_bytes()
        check(info(b)==row,k)
        target=TRIAL/k
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as f:f.write(b)
        if i%5000==0:print(i,flush=True)
    print('PASS',len(index),'files from Phase 77, verified individually before staging')
if __name__=='__main__':stage()
