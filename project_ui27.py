# SPDX-License-Identifier: Apache-2.0
"""Project commands shared by the desktop frame and lesson card window."""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog,messagebox
from copy import deepcopy
import difflib
import time
from datetime import datetime
from uuid import uuid4
import runner12
import lessons26
import projects27
import suite57 as suite
import studio20 as studio

TYPES=[('OpenStage Avatar project','*.osavatar')]

def realign(old,new,deck):
    """Keep chapter anchors on surviving lines, preserving their order."""
    if not deck or len(new)<len(deck['cards']):return None
    if old==new:return deck
    result=deepcopy(deck)
    result.pop('caption_hash',None)
    matches=difflib.SequenceMatcher(None,old,new,autojunk=False).get_matching_blocks()
    anchors={a+t+1:b+t+1 for a,b,n in matches for t in range(n)}
    previous=0
    for i,card in enumerate(result['cards']):
        start=card['line']
        target=anchors.get(start,start)
        upper=len(new)-len(result['cards'])+i+1
        card['line']=1 if not i else max(previous+1,min(upper,target))
        previous=card['line']
    return result

class ProjectCommands:
    def setup_projects(self,header):
        self.project_file=None
        self.project_revision=None
        self.recording=None
        self.anchor_lines=[]
        self.previous_anchor=[]
        self.previous_recording=None
        self.recovery_dir=studio.CACHE/'recovery'
        self.recovery_file=None
        self.recovery_revision=None
        self.recovery_timer=None
        self.recovery_start=None
        self.recovery_enabled=tk.BooleanVar(master=self.w,value=not (self.recovery_dir/'author-recovery-off').exists())
        self.project_button=tk.Menubutton(self.menu_row,text='Project',
            font=('Segoe UI',10,'bold'),bg=suite.HOVER,fg='white',activebackground=suite.ON_SHELL,
            activeforeground=suite.SHELL,cursor='hand2',relief='flat',indicatoron=True,padx=10,pady=5)
        self.project_menu=tk.Menu(self.project_button,tearoff=False)
        self.project_button.configure(menu=self.project_menu)
        self.project_button.pack(side='left',padx=(25,12))
        self.controls.append(self.project_button)
        for label,cmd,keys,acc in [
            ('New project',self.new_project,'<Control-n>','Ctrl+N'),
            ('Open project…',self.open_project,'<Control-o>','Ctrl+O'),
            ('Save project',self.save_project,'<Control-s>','Ctrl+S'),
            ('Save project as…',lambda:self.save_project(True),'<Control-Shift-S>','Ctrl+Shift+S')]:
            self.project_menu.add_command(label=label,command=cmd,accelerator=acc)
            self.w.bind(keys,lambda e,fn=cmd:self.project_shortcut(fn))
        self.project_menu.add_separator()
        self.project_menu.add_command(label='Recover draft…',command=self.recover_project)
        self.project_menu.add_checkbutton(label='Keep a local recovery copy',variable=self.recovery_enabled,
                                          command=self.recovery_setting)
        import check34,photos38
        self.project_menu.add_separator()
        self.project_menu.add_command(label='My photos...',command=lambda:photos38.manage(self))
        self.project_menu.add_command(label='System check…',command=lambda:check34.show(self))
        self.project_label=self.label(header,'Untitled',10,False,suite.QUIET)
        self.project_label.pack(fill='x',anchor='w')
        self.project_label.configure(anchor='w')
        self.project_label.bind('<Configure>',self.fit_project_heading)
        self.saved_state=self.project_state()
        for var in (self.presenter,self.voice,self.speed,self.mode,self.include_portrait):
            var.trace_add('write',self.update_project)
        self.update_project()
        if any(self.recovery_dir.glob('Draft_*.osavatar')):
            self.status.set('Local drafts available in Project')

    def recovery_setting(self):
        import recovery66
        try:recovery66.setting(self)
        except (ValueError,OSError):
            self.status.set('Could not update all recovery files. Check your data folder.')

    def project_shortcut(self,fn):
        if not self.busy:fn()
        return 'break'

    def current_job(self):
        import speech45
        text=self.text.get('1.0','end-1c')
        cues=speech45.collect(text,self.reading) if not self.imported else ()
        return studio.Job(text,self.presenter.get(),self.voice.get(),
                          self.mode.get(),float(self.speed.get()),self.imported,self.recording,self.include_portrait.get(),cues)

    def current_cards(self,lines):
        key=lessons26.signature(lines)
        if key in self.lesson_drafts:return self.lesson_drafts[key]
        prev=self.lesson_drafts.get(lessons26.signature(self.anchor_lines))
        return realign(self.anchor_lines,lines,prev)

    def store_cards(self,lines,deck):
        self.anchor_lines=lines.copy()
        self.lesson_drafts[lessons26.signature(lines)]=deepcopy(deck)
        self.update_project()

    def project_state(self):
        job=self.current_job()
        lines=lessons26.lines(job.text)
        # Avoid re-aligning the entire deck on every keystroke.
        deck=self.lesson_drafts.get(lessons26.signature(lines))
        state=projects27.settings(job,deck)
        if self.description is not None:state["alt"]=self.description.get()
        return state

    def update_project(self,*_):
        if not hasattr(self,'saved_state'):return
        changed=self.project_state()!=self.saved_state
        title=self.project_file.stem if self.project_file else ('Author slide' if getattr(self,'author_session',None) else 'Untitled')
        import workspace41
        short=title if len(title)<=26 else title[:23]+'...'
        state='Unsaved' if changed else ('Saved' if self.project_file else '')
        self.project_heading=(short,state)
        self.fit_project_heading()
        self.w.title(('* ' if changed else '')+title+'   /   OpenStage Avatar   /   Preview '+str(workspace41.VERSION))
        if not changed or not self.recovery_enabled.get():
            self.clear_checkpoint()
        else:
            if self.recovery_timer is not None:self.w.after_cancel(self.recovery_timer)
            if self.recovery_start is None:self.recovery_start=time.monotonic()
            delay=max(1,min(5000,int(1000*(30-time.monotonic()+self.recovery_start))))
            self.recovery_timer=self.w.after(delay,self.checkpoint)

    def fit_project_heading(self,*_):
        if not hasattr(self,'project_heading'):return
        title,state=self.project_heading
        space=self.project_label.winfo_width()-8
        suffix='  /  '+state if state else ''
        if space>0:
            def width(label):return self.w.tk.call('font','measure',self.project_label['font'],label)
            if width(title+suffix)>space:
                while title and width(title+'...'+suffix)>space:title=title[:-1]
                if title:title+='...'
                else:title,suffix=state,''
        self.project_label.config(text=title+suffix)

    def cancel_checkpoint(self):
        if self.recovery_timer is not None:
            self.w.after_cancel(self.recovery_timer)
            self.recovery_timer=None
        self.recovery_start=None

    def clear_checkpoint(self):
        self.cancel_checkpoint()
        if self.recovery_file is not None:
            # Only remove this window's own unchanged temporary snapshot.
            try:
                if runner12.digest(self.recovery_file)==self.recovery_revision:
                    self.recovery_file.unlink()
            except OSError:pass
            self.recovery_file=self.recovery_revision=None

    def checkpoint(self):
        self.cancel_checkpoint()
        if not self.recovery_enabled.get() or self.project_state()==self.saved_state:return
        if self.w.state()=='withdrawn':return
        self.save_checkpoint()

    def video_description(self):
        return self.description.get() if self.description is not None else self.saved_description

    def save_checkpoint(self):
        job=self.current_job()
        if not job.presenter:return
        lines=lessons26.lines(job.text)
        deck=self.current_cards(lines)
        if deck is None and self.lesson_drafts.get(lessons26.signature(self.anchor_lines)):
            self.status.set('Review cards after removing lines')
            return
        target=self.recovery_file or self.recovery_dir/('Draft_'+datetime.now().strftime('%Y%m%d_%H%M%S_')+uuid4().hex[:10]+'.osavatar')
        try:
            import recovery66
            recovery66.folder(self.recovery_dir)
            if (self.recovery_dir/'author-recovery-off').exists():return
            revision=projects27.save(target,job,deck,self.recovery_revision,description=self.video_description(),protected=True)
        except Exception:
            self.status.set('Recovery copy failed. Save project manually.')
            return
        self.recovery_file,self.recovery_revision=target,revision

    def read_document(self,path):
        doc=projects27.open_project(Path(path))
        if self.author_session and (doc.job.imported or doc.deck is not None):
            raise ValueError('Open this recording or lesson in standalone Avatar. Author accepts a scripted talking avatar.')
        return doc

    def recover_project(self):
        if self.busy:return
        if not any(self.recovery_dir.glob('Draft_*.osavatar')):
            messagebox.showinfo('Recover draft','No recovery drafts are available.',parent=self.w)
            return
        selected=filedialog.askopenfilename(parent=self.w,title='Recover a draft as a new project',
                                             initialdir=self.recovery_dir,filetypes=TYPES)
        if not selected:return
        try:doc=self.read_document(selected)
        except Exception as exc:
            messagebox.showerror('Could not recover project',str(exc),parent=self.w)
            return
        if not self.can_leave():return
        self.apply_project(doc.job,doc.deck,None,None,doc.presenter_ok,doc.description)
        self.saved_state=None
        self.update_project()
        self.status.set(('Draft restored. Choose Save to Author.' if self.author_session else 'Recovered draft. Save as a new project.')
                        if doc.presenter_ok else 'Choose a presenter for this draft')

    def save_project(self,as_copy=False,parent=None):
        if self.busy:return False
        parent=parent or self.w
        target=None if as_copy else self.project_file
        job=self.current_job()
        lines=lessons26.lines(job.text)
        deck=self.current_cards(lines)
        if deck is None and self.anchor_lines and self.lesson_drafts.get(lessons26.signature(self.anchor_lines)):
            if not messagebox.askokcancel('Fewer narration lines',
                    'There are fewer narration lines than cards. Save this version without the earlier cards? Cancel to restore the lines or edit cards first.',parent=parent):
                return False
        if target is None:
            filename=filedialog.asksaveasfilename(parent=parent,title='Save an OpenStage Avatar project',
                initialfile='Lesson.osavatar',filetypes=TYPES,defaultextension=projects27.EXT,confirmoverwrite=False)
            if not filename:return False
            target=Path(filename)
            revision=None
        else:revision=self.project_revision
        try:
            revision=projects27.save(target,job,deck,revision,description=self.video_description())
        except Exception as exc:
            messagebox.showerror('Could not save project',str(exc),parent=parent)
            return False
        self.project_file,self.project_revision=target,revision
        self.store_cards(lines,deck)
        self.saved_state=self.project_state()
        self.update_project()
        self.status.set('Project saved')
        return True

    def can_leave(self):
        if self.saved_state==self.project_state():return True
        prompt=('Save a separate copy before replacing these edits? This leaves the slide unchanged.'
                if self.author_session else 'Save changes before leaving this project?')
        choice=messagebox.askyesnocancel('Unsaved project',prompt,parent=self.w)
        return choice is False or (choice is True and self.save_project())

    def new_project(self,sample=False):
        if self.busy or not self.can_leave():return
        if self.author_session:
            job=studio.Job('',presenter=self.presenter.get())
            note=''
        else:
            import preferences57
            prefs,note=preferences57.load()
            job=prefs.job(sample)
        self.apply_project(job,None,None,None,True)
        self.status.set(note or ('Sample script loaded. Choose Preview first line to try it.' if sample else 'New project'))
        self.text.focus_set()

    def open_project(self,selected=None):
        if self.busy:return
        f=selected or filedialog.askopenfilename(parent=self.w,title='Open project',filetypes=TYPES)
        if not f:return
        if Path(f).suffix.lower()!=projects27.EXT:
            messagebox.showerror('Cannot open project','Choose an .osavatar file.',parent=self.w)
            return
        if not self.can_leave():return
        try:doc=self.read_document(f)
        except Exception as exc:
            messagebox.showerror('Cannot open project',str(exc),parent=self.w)
            return
        if self.author_session:
            # Import into the current slide without ever overwriting the file we picked.
            self.apply_project(doc.job,None,None,None,doc.presenter_ok,doc.description)
            self.saved_state=None
            self.update_project()
        else:
            self.apply_project(doc.job,doc.deck,Path(f),doc.revision,doc.presenter_ok,doc.description)
        if not doc.presenter_ok:
            self.status.set('Choose a presenter')
            messagebox.showwarning('Presenter unavailable',
                f'The saved portrait for {doc.job.presenter} is missing or changed. Select a presenter before exporting.',parent=self.w)
        else:self.status.set('Loaded a copy. Choose Save to Author.' if self.author_session else 'Project opened')

    def apply_project(self,job,deck,path,revision,available,description=None):
        self.clear_checkpoint()
        self.saved_description=description
        if self.description is not None:self.description.set(description or '')
        self.project_file,self.project_revision=path,revision
        self.lesson_drafts.clear()
        self.previous_anchor=[]
        self.previous_recording=None
        import speech45
        self.reading=speech45.restore(job.text,job.cues)
        self.recording=job.recording
        self.imported=job.imported
        self.draft=job.text if self.imported else ''
        self.text.config(state='normal')
        self.text.replace('1.0','end',job.text)
        self.text.edit_reset()
        self.author.config(text='Edit as script' if self.imported else 'Author audio')
        self.hint.config(text='Saved recording and captions are locked. Edit as script to use a local voice.' if self.imported else self.default_hint)
        self.choices.config(values=list(studio.PRESENTERS))
        self.presenter.set(job.presenter if available else '')
        self.include_portrait.set(job.include_portrait and available)
        self.voice.set(job.voice)
        self.mode.set(job.style)
        self.speed.set(f'{job.speed:.2f}')
        self.store_cards(lessons26.lines(job.text),deck)
        self.last=None
        self.bar['value']=0
        self.cancel.clear()
        self.set_busy(False)
        self.saved_state=projects27.settings(job,deck)
        if self.description is not None:self.saved_state["alt"]=self.description.get()
        self.update_project()
        self.update_count()
