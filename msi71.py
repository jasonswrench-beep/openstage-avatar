"""Build and inspect a private unsigned MSI from the Phase 70 integration."""
import json, shutil, sys, uuid
import msi68 as m
import private70 as p
p.configure()
BASE=p.ROOT/'build/v71'
m.BASE=BASE
m.APP=p.APP
m.compare=p.compare
m.TRIAL=BASE/'probe'
m.WIX=m.TRIAL/'.tauri/WixTools314'
m.LAYOUT=m.TRIAL/'release/wix/x64'
m.OUT=BASE/'msi'
m.NAME='OpenStage Avatar Review 71'
m.NAMESPACE=uuid.UUID('dadd4313-2f06-4f9b-b4ca-053eae576771')
m.MSI=BASE/'OpenStage-Author-Avatar-71-UNSIGNED-REVIEW.msi'
import audit68 as inspection

def prepare():
    BASE.mkdir(exist_ok=True)
    p.compare()
    for name in ('Combined-content.json','openstage-editor.exe','built.json','check62.exe'):
        shutil.copyfile(p.BASE/name,BASE/name)
    if not m.WIX.exists():
        shutil.copytree(p.ROOT/'build/v68/probe/.tauri/WixTools314',m.WIX)
    m.template()
    m.author()

def inspected():
    inspection.inspect()
    inspection.extract()

def shortcuts():
    import bundle34
    inspection.post()
    if not (BASE/'native-passed.json').exists() or json.loads((BASE/'native-passed.json').read_bytes())!=p.record(m.MSI):
        raise ValueError('Test this exact package before selecting it')
    for name,flags in [('Launch_Avatar.exe',()),('Launch_Author_Avatar.exe',('author_launcher',))]:
        original=p.ROOT/name
        saved=BASE/('Previous_'+name)
        if not saved.exists():shutil.copyfile(original,saved)
        bundle34.launcher(original,'dev_launcher','stage71',*flags)
        print(name,p.record(original))

def native():
    import runpy
    m.link.QA=BASE
    m.link.APP=BASE/'Inspected'
    m.link.AVATAR=m.link.APP/'Avatar'
    runpy.run_path(str(p.ROOT/'qa62_native.py'),run_name='__main__')
    inspection.post()
    (BASE/'native-passed.json').write_text(json.dumps(p.record(m.MSI)),encoding='utf8')

if __name__=='__main__':
    for action in sys.argv[1:]:
        {'prepare':prepare,'layout':m.author,'validate':m.build,'review':lambda:m.build(False),
         'inspect':inspected,'post':inspection.post,'native':native,'shortcuts':shortcuts}[action]()
