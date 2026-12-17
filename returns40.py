# SPDX-License-Identifier: Apache-2.0
"""Bounded local copies of editable Author returns, independent of course assets."""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import json, re, tempfile, time
import tkinter as tk
from tkinter import messagebox,ttk
from zipfile import ZipFile,BadZipFile
import projects27,runner12,recovery66

LIMIT=5
WEEK=7*86400*10**9
NAME=re.compile(r'return-(\d{19})-([a-f0-9]{64})\.osavatar')
MAX_BYTES=24_000_000

@dataclass(frozen=True)
class Entry:
    path:Path
    stamp:int
    digest:str

    def verify(self):
        p=self.path
        if (not p.is_file() or p.is_symlink() or p.stat().st_size>recovery66.STORED
                or runner12.digest(p)!=self.digest):
            raise ValueError('This copy changed on disk. Reopen the recent list.')

    def summary(self):
        # Read just the manifest. Browsing never installs a bundled portrait or loads audio.
        self.verify()
        with ZipFile(recovery66.reader(self.path)) as z:
            meta=json.loads(recovery66.read_member(z,'project.json',projects27.LIMITS['project.json']).decode('utf8'))
        projects27.check(meta)
        return meta

    def remove(self):
        self.verify()
        self.path.unlink()

def check_dir(folder):
    if any(p.is_symlink() or getattr(p,'is_junction',lambda:False)() for p in (folder,folder.parent)):
        raise ValueError('Choose a local recovery folder without links.')

def recent(folder,now=None):
    now=time.time_ns() if now is None else now
    check_dir(folder)
    if not folder.exists():return []
    entries=[]
    for file in sorted(folder.glob('return-*.osavatar'),reverse=True):
        m=NAME.fullmatch(file.name)
        if not m:continue
        entry=Entry(file,int(m[1]),m[2])
        try:
            if entry.stamp>now+WEEK:continue
            if now-entry.stamp>WEEK or len(entries)>=LIMIT:
                entry.remove()
                continue
            entry.verify()
            entries.append(entry)
        except (ValueError,OSError):
            # A file changed by the user or removed by another instance stays out of the list.
            continue
    return entries

def remember(folder,source,digest):
    check_dir(folder)
    recovery66.folder(folder)
    if (folder.parent/'author-recovery-off').exists():return
    if source.stat().st_size>MAX_BYTES:raise ValueError('Oversized recovery copy.')
    now=time.time_ns()
    import hashlib
    raw=source.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('Could not verify the recent copy.')
    protected=recovery66.seal(raw)
    digest=hashlib.sha256(protected).hexdigest()
    dest=folder/f'return-{now}-{digest}.osavatar'
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        staged=Path(tmp)/'return.osavatar'
        staged.write_bytes(protected)
        if runner12.digest(staged)!=digest:raise ValueError('Could not verify the recent copy.')
        staged.rename(dest)
    recent(folder,now)

def restore(app,entry):
    if app.busy:return False
    entry.verify()
    if not app.can_leave():return False
    doc=app.read_document(entry.path)
    if doc.revision!=entry.digest:raise ValueError('The selected copy changed. Open the list again.')
    app.apply_project(doc.job,None,None,None,doc.presenter_ok,doc.description)
    # This is a new edit in the current session. It never updates the recovery file in place.
    app.saved_state=None
    app.update_project()
    app.status.set('Restored. Review and save to Author.' if doc.presenter_ok else 'Choose a replacement portrait')
    return True

def configure(app,pane,row):
    folder=app.recovery_dir/'Returns'
    flag=app.recovery_dir/'author-recovery-off'
    app.recovery_enabled.set(not flag.exists())
    setting=app.recovery_setting
    app.project_menu.entryconfigure('Keep a local recovery copy',label='Keep drafts and recent returns locally',command=setting)
    app.project_menu.add_command(label='Recent returns...',command=lambda:browse(app))
    import workspace41
    button=workspace41.btn(app,app.author.master,'Recent returns',lambda:browse(app),'clock','link')
    button.pack(side='right',padx=(6,0))
    app.controls.append(button)
    box=tk.Checkbutton(pane,text='Keep drafts and 5 recent returns. Media cache is separate.',anchor='w',
        font=('Segoe UI',10),variable=app.recovery_enabled,command=setting,bg='white',fg='#45586d',
        activebackground='white',takefocus=True)
    box.pack(after=row,fill='x',pady=(0,5))
    app.controls.append(box)
    try:recent(folder)
    except (ValueError,OSError):app.status.set('Local recovery unavailable')

def browse(app):
    if app.busy:return
    from avatar20 import NAVY,WHITE,PAGE,ACCENT,MUTED
    win=tk.Toplevel(app.w)
    win.withdraw()
    win.title('Recent returns to Author')
    win.configure(bg=PAGE,padx=20,pady=18)
    win.transient(app.w)
    app.label(win,'Recent returns to Author',16,True).pack(anchor='w')
    app.label(win,'Choose a script to load into this Avatar window. Check the slide before saving to Author.',
              10,False,MUTED,wraplength=625,justify='left').pack(anchor='w',pady=(4,14))
    table=ttk.Treeview(win,columns=('when','presenter','voice','script'),show='headings',height=5,selectmode='browse')
    for key,title,width in [('when','Saved',145),('presenter','Presenter',120),('voice','Voice',115),('script','Script',290)]:
        table.heading(key,text=title,anchor='w')
        table.column(key,width=width,anchor='w',minwidth=75)
    table.pack(fill='both',expand=True)
    info=tk.StringVar(win)
    app.label(win,'',10,False,NAVY,textvariable=info,wraplength=644,justify='left').pack(anchor='w',pady=(10,6))
    app.label(win,'These editable copies can include audio and an included photo. Older copies expire after seven days when the list is checked. Removing a copy leaves saved projects and videos alone.',
              10,False,MUTED,wraplength=644,justify='left').pack(anchor='w',pady=(0,16))
    actions=tk.Frame(win,bg=PAGE)
    actions.pack(fill='x')
    rows={}
    def close():
        win.destroy()
        app.text.focus_set()
    def chosen():
        selection=table.selection()
        return rows.get(selection[0]) if selection else None
    def describe(event=None):
        item=chosen()
        for btn in (load,remove):btn.config(state='normal' if item else 'disabled')
        if not item:return
        meta=item[1]
        extra='   /   Photo included' if meta.get('include_portrait') else ''
        info.set(f"{meta['style']}   /   {meta['speed']:.2f}x{extra}\n"+' '.join(meta['script'].split())[:220])
    def refresh():
        rows.clear()
        table.delete(*table.get_children())
        try:
            for entry in recent(app.recovery_dir/'Returns'):
                try:meta=entry.summary()
                except (OSError,ValueError,BadZipFile,KeyError,TypeError,RuntimeError):continue
                when=datetime.fromtimestamp(entry.stamp/1e9).strftime('%b %d, %I:%M %p')
                key=table.insert('','end',values=(when,meta['presenter'],meta['voice'],' '.join(meta['script'].split())[:90]))
                rows[key]=(entry,meta)
            info.set('No recent returns on this device.' if not rows else '')
        except (ValueError,OSError) as err:info.set(str(err))
        if rows:
            first=next(iter(rows))
            table.selection_set(first)
            table.focus(first)
        describe()
    def apply(event=None):
        item=chosen()
        if not item:return
        win.grab_release()
        try:
            if restore(app,item[0]):
                close()
                return
        except Exception as err:
            messagebox.showerror('Could not load this return',str(err),parent=win)
            refresh()
        win.grab_set()
        table.focus_set()
    def delete():
        item=chosen()
        if item and messagebox.askyesno('Remove recent copy?','Remove this local copy? Saved projects and videos will stay as they are.',parent=win,default='no'):
            try:item[0].remove()
            except (OSError,ValueError) as err:messagebox.showerror('Could not remove copy',str(err),parent=win)
            refresh()
            table.focus_set()
    remove=app.button(actions,'Remove copy',delete,WHITE,NAVY)
    remove.pack(side='left')
    load=app.button(actions,'Load into Avatar',apply,ACCENT,WHITE)
    load.pack(side='right')
    app.button(actions,'Cancel',close,WHITE,NAVY).pack(side='right',padx=10)
    table.bind('<<TreeviewSelect>>',describe)
    table.bind('<Return>',apply)
    table.bind('<Double-1>',lambda e:apply() if table.identify_row(e.y) else None)
    win.bind('<Escape>',lambda e:close())
    win.protocol('WM_DELETE_WINDOW',close)
    refresh()
    win.deiconify()
    win.grab_set()
    table.focus_set()
    return win
