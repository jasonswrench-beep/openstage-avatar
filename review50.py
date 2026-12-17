# SPDX-License-Identifier: Apache-2.0
"""Read-only comparison of the current slide and the proposed narration."""
from difflib import SequenceMatcher
import tkinter as tk
from tkinter import ttk
import speech45,workspace41 as ui

def differences(before,after):
    left=speech45.captions(before)
    right=speech45.captions(after)
    groups=SequenceMatcher(None,left,right,autojunk=len(left)+len(right)>400).get_opcodes()
    return [(start,end,new_start,new_end) for tag,start,end,new_start,new_end in groups if tag!='equal']

class Compare:
    def __init__(self,app):
        self.app=app
        self.indices=[i for i,r in enumerate(app.rows) if r.changed]
        self.pos=self.indices.index(app.index) if app.index in self.indices else 0
        w=self.win=tk.Toplevel(app.w)
        w.transient(app.w)
        w.title('Compare scripts | OpenStage Avatar')
        w.geometry('910x535')
        w.minsize(740,440)
        w.configure(bg=ui.WHITE)
        w.protocol('WM_DELETE_WINDOW',self.close)
        w.bind('<Escape>',lambda e:self.close())
        w.bind('<Alt-Left>',lambda e:self.move(-1))
        w.bind('<Alt-Right>',lambda e:self.move(1))
        def label(parent,text='',size=11,bold=False,color=ui.TEXT):
            return tk.Label(parent,text=text,font=(ui.FONT,size,'bold' if bold else 'normal'),fg=color,
                            bg=parent['bg'],justify='left',anchor='w')
        bar=tk.Frame(w,bg=ui.SHELL,padx=18,pady=12)
        bar.pack(fill='x')
        label(bar,'Compare scripts',15,True,ui.WHITE).pack(side='left')
        self.position=label(bar,size=10,bold=True,color=ui.MINT)
        self.position.pack(side='right')
        foot=tk.Frame(w,bg=ui.PAGE,padx=16,pady=12)
        foot.pack(side='bottom',fill='x')
        self.prev=ui.btn(app,foot,'Previous',lambda:self.move(-1))
        self.prev.pack(side='left')
        self.next=ui.btn(app,foot,'Next',lambda:self.move(1))
        self.next.pack(side='left',padx=6)
        ui.btn(app,foot,'Back to editor',self.close,kind='accent').pack(side='right')
        self.revert=ui.btn(app,foot,'Revert this script',self.use_original,kind='danger')
        self.revert.pack(side='right',padx=10)
        body=tk.Frame(w,bg=ui.WHITE,padx=18,pady=15)
        body.pack(fill='both',expand=True)
        self.title=label(body,size=13,bold=True)
        self.title.pack(fill='x')
        body.bind('<Configure>',lambda e:self.title.config(wraplength=max(260,e.width-45)))
        self.info=label(body,size=10,color=ui.MUTED)
        self.info.pack(fill='x',pady=(4,12))
        label(body,'Highlighted captions differ. Return to the editor to change text or update the videos.',10,color=ui.MUTED).pack(side='bottom',anchor='w',pady=(12,0))
        panes=tk.Frame(body,bg=ui.WHITE)
        panes.pack(fill='both',expand=True)
        panes.rowconfigure(0,weight=1)
        self.boxes=[]
        for col,(title,bg,fg) in enumerate([('Current slide','#FDEBE6','#893D21'),('Proposed narration',ui.TINT,ui.TEAL)]):
            panes.columnconfigure(col,weight=1,uniform='text')
            panel=tk.Frame(panes,bg=ui.WHITE)
            panel.grid(row=0,column=col,sticky='nsew',padx=(0,7) if col==0 else (7,0))
            label(panel,title,11,True,fg).pack(fill='x',pady=(0,7))
            border=tk.Frame(panel,bg=ui.LINE,padx=1,pady=1)
            border.pack(fill='both',expand=True)
            box=tk.Text(border,width=10,height=5,wrap='word',font=(ui.FONT,11),bg=ui.WHITE,fg=ui.TEXT,
                        spacing3=9,padx=10,pady=10,relief='flat',highlightthickness=1,highlightcolor=ui.FOCUS)
            scroll=ttk.Scrollbar(border,command=box.yview)
            scroll.pack(side='right',fill='y')
            box.configure(yscrollcommand=scroll.set)
            box.pack(fill='both',expand=True)
            box.tag_configure('changed',background=bg,foreground=fg)
            box.tag_configure('empty',foreground=ui.MUTED)
            box.bind('<Tab>',lambda e:(e.widget.tk_focusNext().focus_set(),'break')[1])
            self.boxes.append(box)
        self.show()
        w.grab_set()
        self.boxes[1].focus_set()

    def show(self):
        i=self.indices[self.pos]
        row=self.app.rows[i]
        self.app.pick(i)
        changes=differences(row.original,row.text)
        self.title.config(text=f'Slide {row.number}   {row.title}')
        self.position.config(text=f'Changed script {self.pos+1} of {len(self.indices)}')
        self.info.config(text=f'{row.presenter}   /   {row.voice}     ·     {len(changes)} changed passage'+('s' if len(changes)!=1 else ''))
        self.prev.configure(state='normal' if self.pos else 'disabled')
        self.next.configure(state='normal' if self.pos+1<len(self.indices) else 'disabled')
        for col,(box,text) in enumerate(zip(self.boxes,(row.original,row.text))):
            box.configure(state='normal')
            box.delete('1.0','end')
            lines=speech45.captions(text)
            if lines:
                box.insert('1.0','\n'.join(lines))
                for group in changes:
                    first,last=group[2*col:2*col+2]
                    if first<last:box.tag_add('changed',f'{first+1}.0',f'{last}.end')
                box.yview(f'{max(1,changes[0][2*col])}.0')
            else:box.insert('1.0','No narration. Enter text before updating.','empty')
            box.configure(state='disabled')

    def move(self,delta):
        if 0<=self.pos+delta<len(self.indices):
            self.pos+=delta
            self.show()

    def use_original(self):
        self.app.revert()
        self.indices.pop(self.pos)
        if not self.indices:
            self.app.only.set(False)
            self.app.list_rows()
            self.close()
            return
        self.pos=min(self.pos,len(self.indices)-1)
        self.show()

    def close(self):
        self.win.destroy()
        self.app.text.focus_set()
