# SPDX-License-Identifier: Apache-2.0
"""Edit one spoken line while keeping the displayed caption intact."""
import tkinter as tk
from tkinter import ttk,messagebox
import speech45 as speech
import workspace41 as ui

def selected(app):
    physical=int(app.text.index('insert').split('.')[0])
    lines=app.text.get('1.0','end-1c').split('\n')
    visible=[i for i,line in enumerate(lines,1) if line.strip()]
    if not visible:return 0
    return min(range(1,len(visible)+1),key=lambda n:abs(visible[n-1]-physical))

class Reading:
    def __init__(self,app):
        self.app=app
        self.index=selected(app)
        self.keys=list(speech.keys(app.current_job().text))
        self.key=self.keys[self.index-1]
        self.win=w=tk.Toplevel(app.w)
        w.title('Pronunciation and timing')
        w.transient(app.w)
        w.configure(bg=ui.WHITE)
        w.resizable(False,False)
        head=tk.Frame(w,bg=ui.SHELL,padx=20,pady=12)
        head.pack(fill='x')
        app.label(head,'Pronunciation and timing',15,True,ui.WHITE).pack(side='left')
        app.label(head,f'Caption {self.index} of {len(self.keys)}',10,True,ui.MINT).pack(side='right',padx=(25,0))
        card=tk.Frame(w,bg=ui.WHITE,padx=20,pady=14)
        card.pack(fill='x')
        app.label(card,'Caption and transcript',11,True,ui.TEXT).pack(anchor='w')
        read=tk.Text(card,height=3,width=56,font=(ui.FONT,11),wrap='word',bg=ui.SOFT,fg=ui.TEXT,
                    padx=8,pady=6,relief='flat')
        read.insert('1.0',self.key[0])
        read.config(state='disabled')
        read.pack(fill='x',pady=(5,12))
        app.label(card,'Say this instead',11,True,ui.TEXT).pack(anchor='w')
        app.label(card,'Spell out a name or acronym the way it should sound. Leave blank to read the caption.',
                  10,False,ui.MUTED,wraplength=500,justify='left').pack(anchor='w',pady=(2,5))
        self.say=tk.Text(card,height=3,width=56,font=(ui.FONT,11),wrap='word',undo=True,padx=8,pady=6,
                         relief='flat',highlightthickness=1,highlightcolor=ui.FOCUS,highlightbackground=ui.EDGE)
        self.say.pack(fill='x')
        for key,move in [('Tab','tk_focusNext'),('Shift-Tab','tk_focusPrev')]:
            self.say.bind('<'+key+'>',lambda e,fn=move:(getattr(self.say,fn)().focus_set(),'break')[1])
        self.say.bind('<Control-Return>',lambda e:self.apply(True))
        controls=tk.Frame(card,bg=ui.WHITE)
        controls.pack(fill='x',pady=12)
        self.style=tk.StringVar(w)
        self.pause=tk.StringVar(w)
        for col,(label,var,items) in enumerate([('Line emphasis',self.style,speech.STYLES),('Pause after this line',self.pause,speech.PAUSES)]):
            controls.columnconfigure(col,weight=1,uniform='pair')
            pad=(0,8) if col==0 else (8,0)
            app.label(controls,label,10,True,ui.TEXT).grid(row=0,column=col,sticky='w',padx=pad,pady=(0,4))
            ttk.Combobox(controls,textvariable=var,values=list(items),state='readonly',font=(ui.FONT,11)).grid(
                row=1,column=col,sticky='ew',padx=pad)
        app.label(card,'Changing the caption text resets its reading. If a line repeats, check its settings after adding or deleting a copy.',
                  10,False,ui.MUTED,wraplength=500,justify='left').pack(anchor='w')
        foot=tk.Frame(w,bg=ui.WHITE,padx=20,pady=14)
        foot.pack(fill='x')
        ui.btn(app,foot,'Reset',lambda:self.load(speech.DEFAULT)).pack(side='left')
        ui.btn(app,foot,'Apply',self.apply,kind='accent').pack(side='right')
        ui.btn(app,foot,'Apply and listen',lambda:self.apply(True),'volume-2','link').pack(side='right',padx=8)
        ui.btn(app,foot,'Cancel',self.close).pack(side='right')
        self.load(app.reading.get(self.key,speech.DEFAULT))
        w.bind('<Escape>',lambda e:self.close())
        w.bind('<Control-Return>',lambda e:self.apply(True))
        w.protocol('WM_DELETE_WINDOW',self.close)
        w.grab_set()
        self.say.focus_set()

    def load(self,row):
        spoken,ms,style=row
        self.say.delete('1.0','end')
        self.say.insert('1.0',spoken)
        self.style.set(style)
        self.pause.set(next(k for k,v in speech.PAUSES.items() if v==ms))

    def close(self):
        self.win.destroy()
        self.app.text.focus_set()

    def apply(self,listen=False):
        app=self.app
        spoken=' '.join(self.say.get('1.0','end-1c').split())
        if spoken==self.key[0]:spoken=''
        row=(spoken,speech.PAUSES[self.pause.get()],self.style.get())
        if row==speech.DEFAULT:app.reading.pop(self.key,None)
        else:
            try:speech.checked([(self.index,*row)],app.current_job().text)
            except ValueError:
                messagebox.showinfo('Check pronunciation','Use up to 2,000 printable characters for one spoken line.',parent=self.win)
                return 'break'
            app.reading[self.key]=row
        self.close()
        app.update_count()
        app.status.set(f'Caption {self.index} will use '+('the default reading.' if row==speech.DEFAULT else 'your reading settings.'))
        if listen:app.listen(self.index)
        return 'break'

def edit(app):
    if app.busy or app.imported:return
    if not selected(app):
        app.status.set('Enter a caption first, then choose Edit reading.')
        app.text.focus_set()
        return
    return Reading(app)

