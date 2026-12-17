# SPDX-License-Identifier: Apache-2.0
"""Hide and restore local personal fits. Never change uploaded originals or stock."""
import os,re
import tkinter as tk
from tkinter import messagebox,ttk
from PIL import Image,ImageTk
import portraits24,studio20 as studio,queue37,stage44

def location(hidden):
    return studio.PERSONAL/'Hidden' if hidden else studio.PERSONAL

def names(hidden):
    return list(portraits24.catalog(location(hidden)))

def toggle(name,hidden,active):
    root=studio.PERSONAL
    src=location(hidden)
    dst=location(not hidden)
    if not hidden and name==active:raise ValueError('Choose a different presenter in the editor before hiding this one.')
    studio.CACHE.mkdir(parents=True,exist_ok=True)
    with (studio.CACHE/'render.lock').open('a+b') as lock:
        if not queue37.acquire(lock):raise ValueError('A render is running. Please try again when it finishes.')
        entry=portraits24.catalog(src).get(name)
        if not entry:raise ValueError('This photo is no longer available. Reopen My photos.')
        _,folder=entry
        if not re.fullmatch(r'portrait-[a-f0-9]{32}',folder.name):
            raise ValueError('Unrecognized portrait folder.')
        for path in (root,src,dst,folder):
            if path.is_symlink() or getattr(path,'is_junction',lambda:False)():
                raise ValueError('Only local portrait folders can be changed here.')
        if folder.resolve().parent!=src.resolve() or not folder.resolve().is_relative_to(root.resolve()):
            raise ValueError('Invalid personal portrait location.')
        files=list(folder.iterdir())
        if any(p.is_symlink() or not p.is_file() for p in files):
            raise ValueError('This portrait folder contains unexpected files. Review the folder manually.')
        expected={'fit.json','skin.rgb','profile.txt'}
        if stage44.find(folder):expected.add(stage44.FULL)
        if {p.name for p in files}!=expected:
            raise ValueError('This portrait folder contains unexpected files. Review the folder manually.')
        if hidden:
            if name.casefold() in {key.casefold() for key in studio.PRESENTERS}:
                raise ValueError('That name is in use. Keep both portraits separate and restart Avatar.')
        elif studio.PRESENTERS.get(name)!=entry:
            raise ValueError('The selection changed. Reopen My photos.')
        dst.mkdir(exist_ok=True)
        target=dst/folder.name
        if target.exists() or name.casefold() in {n.casefold() for n in names(not hidden)}:
            raise ValueError('A portrait with that name already exists. Nothing was replaced.')
        folder.rename(target)
        if hidden:studio.PRESENTERS[name]=('man',target)
        else:del studio.PRESENTERS[name]

class Photos(tk.Toplevel):
    def __init__(self,app):
        from avatar20 import WHITE,PAGE,ACCENT,NAVY,MUTED,FONT
        super().__init__(app.w)
        self.app=app
        self.withdraw()
        self.title('My photos')
        self.transient(app.w)
        import chooser60 as panel,workspace41 as ui
        panel.header(self,app,'My photos','image-plus')
        self.resizable(False,False)
        self.section=tk.StringVar(self,'Available')
        top=tk.Frame(self,bg=WHITE,padx=18,pady=10)
        top.pack(fill='x',pady=(0,12))
        app.label(top,'Show photos',10,True).pack(side='left')
        ttk.Combobox(top,values=('Available','Hidden'),textvariable=self.section,width=14,state='readonly').pack(side='right')
        body=tk.Frame(self,bg=WHITE,padx=10,pady=10)
        body.pack(fill='x',padx=16)
        self.preview=tk.Label(body,bg=PAGE,fg=MUTED)
        self.preview.pack(side='right')
        scrollbar=ttk.Scrollbar(body)
        scrollbar.pack(side='right',fill='y',padx=(0,10))
        self.list=tk.Listbox(body,width=32,height=11,font=(FONT,11),exportselection=False,
                             selectbackground=ACCENT,selectforeground=WHITE,fg=NAVY,bg=WHITE,
                             relief='flat',yscrollcommand=scrollbar.set)
        self.list.pack(side='left',fill='both',expand=True)
        scrollbar.config(command=self.list.yview)
        self.list.bind('<<ListboxSelect>>',self.select)
        self.info=app.label(self,'',10,False,MUTED,wraplength=492,justify='left')
        self.info.pack(anchor='w',padx=18,pady=(12,14))
        bar=panel.footer(self)
        ui.btn(app,bar,'Open folder',self.open_folder,'folder-open').pack(side='left')
        self.action=ui.btn(app,bar,'Hide photo',self.change)
        self.action.pack(side='left',padx=7)
        close=ui.btn(app,bar,'Done',self.destroy,'check','accent')
        close.pack(side='right')
        self.bind('<Escape>',lambda e:self.destroy())
        self.section.trace_add('write',self.refresh)
        self.refresh()
        panel.present(self,self.list)

    def refresh(self,*args):
        self.hidden=self.section.get()=='Hidden'
        self.entries=portraits24.catalog(location(self.hidden))
        self.list.delete(0,'end')
        for name in self.entries:self.list.insert('end',name)
        if self.entries:self.list.selection_set(0)
        self.select()

    def select(self,event=None):
        self.current=None
        self.preview.config(image='',width=21,height=12,text='No photos here')
        self.action.config(text='Restore photo' if self.hidden else 'Hide photo',state='disabled')
        self.info.config(text=('Hidden photos stay on this computer. Restore a photo to edit projects that need it. '
            'Use Open folder to locate fitted copies for permanent removal.' if self.hidden else
            'Only personal photos saved on this computer appear here. Hiding a photo leaves the original image, exported videos and copies inside saved projects untouched.'))
        if not self.list.curselection():return
        name=self.list.get(self.list.curselection()[0])
        try:
            folder=self.entries[name][1]
            full=stage44.find(folder)
            photo=stage44.preview(full) if full else Image.frombytes('RGB',stage44.SIZE,(folder/'skin.rgb').read_bytes())
            self.photo=ImageTk.PhotoImage(photo.resize((172,214),Image.Resampling.LANCZOS))
            self.preview.config(image=self.photo,width=172,height=214,text='')
        except (OSError,ValueError):
            self.info.config(text='Cannot display this photo. Open the folder to review its files.')
            return
        if not self.hidden and name==self.app.presenter.get():
            self.info.config(text='This is the current presenter. Choose another one in the editor before hiding it.')
            return
        self.current=name
        self.action.config(state='normal')

    def change(self):
        if not self.current:return
        try:toggle(self.current,self.hidden,self.app.presenter.get())
        except (ValueError,OSError) as e:
            messagebox.showerror('My photos',str(e),parent=self)
            return
        self.app.choices.config(values=list(studio.PRESENTERS))
        self.app.status.set(self.current+(' restored' if self.hidden else ' hidden'))
        if not self.hidden:
            import media65
            media65.dialog(self.app,video=True,parent=self)
        self.refresh()

    def open_folder(self):
        try:
            path=location(self.hidden)
            path.mkdir(parents=True,exist_ok=True)
            os.startfile(path)
        except OSError as e:messagebox.showerror('My photos',str(e),parent=self)

def manage(app):
    if not app.busy:app.w.wait_window(Photos(app))
