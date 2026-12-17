# SPDX-License-Identifier: Apache-2.0
"""Edit timed teaching cards against an existing script."""
from pathlib import Path
from copy import deepcopy
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from PIL import ImageTk
import lessons26 as model
from suite57 import SHELL as NAVY, ON_SHELL as MINT, PAGE, WHITE, MUTED, ACTION as ACCENT, HOVER

class Editor:
    def __init__(self,app,captions,portrait,draft=None):
        self.app=app
        self.captions=captions
        self.portrait=portrait
        self.result=None
        self.web=False
        self.lms=None
        self.timer=None
        self.loading=True
        self.dirty=False
        self.win=w=tk.Toplevel(app.w)
        w.title('Lesson video  /  OpenStage Avatar')
        w.transient(app.w)
        w.configure(bg=PAGE)
        w.geometry(f'{min(1060,w.winfo_screenwidth()-48)}x{min(752,w.winfo_screenheight()-85)}')
        w.minsize(830,626)
        w.protocol('WM_DELETE_WINDOW',self.close)
        w.bind('<Destroy>',self.cleanup,add='+')
        w.bind('<Escape>',lambda e:self.close())
        head=tk.Frame(w,bg=NAVY,padx=18,pady=10)
        head.pack(fill='x')
        app.label(head,'Lesson video',15,True,WHITE).pack(side='left')
        self.playback=app.button(head,'Preview lesson',self.rehearse,MINT,NAVY)
        self.playback.pack(side='right')
        self.publish_button=app.button(head,'Publish to LMS',self.publish,HOVER,WHITE)
        self.publish_button.pack(side='right',padx=(8,12))
        w.bind('<F5>',lambda e:self.rehearse())
        app.button(head,'Save project',self.save_project,HOVER,WHITE).pack(side='right',padx=14)
        w.bind('<Control-s>',lambda e:self.save_project())
        footer=tk.Frame(w,bg=WHITE,padx=14,pady=10)
        footer.pack(side='bottom',fill='x')
        app.button(footer,'Export lesson MP4',self.export,ACCENT,WHITE).pack(side='right')
        app.button(footer,'Export web lesson',lambda:self.export(True),NAVY,WHITE).pack(side='right',padx=(6,0))
        app.button(footer,'Back',self.close,PAGE,NAVY).pack(side='right',padx=8)
        self.status=app.label(footer,'',10,False,MUTED,wraplength=330,justify='left')
        self.status.pack(side='left')
        body=tk.Frame(w,bg=PAGE)
        body.pack(fill='both',expand=True,padx=14,pady=12)
        body.columnconfigure(0,weight=4,uniform='panel')
        body.columnconfigure(1,weight=5,uniform='panel')
        body.rowconfigure(0,weight=1)
        left=tk.Frame(body,bg=WHITE,padx=14,pady=10)
        left.grid(row=0,column=0,sticky='nsew',padx=(0,6))
        right=tk.Frame(body,bg=WHITE,padx=14,pady=10)
        right.grid(row=0,column=1,sticky='nsew',padx=(6,0))
        app.label(left,'Lesson name',11,True).pack(anchor='w')
        self.course=tk.StringVar(master=w)
        ttk.Entry(left,textvariable=self.course,font=('Segoe UI',11)).pack(fill='x',pady=(3,10))
        app.label(left,'Narration',11,True).pack(anchor='w')
        app.label(left,'Select a line to see its card. A dot marks the start of a chapter.',10,False,MUTED,
                  wraplength=306,justify='left').pack(anchor='w',pady=(1,7))
        tools=tk.Frame(left,bg=WHITE)
        tools.pack(side='bottom',fill='x',pady=(8,0))
        app.button(tools,'Open cards',self.open_cards,PAGE,NAVY).pack(side='left')
        app.button(tools,'Save cards as…',self.save_cards,PAGE,NAVY).pack(side='left',padx=6)
        self.toggle=app.button(left,'',self.toggle_card,NAVY,WHITE)
        self.toggle.pack(side='bottom',fill='x',pady=4)
        self.caption=tk.Text(left,font=('Segoe UI',10),height=3,width=10,wrap='word',
                             bg=WHITE,fg=NAVY,relief='flat',padx=2,pady=5)
        self.caption.pack(side='bottom',fill='x',pady=(4,0))
        box=tk.Frame(left,bg=PAGE)
        box.pack(fill='both',expand=True)
        self.list=tk.Listbox(box,font=('Segoe UI',11),height=5,width=15,bg=PAGE,fg=NAVY,
                        exportselection=False,activestyle='none',selectbackground=MINT,selectforeground=NAVY,
                        relief='flat',highlightthickness=0)
        bar=ttk.Scrollbar(box,command=self.list.yview)
        bar.pack(side='right',fill='y')
        self.list.configure(yscrollcommand=bar.set)
        self.list.pack(fill='both',expand=True)
        self.list.bind('<<ListboxSelect>>',self.select)
        self.course.trace_add('write',self.changed)
        self.section=tk.StringVar(master=w)
        self.title=tk.StringVar(master=w)
        self.kind=tk.StringVar(master=w)
        form=tk.Frame(right,bg=WHITE)
        form.pack(side='bottom',fill='x')
        for label,var in [('Chapter name',self.section),('Headline',self.title)]:
            app.label(form,label,10,True).pack(anchor='w',pady=(4,1))
            ttk.Entry(form,textvariable=var,font=('Segoe UI',11)).pack(fill='x')
            var.trace_add('write',self.changed)
        row=tk.Frame(form,bg=WHITE)
        row.pack(fill='x',pady=(7,3))
        ttk.Combobox(row,values=('Supporting text','Numbered steps'),state='readonly',
                    width=18,textvariable=self.kind).pack(side='left')
        self.hint=app.label(row,'',9,False,MUTED)
        self.hint.pack(side='left',padx=6)
        self.kind.trace_add('write',self.changed)
        self.body=tk.Text(form,font=('Segoe UI',10),height=4,width=20,wrap='word',bg=PAGE,fg=NAVY,
                          relief='flat',padx=6,pady=4,undo=True)
        self.body.pack(fill='x')
        self.body.bind('<<Modified>>',self.body_change)
        self.label=app.label(right,'',11,True)
        self.label.pack(anchor='w',pady=(0,5))
        self.canvas=tk.Canvas(right,bg=PAGE,highlightthickness=0,width=300,height=145)
        self.canvas.pack(fill='both',expand=True)
        self.canvas.bind('<Configure>',self.schedule)
        self.replace(deepcopy(draft) if draft else model.initial(captions))
        w.grab_set()

    def replace(self,data):
        self.loading=True
        self.course.set(data['course'])
        self.cards={c['line']:c for c in data['cards']}
        self.line=1
        self.dirty=False
        self.refresh_list()
        self.show()

    def refresh_list(self):
        self.list.delete(0,'end')
        for i,line in enumerate(self.captions,1):
            self.list.insert('end',f' {"●" if i in self.cards else "  "}   {i:02}   {line}')
            if i in self.cards:self.list.itemconfig(i-1,fg=ACCENT)
        self.list.selection_set(self.line-1)
        self.list.activate(self.line-1)
        self.list.see(self.line-1)

    def show(self):
        self.loading=True
        self.active=max(n for n in self.cards if n<=self.line)
        card=self.cards[self.active]
        index=sorted(self.cards).index(self.active)
        self.label.config(text=f'Card {index+1} of {len(self.cards)}    /    Starts at line {self.active}')
        self.section.set(card['section'])
        self.title.set(card['title'])
        self.kind.set('Numbered steps' if card.get('steps') else 'Supporting text')
        self.body.delete('1.0','end')
        self.body.insert('1.0','\n'.join(card['steps']) if card.get('steps') else card.get('detail',''))
        self.body.edit_reset()
        self.body.edit_modified(False)
        self.caption.config(state='normal')
        self.caption.delete('1.0','end')
        self.caption.insert('1.0',self.captions[self.line-1])
        self.caption.config(state='disabled')
        self.toggle.config(text='First card starts here' if self.line==1 else
                          'Remove this card' if self.line in self.cards else f'+  Start a card at line {self.line}',
                          state='disabled' if self.line==1 else 'normal')
        self.loading=False
        self.schedule()

    def commit(self):
        if self.loading:return
        item=dict(line=self.active,section=self.section.get().strip(),title=self.title.get().strip())
        text=self.body.get('1.0','end-1c').strip()
        if self.kind.get()=='Numbered steps' and text:item['steps']=model.lines(text)
        else:item['detail']=text
        self.cards[self.active]=item

    def data(self):
        self.commit()
        return dict(course=self.course.get().strip(),cards=[self.cards[n] for n in sorted(self.cards)])

    def body_change(self,event):
        if self.body.edit_modified():
            self.body.edit_modified(False)
            self.changed()

    def changed(self,*_):
        if not self.loading:
            self.dirty=True
            self.schedule()

    def schedule(self,*_):
        if self.timer is not None:self.win.after_cancel(self.timer)
        self.timer=self.win.after(125,self.render)

    def cleanup(self,event):
        if event.widget is self.win and self.timer is not None:
            self.win.after_cancel(self.timer)
            self.timer=None

    def render(self):
        if self.timer is not None:self.win.after_cancel(self.timer)
        self.timer=None
        self.hint.config(text='One step per line, up to four' if self.kind.get()=='Numbered steps' else 'Optional')
        c=self.canvas
        c.delete('all')
        w,h=c.winfo_width(),c.winfo_height()
        try:
            data=self.data()
            if self.dirty:self.app.store_cards(self.captions,data)
            width=max(16,min(w,int(h*16/9)))
            img=model.preview(data,sorted(self.cards).index(self.active),self.portrait,width)
            self.photo=ImageTk.PhotoImage(img,master=c)
            c.create_image(w/2,h/2,image=self.photo)
            self.status.config(text='Save project keeps the script, cards and presenter settings together.',fg=MUTED)
        except ValueError as e:
            self.status.config(text=str(e),fg='#9c4226')
            c.create_text(w/2,h/2,text='Adjust the card text to see the preview.',fill=NAVY,width=max(100,w-24))

    def select(self,*_):
        item=self.list.curselection()
        if not item or self.line==item[0]+1:return
        self.commit()
        self.line=item[0]+1
        self.show()

    def toggle_card(self):
        if self.line==1:return
        self.commit()
        if self.line in self.cards:
            if not messagebox.askyesno('Remove card','Keep this narration and extend the preceding card through it?',parent=self.win):return
            del self.cards[self.line]
        elif len(self.cards)>=32:
            self.status.config(text='A lesson can have up to 32 cards.',fg='#9c4226')
            return
        else:self.cards[self.line]=model.new_card(self.line,self.captions[self.line-1])
        self.dirty=True
        self.refresh_list()
        self.show()

    def open_cards(self):
        path=filedialog.askopenfilename(parent=self.win,filetypes=[('Lesson cards','*.json')])
        if not path:return
        try:data=model.read(Path(path),self.captions)
        except (OSError,ValueError) as e:
            messagebox.showerror('Cannot load lesson cards',str(e),parent=self.win)
            return
        if self.dirty and not messagebox.askyesno('Open cards','Replace the current card edits?',parent=self.win):return
        self.replace(data)
        self.app.store_cards(self.captions,self.data())

    def save_project(self):
        self.app.store_cards(self.captions,self.data())
        if self.app.save_project(parent=self.win):
            self.dirty=False
            self.status.config(text='Project saved',fg=ACCENT)
        return 'break'

    def save_cards(self):
        path=filedialog.asksaveasfilename(parent=self.win,defaultextension='.json',filetypes=[('Lesson cards','*.json')],
                                          initialfile='Lesson_Cards.json',confirmoverwrite=False)
        if not path:return
        try:model.save(Path(path),self.data(),self.captions)
        except FileExistsError:
            messagebox.showerror('Choose a new name','An existing card file already uses that name.',parent=self.win)
            return
        except (ValueError,OSError) as e:
            messagebox.showerror('Cannot save cards',str(e),parent=self.win)
            return
        self.dirty=False
        self.status.config(text='Saved '+Path(path).name,fg=ACCENT)

    def rehearse(self):
        from player30 import Player
        deck=deepcopy(self.data())
        try:model.validate(deck,self.captions)
        except ValueError as e:
            messagebox.showerror('Check lesson cards',str(e),parent=self.win)
            return
        self.app.store_cards(self.captions,deck)
        player=Player(self,self.app.current_job(),deck)
        self.win.wait_window(player.win)
        return 'break'

    def publish(self):
        from publish31 import Publish
        try:model.validate(self.data(),self.captions)
        except ValueError as e:
            messagebox.showerror('Check lesson cards',str(e),parent=self.win)
            return
        panel=Publish(self)
        self.win.wait_window(panel.win)
        self.win.grab_set()
        if panel.result:
            self.lms=panel.result
            self.export()

    def export(self,web=False):
        try:model.validate(self.data(),self.captions)
        except ValueError as e:
            messagebox.showerror('Check lesson cards',str(e),parent=self.win)
            return
        self.web=web
        self.result=deepcopy(self.data())
        self.close()

    def close(self):
        if self.timer is not None:
            self.win.after_cancel(self.timer)
            self.timer=None
        self.draft=self.data()
        self.win.destroy()
