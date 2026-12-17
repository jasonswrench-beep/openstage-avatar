# SPDX-License-Identifier: Apache-2.0
"""Review the slide breaks, then export one editable project per clip."""
from datetime import datetime
from pathlib import Path
import threading
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import clips46 as clips
import studio20 as studio
import workspace41 as ui

class Split:
    def __init__(self,app,linked=False,scroll=False):
        self.scroll=scroll
        self.linked=linked
        title="OpenScroll course" if scroll else "Send to slides" if linked else "Split into clips"
        self.app=app
        self.job=app.current_job()
        self.win=w=tk.Toplevel(app.w)
        w.transient(app.w)
        w.title(title)
        w.configure(bg=ui.WHITE)
        w.minsize(610,460)
        w.geometry('800x550' if linked else '720x540')
        w.bind('<Escape>',lambda e:w.destroy())
        banner=tk.Frame(w,bg=ui.SHELL,padx=18,pady=12)
        banner.pack(fill='x')
        app.label(banner,title,15,True,ui.WHITE).pack(side='left')
        app.label(banner,'OpenStage Author' if linked else 'Separate export',10,True,ui.MINT).pack(side='right')
        body=tk.Frame(w,bg=ui.WHITE,padx=18,pady=14)
        body.pack(fill='both',expand=True)
        app.label(body,'Create a new course with one MP4 per lesson, timed captions and a transcript. Each video includes its background.' if scroll else 'Place one editable video per slide, starting on the selected slide. Undo in Author removes the whole group.' if linked else 'Each clip gets its own editable project. Your current script and slide stay unchanged.',
                  10,False,ui.MUTED,justify='left',wraplength=562).pack(anchor='w',pady=(0,10))
        options=tk.Frame(body,bg=ui.WHITE)
        options.pack(fill='x')
        self.mode=tk.StringVar(w,'At blank lines' if linked or scroll else 'About 1 minute')
        self.size=tk.StringVar(w,clips.SIZES[0])
        self.side=tk.StringVar(w,clips.SIDES[0])
        self.format=tk.StringVar(w,'MP4 and editable projects' if scroll else 'Editable projects only')
        self.course=tk.StringVar(w,'')
        fields=[('Split at',self.mode,clips.MODES)]
        if scroll:fields.append(('Course title',self.course,None))
        elif linked:fields.extend([('Size',self.size,clips.placement_sizes(app.author_session)),('Position',self.side,clips.SIDES)])
        else:fields.append(('Save as',self.format,clips.OUTPUTS))
        for col,(title,var,values) in enumerate(fields):
            options.columnconfigure(col,weight=1 if col==0 else 2)
            pad=(0,12) if col<len(fields)-1 else (0,0)
            app.label(options,title,10,True,ui.TEXT).grid(row=0,column=col,sticky='w',padx=pad)
            if values is None:
                course_entry=ttk.Entry(options,textvariable=var,font=(ui.FONT,11))
                course_entry.grid(row=1,column=col,sticky='ew',padx=pad,pady=(4,7))
                continue
            ttk.Combobox(options,textvariable=var,values=list(values),state='readonly',font=(ui.FONT,11),
                         width=17 if col==0 else (11 if linked else 30)).grid(row=1,column=col,sticky='ew',padx=pad,pady=(4,7))
        self.tip=app.label(body,'',10,False,ui.MUTED,wraplength=555,justify='left')
        self.tip.pack(anchor='w',pady=(0,10))
        actions=tk.Frame(body,bg=ui.WHITE)
        actions.pack(side='bottom',fill='x',pady=(10,0))
        self.go=ui.btn(app,actions,'Send to Author' if linked else 'Choose folder...',self.save,'save' if linked else 'folder-open','accent')
        self.go.pack(side='right')
        ui.btn(app,actions,'Cancel',w.destroy).pack(side='right',padx=8)
        if linked:
            ui.btn(app,actions,'Read clip',self.read_clip).pack(side='right',padx=4)
        self.total=app.label(actions,'',10,True,ui.TEAL)
        self.total.pack(side='left')
        self.note=app.label(body,'',10,False,ui.MUTED,wraplength=565,justify='left')
        self.note.pack(side='bottom',fill='x',anchor='w',pady=(10,0))
        frame=ttk.Frame(body)
        frame.pack(fill='both',expand=True)
        tree=self.tree=ttk.Treeview(frame,columns=('number','lines','time','title'),show='headings',selectmode='browse',height=6)
        for key,title,width in [('number','Author slide' if linked else 'Clip',188 if linked else 55),('lines','Captions',90),('time','Estimate',83),('title','Starts with',170 if linked else 260)]:
            tree.heading(key,text=title,anchor='w')
            tree.column(key,width=width,minwidth=40,stretch=key=='title')
        if scroll:
            tree.heading('number',text='Lesson')
            tree.column('number',width=75)
        bar=ttk.Scrollbar(frame,orient='vertical',command=tree.yview)
        tree.configure(yscrollcommand=bar.set)
        bar.pack(side='right',fill='y')
        tree.pack(fill='both',expand=True)
        self.tree.tag_configure('blocked',foreground='#963F08')
        if linked:
            tree.bind('<Double-Button-1>',self.read_clip)
            tree.bind('<Return>',self.read_clip)
        self.mode.trace_add('write',self.review)
        self.format.trace_add('write',self.review)
        if scroll:self.course.trace_add('write',self.review)
        self.review()
        w.grab_set()
        (course_entry if scroll else tree).focus_set()

    def read_clip(self,event=None):
        index=self.tree.focus()
        if not index:return
        i=self.tree.index(index)
        row=self.app.slide_targets[i] if i<len(self.app.slide_targets) else None
        title=f"Slide {row['number']}   {row['title']}" if row else 'No slide available'
        dialog=tk.Toplevel(self.win)
        dialog.transient(self.win)
        dialog.title(f'Clip {i+1}')
        dialog.geometry('540x370')
        dialog.configure(bg=ui.WHITE,padx=16,pady=16)
        def close():
            dialog.destroy()
            self.win.grab_set()
            self.tree.focus_set()
        dialog.protocol('WM_DELETE_WINDOW',close)
        dialog.bind('<Escape>',lambda e:close())
        ui.btn(self.app,dialog,'Back to slides',close,kind='accent').pack(side='bottom',anchor='e',pady=(12,0))
        text=tk.Text(dialog,font=(ui.FONT,11),wrap='word',padx=12,pady=12,relief='flat',spacing3=7,
                     fg=ui.TEXT,bg=ui.PAGE)
        scroll=ttk.Scrollbar(dialog,command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y')
        text.pack(fill='both',expand=True)
        text.tag_configure('heading',font=(ui.FONT,12,'bold'),foreground=ui.TEAL)
        text.insert('end',title+'\n','heading')
        text.insert('end',self.groups[i].job.script())
        text.configure(state='disabled')
        dialog.grab_set()
        text.focus_set()

    def review(self,*_):
        self.tree.delete(*self.tree.get_children())
        groups=self.groups=clips.plan(self.job,self.mode.get())
        kind=clips.OUTPUTS[self.format.get()]
        seconds=0
        for i,part in enumerate(groups,1):
            seconds+=part.seconds
            text=part.job.script().splitlines()[0]
            span=f'{part.first}-{part.last}' if part.first!=part.last else str(part.first)
            target=i
            blocked=False
            if self.linked:
                row=self.app.slide_targets[i-1] if i<=len(self.app.slide_targets) else None
                blocked=not row or row['occupied']
                target='No slide' if not row else str(row['number'])+'   '+('Has avatar' if blocked else row['title'])
            self.tree.insert('','end',tags=('blocked',) if blocked else (),values=(target,span,f'{part.seconds//60}:{part.seconds%60:02d}',
                                               text[:45]+('...' if len(text)>45 else '')))
        if self.linked:
            first=self.tree.get_children()[0]
            self.tree.focus(first)
            self.tree.selection_set(first)
        self.total.config(text=f'{len(groups)} clip'+('s' if len(groups)!=1 else '')+f'   /   About {seconds//60}:{seconds%60:02d}')
        self.tip.config(text={'At blank lines':'Leave an empty line in your script wherever a new slide should start.',
                              'Every caption':'Each nonempty line becomes one clip.'}.get(self.mode.get(),
                              'Time targets are approximate. Blank lines always start new clips. Each caption stays intact.'))
        note=('These files are private. Render the projects before sharing with learners.' if kind=='project'
              else 'Send only Share with learners. Keep private contains scripts, recordings and any included photo.')
        enabled=True
        if any(c.seconds>300 for c in groups):note='One clip may exceed five minutes. Shorten its captions or add a blank line before rendering.'
        if kind=='webm':
            import transparent43
            try:transparent43.check_green(self.job.presenter)
            except (ValueError,OSError,KeyError):
                note='Choose a stock presenter, a full transparent portrait or a green-screen photo for WebM.'
                enabled=False
        if self.linked:
            issue=clips.conflict(self.app.slide_targets,len(groups))
            enabled=not issue
            fmt='Transparent WebM' if clips.author_format(self.job,self.app.author_session)=='webm' else 'MP4 with background'
            note=issue or (note if any(c.seconds>300 for c in groups) else fmt+' with captions and a transcript. You can resize or edit each video in Author.')
        if self.scroll:
            import scroll56
            self.tip.config(text='Leave a blank line to start a new lesson. The first caption becomes its title in OpenScroll.')
            if not any(c.seconds>300 for c in groups):
                note='Import Course.openscroll as a new course. Keep the Editable folder private.'
            try:scroll56.check(self.course.get(),groups)
            except ValueError as exc:
                note=str(exc)
                enabled=False
        if enabled and len(groups)>1 and (self.linked or kind!='project') and not self.scroll:
            note+=' If you stop, retry with the same settings to reuse verified renders.'
        self.note.config(text=note,fg=ui.MUTED if enabled else '#8B5918')
        self.go.config(state='normal' if enabled else 'disabled')

    def save(self):
        app=self.app
        if str(self.go['state'])=='disabled':return
        size,side=self.size.get(),self.side.get()
        history=app.recovery_dir/'Returns' if self.linked and app.recovery_enabled.get() else None
        if not self.linked:
            import preferences57
            base=filedialog.askdirectory(title='Choose where to save the OpenScroll course' if self.scroll else 'Choose where to create the new clips folder',parent=self.win,mustexist=True,
                                         initialdir=preferences57.export_directory(app.dir))
            if not base:return
            import workspace77
            def confirm(path):
                return messagebox.askyesno('Interrupted Avatar export',
                    f'Delete this unfinished export and everything inside it? It may contain private scripts, recordings or projects.\n\n{path}',
                    parent=self.win,default='no')
            try:complete=workspace77.sweep(Path(base),workspace77.EXPORT,confirm)
            except (OSError,ValueError):complete=False
            if not complete:
                messagebox.showwarning('Interrupted Avatar export',
                    'Some temporary files could not be checked or removed. Review the selected folder.',parent=self.win)
            prefix='OpenScroll course' if self.scroll else 'Avatar clips'
            destination=Path(base)/datetime.now().strftime(prefix+' %Y-%m-%d %H-%M-%S-%f')
        course=self.course.get()
        mode=self.mode.get()
        kind=clips.OUTPUTS[self.format.get()]
        alt=app.description.get() if app.description is not None else app.saved_description
        self.win.destroy()
        app.cancel.clear()
        app.bar['value']=0
        app.set_busy(True)
        app.status.set('Preparing clips')
        def notify(msg,n):app.events.put(('progress',msg,n))
        def work():
            try:
                if self.linked:
                    warning=clips.send(self.job,mode,app.author_session,app.slide_targets,size,side,notify,app.cancel,alt,history)
                    app.events.put(('returned',warning,None))
                    return
                if self.scroll:
                    import scroll56
                    scroll56.export(self.job,mode,course,destination,notify,app.cancel,alt)
                else:
                    clips.export(self.job,mode,kind,destination,notify,app.cancel,alt)
            except studio.runner12.Cancelled:app.events.put(('cancelled',None,None))
            except Exception as exc:app.events.put(('error',str(exc),None))
            else:app.events.put(('done',destination,False))
        threading.Thread(target=work,daemon=False).start()

def show(app,linked=False,scroll=False):
    if app.busy or app.imported:return
    if not app.current_job().script():
        app.status.set('Add some narration before splitting the script.')
        app.text.focus_set()
        return
    if app.presenter.get() not in studio.PRESENTERS:
        messagebox.showinfo('Choose a presenter','Choose a presenter before splitting the script.',parent=app.w)
        return
    return Split(app,linked,scroll)

