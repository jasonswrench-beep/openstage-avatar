# SPDX-License-Identifier: Apache-2.0
"""Review scripted avatar sources in a private Author session, then return only changes."""
from dataclasses import dataclass,replace
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile,BadZipFile
import json,queue,threading
import tkinter as tk
from tkinter import messagebox,ttk
import drafts49,batch53
import bridge32,projects27,speech45,studio20 as studio,workspace41 as ui

def canonical(text):
    return '\n'.join(speech45.captions(text))

@dataclass
class Row:
    number:int
    title:str
    source:Path
    fmt:str
    description:str
    selected:bool
    original:str=''
    text:str=''
    presenter:str=''
    voice:str=''
    cues:tuple=()
    error:str=''
    key:str=''
    identity:str=''
    saved:bool=False
    speed:float=1.

    @property
    def changed(self):
        return not self.error and canonical(self.text)!=canonical(self.original)

    def reading(self):
        return speech45.collect(self.text,speech45.restore(self.original,self.cues))

def matches(rows,needle):
    if not needle.strip():return []
    return [(i,r.text.count(needle)) for i,r in enumerate(rows) if not r.error and needle in r.text]

def substitute(rows,indices,needle,replacement):
    if not needle.strip() or needle==replacement:raise ValueError('Enter different text.')
    changes={}
    for i in indices:
        row=rows[i]
        if row.error or needle not in row.text:continue
        if len(row.text)+row.text.count(needle)*(len(replacement)-len(needle))>projects27.LIMITS['project.json']:
            raise ValueError(f'Slide {row.number} would be too long.')
        value=row.text.replace(needle,replacement)
        if not canonical(value):raise ValueError(f'Slide {row.number} would have an empty script.')
        changes[i]=value
    for i,value in changes.items():rows[i].text=value
    return len(changes)

def load(session):
    session=bridge32.checked(session)
    file=session/'scripts.json'
    if file.stat().st_size>16_000_000:raise ValueError('The script list is too large.')
    data=json.loads(file.read_text('utf8'))
    if not isinstance(data,list) or not data:raise ValueError('No scripts received.')
    rows=[]
    for i,entry in enumerate(data):
        source=session/f'input-{i}.osavatar'
        row=Row(entry['number'],entry['title'],source,'webm' if entry['src'].endswith('.webm') else 'mp4',
                entry['description'],entry['selected'])
        rows.append(row)
        if not source.is_file():
            row.error='Missing editable source. Restore the avatar-sources folder in Author.'
            continue
        try:
            # Read only metadata here. Import a portrait or recording only for a requested render.
            with ZipFile(source) as archive:
                info=archive.getinfo('project.json')
                if info.file_size>projects27.LIMITS['project.json']:raise ValueError()
                payload=json.loads(archive.read(info))
                projects27.check(payload)
                if payload['author'] or payload.get('lesson') is not None:raise ValueError()
                row.original=row.text=payload['script']
                if entry.get('identity'):
                    row.identity=entry['identity']
                    row.saved=entry.get('saved') is True
                    row.key=drafts49.script_key(row.identity,entry['src'],row.original)
                row.presenter=payload['presenter']
                row.voice=payload['voice']
                row.speed=payload['speed']
                row.cues=speech45.checked(payload.get('reading',[]),row.text)
        except (ValueError,KeyError,BadZipFile,OSError,RuntimeError,TypeError):
            row.error='Unreadable source. Open this video separately in Author to check it.'
    return rows

def send(session,rows,notify,cancel):
    session=bridge32.checked(session)
    changed=[i for i,r in enumerate(rows) if r.changed]
    if not changed:raise ValueError('Edit at least one script first.')
    for i in changed:
        row=rows[i]
        if not canonical(row.text):raise ValueError(f'Slide {row.number} needs narration.')
        if row.source!=session/f'input-{i}.osavatar':raise ValueError('Reopen the script list in Author.')
    weights=[speech45.duration(rows[i].text,rows[i].reading(),rows[i].speed) for i in changed]
    with TemporaryDirectory(dir=session) as tmp, batch53.Batch(weights,notify) as batch:
        ready=Path(tmp)/'ready'
        ready.mkdir()
        for n,i in enumerate(changed,1):
            studio.ensure_active(cancel)
            row=rows[i]
            label=f'Slide {row.number}  ({n} of {len(changed)})'
            progress=batch.progress(n-1,label)
            progress('Opening saved settings',0)
            try:
                doc=projects27.open_project(row.source)
                if not doc.presenter_ok:
                    raise ValueError('Choose a replacement portrait in Edit avatar video first.')
                if doc.job.imported or doc.deck is not None or doc.job.text!=row.original or doc.job.cues!=row.cues:
                    raise ValueError('The saved script changed. Reopen the script list.')
                job=replace(doc.job,text=row.text,recording=None,cues=row.reading())
                stage=Path(tmp)/f'avatar-48-{n}'
                stage.mkdir()
                bridge32.render(stage,job,progress,cancel,row.description,output=row.fmt)
                stage.rename(ready/str(n))
                progress('Verified',100)
            except studio.runner12.Cancelled:raise
            except Exception as exc:raise ValueError(f'Slide {row.number} ({row.title}). {exc}') from exc
        (ready/'batch.json').write_text(json.dumps(dict(changed=changed)),encoding='utf8')
        studio.ensure_active(cancel)
        ready.rename(session/'batch')
        notify('Updates ready for Author',100)

class Editor:
    def __init__(self,w,folder):
        self.w=w
        self.session=bridge32.checked(folder)
        self.rows=load(self.session)
        self.art={}
        ui.suite.install(self)
        self.busy=False
        self.index=None
        self.cancel=threading.Event()
        self.events=queue.Queue()
        w.title('Edit avatar scripts | OpenStage Avatar')
        w.geometry('940x625')
        w.minsize(780,535)
        w.configure(bg=ui.WHITE)
        w.protocol('WM_DELETE_WINDOW',self.close)
        w.bind('<Escape>',lambda e:self.close())
        w.bind('<Control-s>',lambda e:self.save())
        def label(parent,text='',size=11,bold=False,fg=ui.TEXT,**kw):
            return tk.Label(parent,text=text,bg=parent['bg'],fg=fg,font=(ui.FONT,size,'bold' if bold else 'normal'),
                            anchor='w',justify='left',**kw)
        bar=tk.Frame(w,bg=ui.SHELL,padx=20,pady=12)
        bar.pack(fill='x')
        ui.suite.brand(self,bar)
        label(bar,'Edit avatar scripts',11,False,ui.suite.QUIET).pack(side='left')
        self.find=ui.btn(self,bar,'Find and replace...',self.replace_words,kind='primary')
        self.find.pack(side='right')
        import gpu_ui54
        self.render_settings=ui.btn(self,bar,'Rendering settings...',lambda:gpu_ui54.show(self),kind='shell')
        self.render_settings.pack(side='right',padx=8)
        w.bind('<Control-h>',lambda e:self.replace_words())
        foot=tk.Frame(w,bg=ui.PAGE,padx=18,pady=12)
        foot.pack(side='bottom',fill='x')
        self.go=ui.btn(self,foot,'Update videos',self.save,'save','accent')
        self.go.pack(side='right')
        self.back=ui.btn(self,foot,'Close',self.close)
        self.back.pack(side='right',padx=9)
        self.status=label(foot,size=10,bold=True,fg=ui.TEAL,wraplength=460)
        self.status.pack(side='left',fill='x',expand=True)
        self.bar=ttk.Progressbar(w,maximum=100)
        self.draft=None
        self.pending=None
        self.draft_status=label(foot,size=10,fg=ui.MUTED)
        self.draft_status.pack(side='right',padx=6)
        w.bind('<Destroy>',self.release,add='+')
        body=tk.Frame(w,bg=ui.WHITE,padx=18,pady=16)
        body.pack(fill='both',expand=True)
        left=tk.Frame(body,bg=ui.WHITE,width=285)
        left.pack(side='left',fill='y')
        left.pack_propagate(False)
        label(left,'Unlocked videos',12,True).pack(anchor='w')
        self.only=tk.BooleanVar(w,False)
        self.filter=tk.Checkbutton(left,text='Show changes only',variable=self.only,bg=ui.WHITE,
                                    command=self.list_rows,font=(ui.FONT,10),fg=ui.TEXT)
        self.filter.pack(anchor='w',pady=(4,9))
        self.tree=ttk.Treeview(left,columns=('name','state'),show='headings',selectmode='browse')
        self.tree.heading('name',text='Slide',anchor='w')
        self.tree.heading('state',text='Status',anchor='w')
        self.tree.column('name',width=178,minwidth=90)
        self.tree.column('state',width=80,minwidth=72,stretch=False)
        self.tree.tag_configure('Changed',foreground=ui.TEAL)
        self.tree.tag_configure('Missing',foreground='#854B10')
        self.tree.tag_configure('Empty',foreground='#9E282C')
        scroll=ttk.Scrollbar(left,command=self.tree.yview)
        scroll.pack(side='right',fill='y')
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(fill='both',expand=True)
        self.tree.bind('<<TreeviewSelect>>',self.select)
        panel=tk.Frame(body,bg=ui.WHITE,padx=0)
        panel.pack(side='left',fill='both',expand=True,padx=(20,0))
        self.title=label(panel,size=13,bold=True)
        self.title.pack(fill='x')
        self.who=label(panel,size=10,fg=ui.MUTED)
        self.who.pack(fill='x',pady=(4,14))
        controls=tk.Frame(panel,bg=ui.WHITE)
        controls.pack(fill='x')
        label(controls,'Narration',11,True).pack(side='left')
        self.reset=ui.btn(self,controls,'Revert script',self.revert)
        self.reset.pack(side='right')
        self.compare_btn=ui.btn(self,controls,'Compare...',self.compare,kind='link')
        self.compare_btn.pack(side='right',padx=4)
        self.note=label(panel,size=10,fg=ui.MUTED,wraplength=410)
        self.note.pack(fill='x',side='bottom',pady=(8,0))
        panel.bind('<Configure>',lambda e:[o.configure(wraplength=max(200,e.width-10)) for o in (self.title,self.note,self.who)])
        box=tk.Frame(panel,bg=ui.EDGE,padx=1,pady=1)
        box.pack(fill='both',expand=True,pady=(6,0))
        self.text=tk.Text(box,undo=True,wrap='word',height=6,width=25,fg=ui.TEXT,bg=ui.WHITE,relief='flat',
                          font=(ui.FONT,12),padx=12,pady=12,spacing3=5,highlightthickness=1,highlightcolor=ui.FOCUS)
        sc=ttk.Scrollbar(box,command=self.text.yview)
        sc.pack(side='right',fill='y')
        self.text.configure(yscrollcommand=sc.set)
        self.text.pack(fill='both',expand=True)
        self.text.bind('<<Modified>>',self.edit)
        self.text.bind('<Tab>',lambda e:(self.text.tk_focusNext().focus_set(),'break')[1])
        self.list_rows()
        self.setup_draft()

    def release(self,event):
        if event.widget==self.w:
            self.cancel_timer()
            if self.draft:self.draft.close()

    def setup_draft(self):
        folder=studio.CACHE/'recovery'
        if not drafts49.available(folder):
            self.draft_status.config(text='Local drafts off')
            return
        marker=self.session/'project.key'
        keys=[row.key for row in self.rows if not row.error]
        if not marker.is_file() or not all(keys) or len(keys)!=len(set(keys)):
            self.draft_status.config(text='Recovery unavailable')
            return
        try:
            draft=drafts49.Draft(folder,marker.read_text('ascii'))
            saved=draft.open(self.rows)
        except (OSError,ValueError):
            self.draft_status.config(text='Recovery unavailable',fg='#854B10')
            return
        self.draft=draft
        self.draft_status.config(text='Local drafts on')
        if saved:
            self.w.after_idle(lambda:self.offer(saved))

    def offer(self,saved):
        notice=('Some rendered edits are missing from the current slides. This can happen after an interruption or Undo.\n\n'
                if self.draft.returned else '')
        answer=messagebox.askyesnocancel('Resume script edits?',notice+
            f'Found a local draft for {len(saved)} video(s) in this project.\n\n'
            'Yes restores matching edits for review. Compare each before updating videos. No discards them. Cancel leaves the draft untouched and closes this window.',
            parent=self.w)
        if answer is None:
            self.w.destroy()
            return
        if answer:
            for row in self.rows:
                if row.key in saved and not row.error:row.text=saved[row.key]
            self.only.set(True)
            self.list_rows()
            self.draft_status.config(text='Draft restored')
            if self.draft.returned and self.index is not None:self.compare()
        else:self.flush_draft(clear=True)

    def cancel_timer(self):
        if self.pending is not None:
            self.w.after_cancel(self.pending)
            self.pending=None

    def schedule_draft(self):
        if not self.draft:return
        if self.pending is None:
            self.draft_status.config(text='Saving draft...')
            self.pending=self.w.after(750,self.flush_draft)

    def flush_draft(self,clear=False,sent=False):
        self.cancel_timer()
        if not self.draft:return False
        try:
            self.draft.flush([] if clear else self.rows,sent=self.session if sent else None)
            saved=not clear and any(r.changed for r in self.rows)
            self.draft_status.config(text='Draft saved locally' if saved else 'Local drafts on',fg=ui.MUTED)
            return True
        except (ValueError,OSError):
            self.draft_status.config(text='Draft unavailable',fg='#854B10')
            return False

    def list_rows(self):
        previous=self.index
        self.index=None
        self.tree.delete(*self.tree.get_children())
        visible=[i for i,r in enumerate(self.rows) if r.changed or not self.only.get()]
        for i in visible:self.tree.insert('','end',iid=str(i),values=self.values(i),tags=(self.values(i)[1],))
        if visible:
            i=previous if previous in visible else next((i for i in visible if self.rows[i].selected),visible[0])
            self.pick(i)
        else:
            self.title.config(text='No changes yet')
            self.who.config(text='Clear Show changes only to view all scripts.')
            self.display('')
            self.refresh()

    def values(self,i):
        r=self.rows[i]
        state='Missing' if r.error else 'Empty' if not canonical(r.text) else 'Changed' if r.changed else 'Saved'
        return (f'{r.number}   {r.title}',state)

    def pick(self,i):
        self.tree.selection_set(str(i))
        self.tree.focus(str(i))
        self.tree.see(str(i))
        self.select()

    def select(self,event=None):
        chosen=self.tree.selection()
        if not chosen:return
        i=int(chosen[0])
        if self.index==i:return
        self.index=i
        r=self.rows[i]
        self.title.config(text=f'Slide {r.number}   {r.title}')
        self.who.config(text=r.error or f'{r.presenter}   /   {r.voice}   /   {r.fmt.upper()}')
        self.display(r.text)
        self.refresh()

    def display(self,value):
        self.text.config(state='normal')
        self.text.replace('1.0','end',value)
        self.text.edit_reset()
        self.text.edit_modified(False)
        self.text.mark_set('insert','1.0')
        self.text.yview_moveto(0)

    def edit(self,event=None):
        if self.index is None or not self.text.edit_modified():return
        self.text.edit_modified(False)
        self.rows[self.index].text=self.text.get('1.0','end-1c')
        self.schedule_draft()
        self.refresh()

    def refresh(self):
        r=self.rows[self.index] if self.index is not None else None
        if r:
            values=self.values(self.index)
            self.tree.item(str(self.index),values=values,tags=(values[1],))
        self.text.config(state='normal' if r and not r.error and not self.busy else 'disabled')
        self.find.config(state='disabled' if self.busy else 'normal')
        self.render_settings.config(state='disabled' if self.busy else 'normal')
        self.reset.config(state='normal' if r and r.changed and not self.busy else 'disabled')
        message='One line per caption. Changes update the audio, captions and transcript. Voice and placement stay the same.'
        if r and r.error:message='Other scripts can still be edited.'
        elif r and r.changed and len(r.reading())<len(r.cues):
            message='Edited captions will lose their custom reading settings. Unchanged captions keep theirs.'
        self.note.config(text=message,fg=ui.MUTED if message.startswith('One') else '#854B10')
        if self.busy:return
        changed=[row for row in self.rows if row.changed]
        blank=next((row for row in changed if not canonical(row.text)),None)
        self.compare_btn.config(state='normal' if changed else 'disabled')
        self.go.config(state='normal' if changed and not blank else 'disabled',
                       text='Update video' if len(changed)==1 else 'Update videos')
        self.status.config(text=f'Slide {blank.number} needs narration.' if blank else f'{len(changed)} of {len(self.rows)} videos changed')

    def compare(self):
        if self.busy:return
        self.edit()
        if any(row.changed for row in self.rows):
            from review50 import Compare
            self.comparison=Compare(self)

    def replace_words(self):
        if self.busy:return
        self.edit()
        dialog=self.search_win=tk.Toplevel(self.w)
        dialog.title('Find and replace in scripts')
        dialog.transient(self.w)
        dialog.geometry('715x470')
        dialog.minsize(625,410)
        dialog.configure(bg=ui.WHITE,padx=16,pady=16)
        dialog.bind('<Escape>',lambda e:dialog.destroy())
        def label(parent,text):
            return tk.Label(parent,text=text,bg=ui.WHITE,fg=ui.TEXT,font=(ui.FONT,10),anchor='w')
        fields=tk.Frame(dialog,bg=ui.WHITE)
        fields.pack(fill='x')
        fields.columnconfigure(0,weight=1)
        fields.columnconfigure(1,weight=1)
        old=self.needle=tk.StringVar(dialog)
        new=self.replacement=tk.StringVar(dialog)
        inputs=[]
        for col,(name,var) in enumerate([('Find',old),('Replace with',new)]):
            label(fields,name).grid(row=0,column=col,sticky='w')
            entry=ttk.Entry(fields,textvariable=var,font=(ui.FONT,12))
            entry.grid(row=1,column=col,sticky='ew',padx=(0,10) if col==0 else 0,pady=5)
            inputs.append(entry)
        label(dialog,'Matches exact text, including capitalization, across all unlocked scripts.').pack(fill='x',pady=(0,10))
        foot=tk.Frame(dialog,bg=ui.WHITE)
        foot.pack(side='bottom',fill='x',pady=(10,0))
        frame=tk.Frame(dialog,bg=ui.WHITE)
        frame.pack(fill='both',expand=True)
        results=self.matches=ttk.Treeview(frame,columns=('slide','count','sample'),show='headings',selectmode='extended')
        for key,title,width in [('slide','Slide',185),('count','Matches',75),('sample','First match',295)]:
            results.column(key,width=width,stretch=key=='sample')
            results.heading(key,text=title,anchor='w')
        sc=ttk.Scrollbar(frame,command=results.yview)
        sc.pack(side='right',fill='y')
        results.config(yscrollcommand=sc.set)
        results.pack(fill='both',expand=True)
        label(dialog,'Select videos with Ctrl or Shift. All occurrences in each selected video will change.').pack(anchor='w',pady=(9,0))
        summary=label(foot,'')
        summary.pack(side='left')
        def apply():
            ids=sorted(map(int,results.selection()))
            if not ids:return
            try:n=substitute(self.rows,ids,old.get(),new.get())
            except ValueError as exc:
                messagebox.showerror('Check the replacement',str(exc),parent=dialog)
                return
            dialog.destroy()
            self.only.set(False)
            self.schedule_draft()
            self.index=ids[0]
            self.list_rows()
            self.status.config(text=f'Replaced text in {n} video'+('s' if n!=1 else '')+'. Review before updating.')
        action=self.apply_words=ui.btn(self,foot,'Replace in selected',apply,kind='accent')
        action.pack(side='right')
        ui.btn(self,foot,'Cancel',dialog.destroy).pack(side='right',padx=8)
        ui.btn(self,foot,'Select all',lambda:results.selection_set(results.get_children())).pack(side='right')
        def status(*_):
            n=len(results.selection())
            summary.config(text=f'{n} of {len(results.get_children())} videos selected')
            action.config(state='normal' if n and old.get()!=new.get() else 'disabled')
        def search(*_):
            results.delete(*results.get_children())
            needle=old.get()
            for i,count in matches(self.rows,needle):
                row=self.rows[i]
                start=row.text.index(needle)
                sample=row.text[max(0,start-18):start+len(needle)+28].replace('\n',' ')
                results.insert('','end',iid=str(i),values=(self.values(i)[0],count,sample))
            status()
        old.trace_add('write',search)
        new.trace_add('write',status)
        results.bind('<<TreeviewSelect>>',status)
        status()
        dialog.grab_set()
        inputs[0].focus_set()

    def revert(self):
        if self.index is None or self.busy:return
        row=self.rows[self.index]
        if not row.changed:return
        self.text.edit_separator()
        self.text.replace('1.0','end',row.original)
        self.edit()
        if self.only.get():self.list_rows()

    def close(self):
        if self.busy:
            self.cancel.set()
            self.status.config(text='Stopping after the current step...')
            return
        self.edit()
        saved=self.flush_draft()
        if any(r.changed for r in self.rows):
            if saved:
                choice=messagebox.askyesnocancel('Keep a draft?',
                    'Keep these script changes on this device for up to seven days?\n\n'
                    'Yes keeps the draft. No discards it. Cancel returns to editing. No videos will be updated.',parent=self.w)
                if choice is None:return
                if not choice and not self.flush_draft(clear=True):
                    messagebox.showerror('Draft unavailable','Could not remove the local draft.',parent=self.w)
                    return
            elif not messagebox.askyesno('Discard changes?',
                'The latest draft could not be saved. Close and lose these edits?',parent=self.w):return
        self.w.destroy()

    def save(self):
        if self.busy:return
        self.edit()
        if str(self.go['state'])=='disabled':return
        affected=[str(r.number) for r in self.rows if r.changed and len(r.reading())<len(r.cues)]
        if affected and not messagebox.askokcancel('Review reading settings',
                'These slides have edited captions with custom pronunciation, pauses or emphasis.\n\n'
                +', '.join(affected)+'\n\nUse the default reading for those captions?',parent=self.w):return
        self.flush_draft()
        self.cancel.clear()
        self.busy=True
        self.go.config(state='disabled')
        self.compare_btn.config(state='disabled')
        self.back.config(text='Stop')
        self.filter.config(state='disabled')
        self.bar['value']=0
        self.bar.pack(side='bottom',fill='x',after=self.go.master)
        self.status.config(text='Preparing updates...')
        self.refresh()
        def work():
            try:
                send(self.session,self.rows,lambda msg,pct:self.events.put(('progress',msg,pct)),self.cancel)
            except studio.runner12.Cancelled:self.events.put(('stop','Stopped. Retry to reuse verified clips. Your edits are still here.',0))
            except Exception as exc:self.events.put(('error',str(exc),0))
            else:self.events.put(('done','',100))
        threading.Thread(target=work,daemon=False).start()
        self.w.after(80,self.pump)

    def pump(self):
        while not self.events.empty():
            kind,message,value=self.events.get()
            if kind=='done':
                self.flush_draft(sent=True)
                self.w.destroy()
                return
            if kind=='progress':
                if not self.cancel.is_set():self.status.config(text=message)
                self.bar['value']=value
                continue
            self.busy=False
            self.bar.pack_forget()
            self.back.config(text='Close')
            self.filter.config(state='normal')
            self.refresh()
            if kind=='error':messagebox.showerror('Could not update videos',message,parent=self.w)
            else:self.status.config(text=message)
            return
        self.w.after(80,self.pump)
