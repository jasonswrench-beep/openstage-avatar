# SPDX-License-Identifier: Apache-2.0
"""Exercise a compatible replacement of the LGPL module in an isolated copy."""
import tempfile,subprocess,sys,os,shutil,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/"Companion"
AV=OUT/"Avatar"
INDEX=OUT/"Avatar-index.json"
SITE=AV/"Runtime/Voice/site-packages"
def check(ok,message):
    if not ok:raise ValueError(str(message))
def sha(data):return hashlib.sha256(data).hexdigest()
def run():
    original=SITE/'num2words/__init__.py'
    before=original.read_bytes()
    check(sha(before)==json.loads(INDEX.read_bytes())[original.relative_to(AV).as_posix()]['sha256'],'Original library')
    with tempfile.TemporaryDirectory(dir=OUT) as temp:
        folder=Path(temp)
        env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',HF_HUB_OFFLINE='1',OPENSTAGE_AVATAR_DATA=temp)
        code="""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(sys.argv[1]).parent.parent))
import num2words as n
from misaki import en
assert sys.flags.isolated and sys.flags.dont_write_bytecode
assert Path(n.__file__).resolve()==Path(sys.argv[1]).resolve()
assert en.num2words is n.num2words
assert en.num2words(2026)=='two thousand and twenty-six'
assert en.num2words(3,to='ordinal')=='third'
assert n._example_calls==2
print('PASS compatible replacement loaded from speech runtime, including Misaki cardinal and ordinal calls')
"""
        # Modify only an isolated test copy of the package, never the handoff payload.
        shutil.copytree(original.parent,folder/'num2words')
        changed=folder/'num2words/__init__.py'
        changed.write_bytes(before+b'\n# OpenStage replacement test only\n_original=num2words\n_example_calls=0\ndef num2words(*args,**kwargs):\n    global _example_calls\n    _example_calls+=1\n    return _original(*args,**kwargs)\n')
        subprocess.run([AV/'Runtime/Speech/python.exe','-I','-B','-c',code,changed],cwd=folder,env=env,check=True,timeout=100)
        check(before==original.read_bytes(),'Original library changed')
if __name__=='__main__':run()
