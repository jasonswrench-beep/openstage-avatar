"""Drive actual staged split and selective revision operations from the native Author test."""
from pathlib import Path
import os, sys, threading
root=Path(os.environ['OSAVATAR_QA_ROOT']).resolve()
project=Path(os.environ['OSAVATAR_TEST_DIR']).resolve()
bundle=Path(sys.executable).resolve().parents[2]
assert bundle==root/'build/v69/OpenStage Author/Avatar'
assert project.parent.parent==root/'build/v61' and project.name=='Batch.osproj'
assert sys.argv[1]=='--author'
os.environ['OPENSTAGE_AVATAR_DATA']=str(project.parent/'Profile')
os.environ['PATH']=str(Path(os.environ['WINDIR'])/'System32')
sys.path.insert(0,str(bundle))
os.chdir(bundle)
import runtime34, bridge32, clips46, studio20, scripts48, recovery66, media65
assert runtime34.PACKAGED
folder=bridge32.checked(sys.argv[2])
session_lease=recovery66.attach(folder)
media65.startup(runtime34.CACHE)
cancel=threading.Event()
def progress(label,percent):
    if percent in (0,100):print(label,flush=True)
if (folder/'scripts.json').is_file():
    rows=scripts48.load(folder)
    assert len(rows)==3 and [r.selected for r in rows]==[False,True,False]
    assert all(r.voice=='Bella' and r.presenter=='Aisyah' for r in rows)
    assert [r.original.strip() for r in rows]==['Meet on Monday.', 'Bring notes.', 'Meet on Monday.']
    assert scripts48.substitute(rows,[0,2],'Monday','Friday')==2
    rows[2].text='Meet on Saturday.'
    assert [r.changed for r in rows]==[True,False,True]
    scripts48.send(folder,rows,progress,cancel)
    print('PASS revised duplicate sources independently and left middle slide alone',flush=True)
else:
    job=studio20.Job('Meet on Monday.\n\nBring notes.',presenter='Aisyah',voice='Bella')
    targets=clips46.read_targets(folder)
    assert len(targets)==2 and clips46.author_format(job,folder)=='webm'
    clips46.send(job,'At blank lines',folder,targets,'Full height','Left',progress,cancel,
                 'Presenter',project.parent/'History')
    print('PASS split into two full-height clips on the left',flush=True)
