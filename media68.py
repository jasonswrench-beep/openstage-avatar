# SPDX-License-Identifier: Apache-2.0
"""Find a separately installed, hash-pinned media pair. No PATH or project search."""
from pathlib import Path
import json,os,stat,tempfile
import runtime34 as rt

# The separately installed build this release was tested with. The two program hashes are in Runtime/manifest.json.
VERSION='9.1'
BUILD=f'ffmpeg-{VERSION}-full_build'
PROVIDER=rt.MEDIA_PROVIDER
TOOLS=('ffmpeg','ffprobe')
GUIDE=f'Choose Project > Media setup to locate the FFmpeg {VERSION} full build.'
DOWNLOAD='https://github.com/GyanD/codexffmpeg/releases/tag/'+VERSION

class MediaError(RuntimeError):pass

def enabled():
    return rt.PACKAGED and rt.manifest().get('media_provider')==PROVIDER

def automatic():
    local=Path.home()/'AppData/Local'
    return (local/'Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe'/BUILD/'bin',
            local/'Programs'/BUILD/'bin',
            Path('C:/Program Files')/BUILD/'bin')

def preference():
    return rt.DATA/'media-tools.json'

def selected():
    path=preference()
    try:
        with path.open('rb') as f:raw=f.read(8193)
    except FileNotFoundError:return None
    except OSError as exc:raise MediaError('Cannot read the media setting. '+GUIDE) from exc
    try:
        if len(raw)>8192:raise ValueError()
        folder=json.loads(raw)['directory']
        if not isinstance(folder,str) or not folder or '\0' in folder:raise ValueError()
        return Path(folder)
    except (ValueError,KeyError,TypeError) as exc:raise MediaError('Invalid media setting. '+GUIDE) from exc

def plain(path):
    info=path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise MediaError('Choose the original media folder instead of a link. '+GUIDE)
    return info

def validate(folder,config,*,allow_parent=False):
    folder=Path(folder)
    if not folder.is_absolute() or '..' in folder.parts or len(folder.parts)<2:
        raise MediaError('Choose a local bin folder. '+GUIDE)
    if os.name=='nt':
        import ctypes
        if (len(folder.drive)!=2 or ':' in str(folder)[2:] or
            ctypes.windll.kernel32.GetDriveTypeW(str(folder.anchor))!=3):
            raise MediaError('Choose a folder on a local fixed drive. '+GUIDE)
    try:
        for p in (*reversed(folder.parents),folder):plain(p)
        # Accept the extracted distribution folder on an explicit user choice only.
        # Save the exact checked bin path so later lookups never change destinations.
        if allow_parent and not any((folder/(name+'.exe')).exists() for name in TOOLS):
            child=folder/'bin'
            if stat.S_ISDIR(plain(child).st_mode):
                folder=child
        # These exact static builds ship together in a dedicated bin directory.
        if any(p.name.casefold() not in ('ffmpeg.exe','ffprobe.exe','ffplay.exe') for p in folder.iterdir()):
            raise MediaError('Choose the original full build’s bin folder containing only the media programs. '+GUIDE)
        pair={}
        for name in TOOLS:
            path=folder/(name+'.exe')
            if not stat.S_ISREG(plain(path).st_mode):raise MediaError('Expected both media programs. '+GUIDE)
            pair[name]=rt.verified(path,config['tools'][name])
        return pair
    except MediaError:raise
    except (OSError,RuntimeError,ValueError) as exc:
        raise MediaError('Media tools are missing or differ from this build. '+GUIDE) from exc

def find(config,*,ignore_choice=False):
    choice=None if ignore_choice else selected()
    if choice is not None:return validate(choice,config)
    for folder in automatic():
        try:return validate(folder,config)
        except MediaError:continue
    raise MediaError('No compatible media tools found. '+GUIDE)

def choose(folder):
    pair=validate(folder,rt.manifest(),allow_parent=True)
    target=preference()
    target.parent.mkdir(parents=True,exist_ok=True)
    raw=json.dumps({'directory':str(pair['ffmpeg'].parent)},ensure_ascii=False).encode()
    if len(raw)>8192:raise MediaError('Choose a shorter folder path.')
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        pending=Path(tmp)/target.name
        pending.write_bytes(raw)
        os.replace(pending,target)
    return pair

def reset():
    preference().unlink(missing_ok=True)
    return find(rt.manifest(),ignore_choice=True)

def instructions(app,owner,focus):
    import tkinter as tk
    import setup57 as ui,workspace41 as suite
    win=ui.dialog(owner,'Set up FFmpeg')
    body=tk.Frame(win,bg=suite.WHITE,padx=24,pady=20)
    body.pack(fill='both')
    def line(text,size=10,bold=False,color=suite.MUTED):
        label=ui.label(body,text,size,bold,color,wraplength=470)
        label.pack(fill='x',pady=(0,10))
        return label
    line('Set up FFmpeg for Windows',16,True,suite.TEXT)
    line(f'1. Get the Gyan FFmpeg {VERSION} full build for Windows. The button below opens the publisher’s release page on GitHub in your browser. Avatar does not install anything.')
    line('2. Extract the full build to a permanent local folder. Keep the files together. If your organization manages software, ask IT for the extracted folder.')
    line('3. Return to Media setup and choose the extracted folder or its bin folder. Avatar checks ffmpeg.exe and ffprobe.exe before saving the location.')
    note=line(DOWNLOAD,9,False,suite.TEAL)
    def open_page():
        try:os.startfile(DOWNLOAD)
        except (OSError,AttributeError):
            note.configure(text='Open this page in your browser manually.\n'+DOWNLOAD,fg='#963F08')
    def back(*_):
        win.destroy()
        owner.grab_set()
        focus.focus_set()
        return 'break'
    foot=tk.Frame(body,bg=suite.WHITE)
    foot.pack(fill='x',pady=(5,0))
    page=suite.btn(app,foot,'Open release page',open_page)
    page.pack(side='left')
    done=suite.btn(app,foot,'Back to setup',back)
    done.pack(side='right')
    win.bind('<Escape>',back)
    win.protocol('WM_DELETE_WINDOW',back)
    ui.present(win,done)
    return win

def show(app,owner=None):
    if app.busy:return
    import queue,threading,tkinter as tk
    from tkinter import filedialog
    import setup57 as ui,workspace41 as suite,gpu54
    win=ui.dialog(owner or app.w,'Media setup')
    body=tk.Frame(win,bg=suite.WHITE,padx=24,pady=20)
    body.pack(fill='both')
    def label(text,size=10,bold=False,color=suite.MUTED):
        line=ui.label(body,text,size,bold,color,wraplength=470)
        line.pack(fill='x',pady=(0,9))
        return line
    label('Media tools for Avatar',16,True,suite.TEXT)
    label('Avatar uses FFmpeg and FFprobe for previews and exports in both Avatar and Author.')
    label(f'Choose the extracted Gyan FFmpeg {VERSION} full build folder or its bin folder. Avatar checks both programs before saving the location.')
    help_button=suite.btn(app,body,'How to get FFmpeg',lambda:instructions(app,win,browse))
    help_button.pack(anchor='w',pady=(0,10))
    status=label('',10,True,suite.TEAL)
    status.configure(height=3)
    location=label('')
    location.configure(height=3)
    foot=tk.Frame(body,bg=suite.WHITE)
    foot.pack(fill='x',pady=(5,0))
    results=queue.Queue()
    def poll():
        try:ok,summary,path=results.get_nowait()
        except queue.Empty:
            win.after(80,poll)
            return
        status.configure(text=summary,fg=suite.TEAL if ok else '#963F08')
        location.configure(text=path)
        for b in buttons:b.configure(state='normal')
        win.protocol('WM_DELETE_WINDOW',win.destroy)
        win.bind('<Escape>',lambda e:win.destroy())
        gpu54.reset()
        (done if ok else browse).focus_set()
    def start(operation):
        for b in buttons:b.configure(state='disabled')
        win.protocol('WM_DELETE_WINDOW',lambda:None)
        win.bind('<Escape>',lambda e:'break')
        status.configure(text='Checking both programs…',fg=suite.MUTED)
        location.configure(text='')
        def check():
            try:
                pair=operation()
                source='Chosen folder' if selected() else 'Automatic detection'
                results.put((True,source+' · Both programs verified.',str(pair['ffmpeg'].parent)))
            except Exception as exc:
                results.put((False,str(exc)[:190] if isinstance(exc,MediaError) else 'Could not check or save this folder.',
                             'Choose another folder, or select Use automatic to forget the saved location.'))
        threading.Thread(target=check,daemon=True).start()
        win.after(80,poll)
    def pick():
        folder=filedialog.askdirectory(parent=win,title='Choose the FFmpeg folder or its bin folder',mustexist=True)
        if folder:start(lambda:choose(folder))
    browse=suite.btn(app,foot,'Choose folder...',pick,'folder-open','accent')
    auto=suite.btn(app,foot,'Use automatic',lambda:start(reset))
    done=suite.btn(app,foot,'Done',win.destroy)
    buttons=(browse,auto,help_button,done)
    browse.pack(side='left')
    auto.pack(side='left',padx=8)
    done.pack(side='right')
    ui.present(win,done)
    start(lambda:find(rt.manifest()))
    return win
