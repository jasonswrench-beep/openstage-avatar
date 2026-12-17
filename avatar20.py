# SPDX-License-Identifier: Apache-2.0
"""OpenStage Avatar desktop preview for Windows."""
import os,queue,threading,tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
from datetime import datetime
from PIL import Image,ImageTk,ImageOps
import studio20 as studio
from project_ui27 import ProjectCommands

import workspace41 as ui
from workspace41 import SHELL as NAVY,WHITE,PAGE,MINT,TEAL as ACCENT,MUTED,FONT
def portrait(name,*,full=False):
    actor,profile=studio.PRESENTERS[name]
    import stage44
    path=stage44.find(profile)
    if path:
        im=stage44.preview(path)
        return im if full else ImageOps.contain(im,(262,325),method=Image.Resampling.LANCZOS)
    skin=profile/'skin.rgb' if profile else Path(studio.runner12.ACTORS[actor][0])
    im=Image.frombytes('RGB',(1200,1490),skin.read_bytes())
    if profile:
        import json
        w,h,x,y=json.loads((profile/'fit.json').read_text())['crop']
        im=im.crop((x,y,x+w,y+h))
    return im if full else ImageOps.fit(im,(262,325),method=Image.Resampling.LANCZOS)

class Window(ProjectCommands):
    def __init__(self,w):
        self.w=w
        self.author_session=None
        self.description=None
        self.saved_description=None
        w.title('OpenStage Avatar')
        w.configure(bg=PAGE)
        w.geometry(f'{min(1160,w.winfo_screenwidth()-52)}x{min(780,w.winfo_screenheight()-92)}')
        w.minsize(900,620)
        self.events=queue.Queue()
        self.cancel=threading.Event()
        self.busy=False
        self.last=None
        self.closing=False
        self.controls=[]
        self.imported=None
        self.reading={}
        self.draft=''
        self.lesson_drafts={}
        w.protocol('WM_DELETE_WINDOW',self.close)
        self.dir=studio.runtime34.DATA/'Exports'
        self.presenter=tk.StringVar(w,value=studio.FIRST_HEAD)
        self.mode=tk.StringVar(w,value='Expressive')
        self.voice=tk.StringVar(w,value='Heart')
        self.speed=tk.StringVar(w,value='0.95')
        self.status=tk.StringVar(w,value='Sample script loaded')
        self.count=tk.StringVar(w)
        ui.shell(self)
        self.timer=w.after(125,self.pump)
        w.bind('<Destroy>',self.cleanup,add='+')

    def cleanup(self,event):
        if event.widget is self.w and self.timer is not None:
            self.w.after_cancel(self.timer)
            self.timer=None
        if event.widget is self.w:self.cancel_checkpoint()

    def label(self,parent,text,size,bold=False,color=NAVY,**kw):
        return tk.Label(parent,text=text,font=(FONT,size,'bold' if bold else 'normal'),bg=parent['bg'],fg=color,**kw)

    def button(self,parent,text,cmd,bg,fg):
        return tk.Button(parent,text=text,command=cmd,bg=bg,fg=fg,activebackground=MINT,activeforeground=NAVY,
                         font=(FONT,10,'bold'),padx=12,pady=7,relief='flat',cursor='hand2',borderwidth=0)

    def combo(self,parent,var,items):
        widget=ttk.Combobox(parent,values=list(items),textvariable=var,width=12,font=(FONT,11),state='readonly')
        self.controls.append(widget)
        return widget

    def refresh(self,*_):
        import portable33
        if getattr(self,'_last_face',None)!=self.presenter.get():
            self.include_portrait.set(False)
            self._last_face=self.presenter.get()
        if hasattr(self,'presenter_menu'):self.presenter_menu.entryconfigure(2,state='normal' if portable33.eligible(self.presenter.get()) else 'disabled')
        if portable33.eligible(self.presenter.get()):self.portable.pack(side='bottom',fill='x',before=self.add,pady=(3,0))
        else:self.portable.pack_forget()
        try:
            self.portrait_source=portrait(self.presenter.get(),full=True)
            self.portrait_size=None
            ui.draw_portrait(self)
        except (OSError,ValueError,KeyError):
            self.portrait_source=None
            self.image.config(image='',text='Choose or add a presenter',width=1,height=1)

    def browse_presenters(self):
        if self.busy:return
        from gallery29 import browse
        browse(self,portrait)

    def reframe(self):
        if self.busy:return
        import framing42
        from portrait_editor24 import Editor
        try:source=framing42.reopen(self.presenter.get())
        except (ValueError,OSError,KeyError) as exc:
            messagebox.showerror('Cannot reopen portrait',str(exc),parent=self.w)
            return
        editor=Editor(self,source.texture,source.info['points'],fitted=source)
        self.finish_portrait(editor)

    def add_portrait(self,stock=False):
        if self.busy:return
        options={'initialdir':studio.stock29.ROOT/'Incoming'} if stock else {}
        source=filedialog.askopenfilename(title='Choose a stock candidate' if stock else 'Choose a front-facing portrait with relaxed, closed lips',
            filetypes=[('Portrait','*.png *.jpg *.jpeg *.webp')],parent=self.w,**options)
        if not source:return
        from portrait_editor24 import Editor
        try:
            self.w.config(cursor='watch')
            self.w.update_idletasks()
            if stock:
                signature=studio.stock29.digest(Path(source).read_bytes())
                for name,(_,folder) in studio.PRESENTERS.items():
                    if not folder or folder.parent not in (studio.stock29.ROOT/'Review',studio.stock29.ROOT/'Catalog'):continue
                    record=studio.stock29.ROOT/'Review'/folder.name/'review.json'
                    if record.is_file() and studio.stock29.read(record)['sha256']==signature:
                        self.presenter.set(name)
                        self.status.set('Already in stock' if folder.parent.name=='Catalog' else 'Already in review')
                        return
            im=studio.portraits24.load_photo(Path(source))
            marks=studio.portraits24.suggest(im)
        except Exception as exc:
            messagebox.showerror('Cannot open portrait',str(exc),parent=self.w)
            return
        finally:self.w.config(cursor='')
        editor=Editor(self,im,marks,stock_source=(Path(source),signature)) if stock else Editor(self,im,marks)
        self.finish_portrait(editor,stock)

    def finish_portrait(self,editor,stock=False):
        self.w.wait_window(editor.win)
        if editor.result:
            name,folder=editor.result
            if stock:name=studio.stock29.register(studio.PRESENTERS,name,('man',folder))
            else:studio.PRESENTERS[name]=('man',folder)
            self.choices.config(values=list(studio.PRESENTERS))
            self.presenter.set(name)
            self.status.set('Saved to stock review' if stock else 'Portrait saved locally')

    def update_count(self,*_):
        ui.update_count(self)
        self.text.edit_modified(False)
        self.update_project()

    def replace(self,text):
        current=self.text.get('1.0','end-1c').strip()
        if current and current!=studio.SAMPLE and current!=text and not messagebox.askyesno('Replace narration','Replace the current script?'):
            return
        self.anchor_lines=[]
        self.reading.clear()
        self.text.replace('1.0','end',text)

    def open_text(self):
        f=filedialog.askopenfilename(filetypes=[('Text','*.txt'),('All files','*.*')])
        if f:
            try:self.replace(Path(f).read_text(encoding='utf-8-sig'))
            except (OSError,UnicodeError) as e:messagebox.showerror('Cannot open text',str(e))

    def save_text(self):
        if self.busy:return
        text=self.text.get('1.0','end-1c')
        if not text.strip():
            messagebox.showinfo('No script','Add a line of narration first.')
            return
        path=filedialog.asksaveasfilename(parent=self.w,title='Save a copy of the narration',
                defaultextension='.txt',initialfile='Narration.txt',
                filetypes=[('Text','*.txt')],confirmoverwrite=False)
        if not path:return
        try:
            with Path(path).open('x',encoding='utf8') as stream:stream.write(text)
        except FileExistsError:
            messagebox.showerror('Choose a new name','An existing file already uses that name.')
            return
        except OSError as e:
            messagebox.showerror('Cannot save text',str(e))
            return
        self.status.set('Narration text saved')

    def load_author(self):
        if self.imported is not None:
            self.imported=None
            if self.recording is not None and self.recording.author:
                self.recording=None
            else:
                self.recording=self.previous_recording
                self.anchor_lines=self.previous_anchor
            self.set_busy(False)
            self.text.replace('1.0','end',self.draft)
            self.author.config(text='Author audio')
            self.hint.config(text=self.default_hint)
            self.status.set('Your script is restored')
            self.update_project()
            return
        path=filedialog.askopenfilename(title='Open Author narration with a matching timing file',
                                        filetypes=[('Author audio','*.wav *.json')])
        if not path:return
        import author21
        try:folder,meta=author21.prepare(Path(path),studio.CACHE)
        except Exception as e:
            messagebox.showerror('Cannot open Author narration',str(e))
            return
        self.draft=self.text.get('1.0','end-1c')
        self.previous_anchor=self.anchor_lines
        self.previous_recording=self.recording
        self.anchor_lines=[]
        self.recording=None
        self.text.replace('1.0','end','\n'.join(c['text'] for c in meta['captions']))
        self.imported=Path(path)
        self.author.config(text='Back to script')
        self.hint.config(text='Original voice and captions are locked. Choose a presenter and delivery, then export the full recording.')
        self.status.set(f"Author audio  •  {meta['duration']:.1f} seconds")
        self.set_busy(False)
        self.update_project()

    def set_busy(self,busy):
        self.busy=busy
        for c in self.controls:
            c.config(state='disabled' if busy else ('readonly' if isinstance(c,ttk.Combobox) else 'normal'))
        for c in (self.make,self.preview,self.text):c.config(state='disabled' if busy else 'normal')
        self.stop.config(state='normal' if busy else 'disabled')
        self.play.config(state='normal' if self.last else 'disabled',
                         text='Open folder' if self.last and self.last.is_dir() else 'Show ZIP' if self.last and self.last.suffix.lower()=='.zip' else 'Play last')
        if self.imported:
            for c in [self.text,self.preview,*self.voice_options,*self.script_buttons]:
                c.config(state='disabled')

        ui.sync(self)

    def edit_lesson(self):
        if self.busy:return
        import lessons26
        from lesson_editor26 import Editor
        lines=lessons26.lines(self.text.get('1.0','end-1c'))
        if not lines:
            messagebox.showinfo('No script','Add a line of narration first.')
            return
        try:image=portrait(self.presenter.get())
        except (ValueError,OSError,KeyError):
            messagebox.showerror('Presenter unavailable','Choose a prepared presenter or add a portrait first.')
            return
        editor=Editor(self,lines,image,self.current_cards(lines))
        self.w.wait_window(editor.win)
        if hasattr(editor,'draft'):
            self.store_cards(lines,editor.draft)
        if editor.result:self.start(False,editor.result,web=editor.web,lms=editor.lms)

    def listen(self,index=1):
        if self.busy or self.imported:return
        job=self.current_job()
        from dataclasses import replace
        import speech45
        sample=speech45.single(job,index) if job.script() else replace(job,text='Welcome to OpenStage. Let us get started.',cues=())
        self.cancel.clear()
        self.set_busy(True)
        self.status.set('Preparing '+job.voice)
        def worker():
            try:
                import winsound,wave
                folder=studio.narration(sample,lambda *_:None,self.cancel)
                path=str(folder/'voice.wav')
                with wave.open(path,'rb') as sound:
                    seconds=sound.getnframes()/sound.getframerate()
                studio.ensure_active(self.cancel)
                self.events.put(('progress','Listening to '+job.voice,0))
                winsound.PlaySound(path,winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
                if self.cancel.wait(seconds):winsound.PlaySound(None,0)
                studio.ensure_active(self.cancel)
            except studio.runner12.Cancelled:self.events.put(('cancelled',None,None))
            except Exception as e:self.events.put(('error',str(e),None))
            else:self.events.put(('heard',job.voice,None))
        threading.Thread(target=worker,daemon=False).start()

    def start(self,preview,lesson=None,web=False,lms=None,transparent=False):
        if self.busy:return
        if self.presenter.get() not in studio.PRESENTERS:
            messagebox.showinfo('No presenter','Choose or add a presenter before rendering.')
            return
        script=self.text.get('1.0','end-1c').strip()
        if not script:
            messagebox.showinfo('No script','Add a line of narration first.')
            return
        if transparent:
            if self.author_session or preview or lesson or web or lms:return
            import transparent43
            try:transparent43.check_green(self.presenter.get())
            except (ValueError,KeyError,OSError) as exc:
                messagebox.showinfo('Transparent WebM',str(exc),parent=self.w)
                return
        name=datetime.now().strftime('Avatar_%Y%m%d_%H%M%S_%f.mp4')
        if lesson is not None:name='Lesson_'+name
        if preview:
            out=studio.CACHE/'previews'/name
            out.parent.mkdir(parents=True,exist_ok=True)
        elif self.author_session:
            out=self.author_session
        else:
            import preferences57
            initial=preferences57.export_directory(self.dir)
            ext='.webm' if transparent else '.zip' if lms else '.html' if web else '.mp4'
            name=Path(name).with_suffix(ext).name
            if lms:name='SCORM_'+lms.version.replace('.','_')+'_'+name
            f=filedialog.asksaveasfilename(initialdir=initial,initialfile=name,defaultextension=ext,
                filetypes=[('Transparent WebM' if transparent else 'LMS package' if lms else 'Offline web lesson' if web else 'MP4 video','*'+ext)],confirmoverwrite=False)
            if not f:return
            out=Path(f)
            self.dir=out.parent
        import speech45
        job=self.current_job()
        if preview:job=speech45.single(job,1)
        alt=self.description.get() if self.description is not None else None
        self.cancel.clear()
        self.bar['value']=0
        self.set_busy(True)
        history=self.recovery_dir/'Returns' if self.author_session and self.recovery_enabled.get() else None
        self.status.set('Preparing your script')
        def notify(text,value):self.events.put(('progress',text,value))
        def worker():
            try:
                if self.author_session and not preview:
                    import bridge32
                    warning=bridge32.render(out,job,notify,self.cancel,alt,history=history)
                    self.events.put(('returned',warning,None))
                    return
                if transparent:transparent43.create(job,out,notify,self.cancel)
                elif lms:
                    import scorm31
                    scorm31.create(job,out,notify,self.cancel,lesson,lms)
                elif web:
                    import web30
                    web30.create(job,out,notify,self.cancel,lesson)
                else:studio.create(job,out,notify,self.cancel,lesson=lesson)
            except studio.runner12.Cancelled:self.events.put(('cancelled',None,None))
            except Exception as e:self.events.put(('error',str(e),None))
            else:self.events.put(('done',out,preview))
        threading.Thread(target=worker,daemon=False).start()

    def stop_job(self):
        self.cancel.set()
        self.stop.config(state='disabled')
        self.status.set('Stopping after the current step…')

    def pump(self):
        self.timer=None
        while not self.events.empty():
            action,value,extra=self.events.get()
            if action=='progress':
                if not self.cancel.is_set():
                    self.status.set(value)
                    self.bar['value']=extra
                continue
            if action=='returned':
                if value:
                    self.cancel_checkpoint()
                    messagebox.showwarning('Local recovery unavailable',
                        'The video is ready for Author, but Avatar could not keep a recent copy. Check the slide and save the project.\n\n'+value,parent=self.w)
                else:self.clear_checkpoint()
                self.w.destroy()
                return
            if self.closing:
                self.closing=False
                self.set_busy(False)
                self.timer=self.w.after(125,self.pump)
                self.close()
                return
            if action=='heard':self.status.set(value+' preview finished')
            elif action=='done':
                self.last=value
                if extra:self.open_last()
            else:
                self.bar['value']=0
                self.status.set('Cancelled' if action=='cancelled' else 'Could not finish the video')
                if action=='error':messagebox.showerror('OpenStage Avatar',value)
            self.set_busy(False)
        self.timer=self.w.after(125,self.pump)

    def open_last(self):
        try:os.startfile(self.last.parent if self.last.suffix.lower()=='.zip' else self.last)
        except OSError as e:messagebox.showerror('Cannot open export',str(e))

    def close(self):
        if self.closing:return
        if self.busy:
            self.closing=True
            self.stop_job()
        elif self.author_session:
            if self.project_state()!=self.saved_state and not messagebox.askokcancel(
                    'Close Avatar?', 'Discard these changes and return to Author? Your slide will stay as it was.',default='cancel'):return
            self.clear_checkpoint()
            self.w.destroy()
        elif self.can_leave():
            self.clear_checkpoint()
            self.w.destroy()

if __name__=='__main__':
    os.chdir(studio.ROOT)
    root=tk.Tk()
    app=Window(root)
    import setup57
    setup57.launch(app)
    root.mainloop()
