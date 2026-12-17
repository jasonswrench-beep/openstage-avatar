# SPDX-License-Identifier: Apache-2.0
"""Compose an unsigned, private Windows installer from the checked Phase 67 review payload."""
from pathlib import Path
import concurrent.futures,json,shutil,sys,os,subprocess
import private67 as older
from private67 import tools,link,ROOT
OLD=older.BASE
BASE=older.BASE=link.QA=ROOT/'build/v68'
APP=older.APP=link.APP=BASE/'OpenStage Author'
AV=older.AV=link.PREVIEW=tools.PREVIEW=link.AVATAR=APP/'Avatar'
tools.RECORD=BASE/'Avatar-content.json'
link.PLAN_PATH=BASE/'Avatar.files.json'
INPUT='60fdbe2f14b4fe37d5ea06c281bb725f0d0217afacdd335d9071ff3aa54dd6a1'
def seed():
    manifest=OLD/'Combined-content.json'
    if link.digest(manifest)!=INPUT:raise ValueError('Review changed baseline')
    data=json.loads(manifest.read_bytes())
    APP.mkdir(parents=True,exist_ok=False)
    def copy(name):
        if name in ('Avatar/AuthorBridge.json','openstage-editor.exe'):return
        dest=APP/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(OLD/'Review67'/name,dest)
        if link.digest(dest)!=data[name]['sha256']:raise ValueError('Changed input '+name)
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        for i,_ in enumerate(pool.map(copy,sorted(data)),1):
            if i%5000==0:print(i,'checked',flush=True)
    shutil.copyfile(OLD/'WindowsPreview.inventory.json',BASE/'WindowsPreview.inventory.json')
    print('Verified inputs',flush=True)
if __name__=='__main__' and sys.argv[1:]==['seed']:seed()

def prepare():
    import media68
    for name in ('media68.py','runtime34.py','workspace41.py','setup57.py','gpu_ui54.py'):
        compile((ROOT/name).read_bytes(),name,'exec')
        shutil.copyfile(ROOT/name,AV/name)
    path=AV/'Runtime/manifest.json'
    config=json.loads(path.read_bytes())
    config['media_provider']=media68.PROVIDER
    media68.find(config,ignore_choice=True)
    path.write_text(json.dumps(config,indent=2),encoding='utf8')
    print('Verified media pair and interface modules',flush=True)
def compare():
    old=json.loads((OLD/'Combined-content.json').read_bytes())
    data=json.loads((BASE/'Combined-content.json').read_bytes())
    allowed={'openstage-editor.exe',*('Avatar/'+n for n in ['media68.py','runtime34.py','workspace41.py','setup57.py','gpu_ui54.py','Runtime/manifest.json','AuthorBridge.json'])}
    changed={n for n in old.keys()|data.keys() if data.get(n)!=old.get(n)}
    if changed!=allowed:raise RuntimeError('Unexpected changes '+str(changed^allowed))
    print('Verified Phase 67 delta',sorted(changed))
if __name__=='__main__':
    for name in sys.argv[1:]:
        if name!='seed':{'prepare':prepare,'freeze':older.freeze,'build':link.build,'verify':older.verify,'compare':compare}[name]()
