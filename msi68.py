# SPDX-License-Identifier: Apache-2.0
"""Author's Tauri WiX layout, extended for the unsigned, separate Avatar integration review."""
from pathlib import Path
import hashlib,os,json,subprocess,shutil,uuid,re,sys
from collections import defaultdict
from xml.sax.saxutils import quoteattr
from private68 import BASE,APP,link,older,compare
from setup_avatar import ICON, build_setup

TRIAL=BASE/'probe'
WIX=TRIAL/'.tauri/WixTools314'
LAYOUT=TRIAL/'release/wix/x64'
OUT=BASE/'msi'
MSI=BASE/'OpenStage-Author-Avatar-68-UNSIGNED-REVIEW.msi'
NAMESPACE=uuid.UUID('4aaeae28-45bb-52c2-9dcd-0dcfd3161d24')
NAME='OpenStage Avatar Review 68'
def command(args,where=None):
    subprocess.run(args,cwd=where or OUT,check=True)
def template():
    # Capture a private Tauri scaffold without writing to Cargo's normal release output.
    editor=link.HOST/'editor'
    (TRIAL/'release').mkdir(parents=True,exist_ok=True)
    binary=TRIAL/'release/openstage-editor.exe'
    shutil.copyfile(BASE/binary.name,binary)
    base=json.loads((editor/'src-tauri/tauri.installer.conf.json').read_bytes())
    base.update(productName=NAME,identifier='com.openstageauthor.avatarreview'+NAME.split()[-1])
    base['bundle'].update(targets=['msi'],resources={},useLocalToolsDir=True,icon=[str(ICON)])
    base['bundle']['windows']={'webviewInstallMode':{'type':'skip'},'wix':{'upgradeCode':str(NAMESPACE)}}
    cfg=BASE/'msi.json'
    cfg.write_text(json.dumps(base,indent=2),encoding='utf8')
    env=dict(os.environ,CARGO_TARGET_DIR=str(TRIAL),CARGO_NET_OFFLINE='true')
    with (BASE/'scaffold.log').open('w') as log:
        result=subprocess.run(['node','node_modules/@tauri-apps/cli/tauri.js','bundle','-b','msi','-c',cfg],
                              env=env,cwd=editor,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode and 'failed to run' not in (BASE/'scaffold.log').read_text(errors='replace'):
        raise RuntimeError('Review Tauri scaffold log')
    if result.returncode:print('Scaffold only. Tauri default link did not finish. Validation pending.',flush=True)
    before=(BASE/binary.name).read_bytes()
    marker=b'__TAURI_BUNDLE_TYPE_VAR_UNK'
    if before.count(marker)!=1 or before.replace(marker,marker[:-3]+b'MSI')!=binary.read_bytes():
        raise ValueError('Unexpected Tauri pre-package change')
    print('Tauri MSI marker verified',link.digest(binary),flush=True)

def key(prefix,name):
    return prefix+hashlib.sha256(name.casefold().encode()).hexdigest()[:24]

def bundle_removal(src):
    # Burn owns removal. Keep MSI folder cleanup and its component key path.
    src,n=re.subn(r'<Shortcut Id="UninstallShortcut"[^>]*/>', '',src)
    if n!=1 or 'msiexec.exe' in src.casefold() or '/x [ProductCode]' in src:
        raise ValueError('Review uninstall routes in the WiX template')
    return src

def author():
    compare()
    OUT.mkdir(exist_ok=True)
    original=json.loads((BASE/'Combined-content.json').read_bytes())
    older.guard(original)
    data=original.copy()
    editor='openstage-editor.exe'
    binary=TRIAL/'release'/editor
    marker=b'__TAURI_BUNDLE_TYPE_VAR_UNK'
    if (BASE/editor).read_bytes().replace(marker,marker[:-3]+b'MSI')!=binary.read_bytes():
        raise ValueError('Rebuild Tauri MSI scaffold')
    data[editor]=dict(bytes=binary.stat().st_size,sha256=link.digest(binary))
    import pathcheck77
    pathcheck77.check(APP,(name for name in data if name!=editor))
    pathcheck77.check(binary.parent,[editor])
    if len(data)>=32767:raise ValueError('Review MSI sequence limits')
    src=bundle_removal((LAYOUT/'main.wxs').read_text(encoding='utf-8-sig'))
    if NAME not in src or str(NAMESPACE) not in src or str(binary) not in src:raise ValueError('Unexpected Tauri project')
    def sub(pattern,body):
        nonlocal src
        src,n=re.subn(pattern,lambda _:body,src,flags=re.S)
        if n!=1:raise ValueError('Review template for '+pattern)
    # Existing Tauri scaffolds can still refer to Author's icon.
    sub(r'<Icon Id="ProductIcon" SourceFile="[^"]+"\s*/>',
        f'<Icon Id="ProductIcon" SourceFile={quoteattr(str(ICON))}/>')
    for shortcut in ('ApplicationDesktopShortcut','ApplicationStartMenuShortcut'):
        tag=f'<Shortcut Id="{shortcut}"'
        pattern=re.escape(tag)+r'[^>]*>'
        original,=re.findall(pattern,src)
        attrs=re.sub(r'\s+Icon="[^"]+"','',original[len(tag):])
        sub(pattern,tag+' Icon="ProductIcon"'+attrs)
    # Keep the Author shortcut. Also expose the standalone app from the same
    # Start menu group, using the installed file ID so paths with spaces work.
    avatar='Avatar/OpenStage Avatar.exe'
    if avatar not in data:raise ValueError('Missing standalone Avatar launcher')
    sub(r'<RemoveFolder Id="ApplicationProgramsFolder"',
        f'<Shortcut Id="AvatarStandaloneShortcut" Name="OpenStage Avatar Standalone {NAME.split()[-1]}" '
        f'Description="Open Avatar without Author" Target="[!{key("F",avatar)}]" '
        f'Icon="ProductIcon" WorkingDirectory="{key("D","Avatar")}"/>\n'
        '<RemoveFolder Id="ApplicationProgramsFolder"')
    # Keep the test product isolated. Remove launch arguments, automatic launch and saved path overrides.
    sub(r'<Property Id="AUTOLAUNCHAPP".*?<MajorUpgrade .*?/>',
        '<MajorUpgrade Schedule="afterInstallInitialize" DowngradeErrorMessage="A newer review build is already installed."/>')
    sub(r'<Property Id="INSTALLDIR">.*?<UIRef Id="WixUI_InstallDir" />','<UIRef Id="WixUI_Minimal" />')
    sub(r'<InstallExecuteSequence>\s*<Custom Action="LaunchApplication".*?</InstallExecuteSequence>','')
    sub(r'<Feature\s+Id="Environment".*?</Feature>','')
    sub(r'<Feature Id="External".*?</Feature>','')
    src=src.replace('Root="HKCU"','Root="HKLM"')
    src=src.replace('<ComponentRef Id="RegistryEntries"/>','<ComponentRef Id="RegistryEntries"/><ComponentRef Id="Path"/>')
    src=src.replace('<ComponentRef Id="Path"/>\n                <ComponentRef Id="CMP_UninstallShortcut"','<ComponentRef Id="CMP_UninstallShortcut"')
    src=src.replace('<Component Id="Path" Guid="d86c93b4-a03f-5690-8a22-ead1cde3980f"',f'<Component Id="Path" Guid="{uuid.uuid5(NAMESPACE,editor)}"')
    if src.count('<ComponentRef Id="Path"/>')!=1 or 'LaunchApplication' in src:raise ValueError('Review main feature')
    media=1
    total=data[editor]['bytes']
    def cab(i):return f'<Media Id="{i}" Cabinet="app{i}.cab" CompressionLevel="low" EmbedCab="yes"/>'
    directories={'':'INSTALLDIR'}
    definitions=[]
    components=[]
    ids={'Path':editor}
    byfolder=defaultdict(list)
    for name in sorted(data):
        if name==editor:continue
        folder,_,leaf=name.rpartition('/')
        byfolder[folder].append((leaf,name))
        parent=''
        for part in folder.split('/') if folder else ():
            rel=(parent+'/'+part).lstrip('/')
            if rel not in directories:
                directories[rel]=key('D',rel)
                definitions.append(f'<DirectoryRef Id="{directories[parent]}"><Directory Id="{directories[rel]}" Name={quoteattr(part)}/></DirectoryRef>')
            parent=rel
    for folder,rows in byfolder.items():
        definitions.append(f'<DirectoryRef Id="{directories[folder]}">')
        for leaf,name in rows:
            if total+data[name]['bytes']>515_000_000:media+=1;total=0
            total+=data[name]['bytes']
            fid=key('F',name)
            if fid in ids:raise ValueError('Duplicate filename')
            ids[fid]=name
            cid=key('C',name)
            components.append(cid)
            guid=uuid.uuid5(NAMESPACE,name.casefold())
            definitions.append(f'<Component Id="{cid}" Guid="{guid}" Win64="yes"><File Id="{fid}" DiskId="{media}" Name={quoteattr(leaf)} Source={quoteattr(str(APP/name))} KeyPath="yes"/></Component>')
        definitions.append('</DirectoryRef>')
    sub(r'<Media Id="1".*?/>','\n'.join(cab(i) for i in range(1,media+1)))
    sub('<DirectoryRef Id="INSTALLDIR">','\n'.join(definitions)+'\n<DirectoryRef Id="INSTALLDIR">')
    features=[]
    for index in range(0,len(components),1000):
        features.append(f'<Feature Id="Payload{index}" Level="1" Display="hidden" Absent="disallow" AllowAdvertise="no">')
        features.extend(f'<ComponentRef Id="{cid}"/>' for cid in components[index:index+1000])
        features.append('</Feature>')
    sub('<Feature Id="ShortcutsFeature"','\n'.join(features)+'\n<Feature Id="ShortcutsFeature"')
    # Keep all generated files outside the host checkout.
    (OUT/'review.wxs').write_text(src,encoding='utf8')
    (OUT/'ids.json').write_text(json.dumps(ids),encoding='utf8')
    (BASE/'MSI-content.json').write_text(json.dumps(data,sort_keys=True,indent=1),encoding='utf8')
    print(len(ids),'MSI entries,',media,'cabinets',flush=True)

def build(validate=True):
    command([WIX/'candle.exe','-nologo','-arch','x64','-ext','WixUIExtension','-ext','WixUtilExtension','review.wxs'])
    print('Compiled x64 WiX layout',flush=True)
    extra=[]
    if not validate:
        print('Private inspection build only. Windows Installer ICE validation unavailable. Do not sign or distribute.',flush=True)
        extra=['-sval']
    command([WIX/'light.exe','-nologo',*extra,'-ext','WixUIExtension','-ext','WixUtilExtension','-loc',LAYOUT/'locale.wxl',
             '-cultures:en-us','-ct','2','-out',MSI,'review.wixobj'])
    print('Unsigned MSI',MSI.stat().st_size,link.digest(MSI),flush=True)
    build_setup(MSI,WIX,LAYOUT.parent/'LICENSE.rtf',NAMESPACE)

if __name__=='__main__':
    for action in sys.argv[1:]:{'template':template,'author':author,'build':build,'inspect':lambda:build(False)}[action]()
