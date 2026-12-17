# SPDX-License-Identifier: Apache-2.0
"""Listen to short offline samples. A selection changes the project only on Use voice."""
import json,tkinter as tk,wave
from tkinter import ttk
import studio20 as studio
import runtime34 as rt
import chooser60 as panel,workspace41 as ui

SAMPLES=rt.RUNTIME/'Samples' if rt.PACKAGED else rt.ROOT/'VoiceSamples'

def choices(accent,query):
    term=query.strip().casefold()
    return [name for name,key in studio.VOICES.items()
            if (accent=='All' or accent==('UK' if key[0]=='b' else 'US')) and term in name.casefold()]

def sample(name):
    key=studio.VOICES[name]
    hashes=json.loads((SAMPLES/'index.json').read_text('utf8'))['samples']
    path=rt.verified(SAMPLES/(key+'.wav'),hashes[key])
    with wave.open(str(path),'rb') as f:duration=f.getnframes()/f.getframerate()
    return str(path),duration

class Browser(tk.Toplevel):
    def __init__(self,app):
        from avatar20 import WHITE,PAGE,MUTED,NAVY,ACCENT,FONT
        super().__init__(app.w)
        self.withdraw()
        self.transient(app.w)
        self.title('Compare voices')
        self.minsize(460,440)
        panel.header(self,app,'Compare voices','headphones')
        self.app=app
        self.timer=None
        self.chosen=app.voice.get()
        self.history=[]
        self.names=[]
        self.accent=tk.StringVar(self,'All')
        self.query=tk.StringVar(self)
        entry=panel.filters(self,self.query,self.accent,['All','US','UK'],'Accent')
        entry.bind('<Down>',lambda e:(self.list.focus_set(),'break')[1])
        entry.bind('<Return>',lambda e:(self.list.focus_set(),'break')[1])
        buttons=panel.footer(self)
        self.play=ui.btn(app,buttons,'Play',self.preview,'play')
        self.play.pack(side='left')
        self.compare=ui.btn(app,buttons,'Previous',self.previous)
        self.compare.pack(side='left',padx=6)
        self.use=ui.btn(app,buttons,'Use voice',self.accept,'check','accent')
        self.use.pack(side='right')
        ui.btn(app,buttons,'Cancel',self.close).pack(side='right',padx=6)
        self.info=app.label(self,'',10,False,MUTED,wraplength=416,justify='left',anchor='w')
        self.info.pack(side='bottom',fill='x',padx=18,pady=(0,10))
        app.label(self,'Space plays a sample. Enter selects the highlighted voice.',
                  10,False,MUTED,wraplength=412,justify='left').pack(anchor='w',padx=18,pady=(10,0))
        body=tk.Frame(self,bg=WHITE,highlightbackground=ui.LINE,highlightthickness=1,padx=6,pady=6)
        body.pack(fill='both',expand=True,padx=16,pady=(8,7))
        bar=ttk.Scrollbar(body)
        bar.pack(side='right',fill='y')
        self.list=tk.Listbox(body,exportselection=False,activestyle='none',font=(FONT,12),bg=WHITE,
                             fg=NAVY,selectbackground=ACCENT,selectforeground=WHITE,relief='flat',
                             yscrollcommand=bar.set,highlightthickness=1,highlightbackground=WHITE,highlightcolor=ui.FOCUS)
        bar.configure(command=self.list.yview)
        self.list.pack(fill='both',expand=True)
        self.list.bind('<<ListboxSelect>>',self.changed)
        self.list.bind('<space>',lambda event:self.preview())
        self.list.bind('<Double-Button-1>',lambda event:self.preview())
        self.list.bind('<Return>',lambda event:self.accept())
        self.bind('<Escape>',lambda event:self.close())
        self.protocol('WM_DELETE_WINDOW',self.close)
        for var in (self.query,self.accent):var.trace_add('write',self.refresh)
        self.refresh()
        panel.present(self,self.list,550,554)

    def refresh(self,*args):
        self.stop()
        self.names=choices(self.accent.get(),self.query.get())
        self.list.delete(0,'end')
        for name in self.names:
            self.list.insert('end','  '+(name if name.endswith('(UK)') else name+' (US)'))
        if self.names:
            i=self.names.index(self.chosen) if self.chosen in self.names else 0
            self.list.selection_set(i)
            self.list.activate(i)
            self.list.see(i)
        self.changed()

    def changed(self,*args):
        selected=self.list.curselection()
        if selected:
            name=self.names[selected[0]]
            if name!=self.chosen:self.stop()
            self.chosen=name
        state='normal' if selected else 'disabled'
        self.play.config(state=state)
        self.use.config(state=state)
        self.compare.config(state='normal' if self.prior() and selected else 'disabled')
        if not self.timer:self.info.config(text=(f'{len(self.names)} voices   /   Selected {self.chosen}' if selected else 'No matching voice. Try another search.'))

    def stop(self):
        if self.timer:
            import winsound
            self.after_cancel(self.timer)
            winsound.PlaySound(None,0)
            self.timer=None
            self.play.config(text='Play',image=ui.icon(self.app,'play',ui.TEXT,18,6))

    def preview(self):
        if self.timer:
            self.stop()
            self.changed()
        elif self.list.curselection():
            self.hear(self.chosen)
        return 'break'

    def prior(self):
        return next((n for n in self.history if n!=self.chosen),None)

    def previous(self):
        if self.prior():self.hear(self.prior())

    def hear(self,name):
        import winsound
        self.stop()
        try:
            path,seconds=sample(name)
            winsound.PlaySound(path,winsound.SND_ASYNC|winsound.SND_FILENAME|winsound.SND_NODEFAULT)
        except (ValueError,OSError,KeyError,RuntimeError,wave.Error,EOFError):
            self.info.config(text='Sample unavailable. Choose Use voice, then Listen to try your own script.')
            return
        self.history=[name]+[n for n in self.history if n!=name][:1]
        self.play.config(text='Stop',image=ui.icon(self.app,'square',ui.TEXT,18,6))
        self.compare.config(state='normal' if self.prior() else 'disabled')
        self.info.config(text='Playing '+name+'   /   Selected '+self.chosen)
        self.timer=self.after(round(1000*seconds)+100,self.finished)

    def finished(self):
        self.timer=None
        self.play.config(text='Play',image=ui.icon(self.app,'play',ui.TEXT,18,6))
        self.changed()

    def accept(self):
        if self.list.curselection():
            self.app.voice.set(self.chosen)
            self.close()
        return 'break'

    def close(self):
        self.stop()
        self.destroy()

def browse(app):
    if not app.busy and not app.imported:
        app.w.wait_window(Browser(app))
