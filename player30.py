# SPDX-License-Identifier: Apache-2.0
"""Local review player for the lesson editor."""
import queue,threading,time,tkinter as tk
from tkinter import ttk
from contextlib import suppress
from PIL import Image,ImageOps,ImageTk
import rehearsal30 as media
import runner12
from lesson09 import NAVY,MINT,LIGHT,CORAL

DARK='#172e47'
MUTED='#c4d5e1'
FONT='Segoe UI'

class Player:
    def __init__(self,editor,job,deck):
        self.editor=editor
        self.job=job
        self.deck=deck
        self.sound=self.frames=self.timeline=self.timer=None
        self.position=0.
        self.playing=self.busy=self.closing=self.dragging=False
        self.events=queue.Queue()
        self.still=ImageOps.fit(editor.portrait,media.SIZE,method=Image.Resampling.LANCZOS)
        self.win=w=tk.Toplevel(editor.win)
        w.title('Lesson preview  /  OpenStage Avatar')
        w.configure(bg=NAVY)
        w.transient(editor.win)
        w.geometry(f'{min(998,w.winfo_screenwidth()-44)}x{min(758,w.winfo_screenheight()-78)}')
        w.minsize(815,540)
        w.protocol('WM_DELETE_WINDOW',self.close)
        w.bind('<Escape>',lambda e:self.close())
        w.bind('<Destroy>',self.cleanup,add='+')
        self.controls=[]
        def bar(side='bottom'):
            box=tk.Frame(w,bg=NAVY)
            box.pack(side=side,fill='x',padx=16,pady=5)
            return box
        def button(parent,label,fn,accent=False,side='left'):
            btn=tk.Button(parent,text=label,command=fn,bg=MINT if accent else DARK,
                          fg=NAVY if accent else LIGHT,activebackground=CORAL,activeforeground=NAVY,
                          font=(FONT,10,'bold'),relief='flat',borderwidth=0,padx=12,pady=6,cursor='hand2')
            btn.pack(side=side,padx=3)
            return btn
        header=bar('top')
        tk.Label(header,text='Preview',font=(FONT,15,'bold'),bg=NAVY,fg=LIGHT).pack(side='left',padx=(0,12))
        self.sections=ttk.Combobox(header,width=32,state='disabled',font=(FONT,10))
        self.sections.pack(side='left')
        self.sections.bind('<<ComboboxSelected>>',lambda e:self.jump(self.sections.current()))
        self.back=button(header,'Back to editor',self.close,side='right')
        self.edit=button(header,'Edit card',self.edit_card,side='right')
        self.action=button(header,'Animate',self.animate,True,'right')
        self.message=tk.Label(bar(),text='',bg=NAVY,fg=MUTED,anchor='w',font=(FONT,10),wraplength=790,justify='left')
        self.message.pack(fill='x')
        tools=bar()
        self.playbtn=button(tools,'Play',self.toggle,True)
        self.playbtn.configure(width=6)
        self.controls=[self.edit,self.playbtn,button(tools,'Play card',self.play_card),
                       button(tools,'Previous',lambda:self.jump(self.index-1)),
                       button(tools,'Next',lambda:self.jump(self.index+1))]
        self.cc=tk.BooleanVar(w,value=True)
        self.mute=tk.BooleanVar(w,value=False)
        for title,var,fn in [('Captions',self.cc,self.redraw),('Mute',self.mute,self.switch_audio)]:
            b=tk.Checkbutton(tools,text=title,variable=var,command=fn,fg=LIGHT,bg=NAVY,
                             activeforeground=MINT,activebackground=NAVY,selectcolor=DARK,font=(FONT,10))
            b.pack(side='left',padx=4)
            self.controls.append(b)
        self.clock=tk.Label(tools,bg=NAVY,fg=MINT,font=('Consolas',11,'bold'))
        self.clock.pack(side='right',padx=6)
        self.track=c=tk.Canvas(bar(),height=22,bg=NAVY,highlightthickness=1,highlightbackground=NAVY,
                               highlightcolor=MINT,takefocus=True,cursor='hand2')
        c.pack(fill='x')
        c.bind('<Configure>',self.draw_track)
        c.bind('<Button-1>',self.press)
        c.bind('<B1-Motion>',self.seek)
        c.bind('<ButtonRelease-1>',self.release)
        self.caption=tk.Label(w,text='',bg=DARK,fg=LIGHT,font=(FONT,12),height=2,
                              wraplength=780,padx=8,pady=3)
        self.caption.pack(side='bottom',fill='x',padx=16)
        self.canvas=tk.Canvas(w,bg='#081421',highlightthickness=0,width=640,height=300)
        self.canvas.pack(fill='both',expand=True,padx=16,pady=(4,0))
        self.canvas.bind('<Configure>',self.redraw)
        self.canvas.bind('<Button-1>',lambda e:self.toggle())
        self.canvas.create_text(26,28,text='Preparing narration…',fill=LIGHT,anchor='nw',font=(FONT,14))
        for key,fn in [('space',self.toggle),('Left',lambda:self.step(-1)),('Right',lambda:self.step(1)),
                       ('Home',lambda:self.jump(0)),('End',lambda:self.jump(len(self.timeline.marks)-1))]:
            w.bind('<'+key+'>',lambda e,fn=fn:self.shortcut(e,fn))
        w.grab_set()
        c.focus_set()
        self.begin(media.prepare,job,deck)

    def shortcut(self,event,fn):
        if event.widget is self.sections or event.widget.winfo_class() in ('Button','Checkbutton'):return
        if self.timeline and not self.busy:fn()
        return 'break'

    def begin(self,fn,*args):
        self.busy=True
        self.cancel=threading.Event()
        self.action.configure(text='Cancel',command=self.stop_work)
        self.sections.configure(state='disabled')
        for b in self.controls:b.configure(state='disabled')
        self.message.configure(text='Preparing preview…',fg=MUTED)
        q=self.events
        cancel=self.cancel
        def notify(label,amount):q.put(('progress',label))
        def run():
            try:result=fn(*args,notify,cancel)
            except runner12.Cancelled:q.put(('cancel',None))
            except Exception as e:q.put(('error',str(e)))
            else:q.put(('ready',result))
        self.worker=threading.Thread(target=run,daemon=False)
        self.worker.start()
        self.timer=self.win.after(50,self.poll)

    def stop_work(self):
        self.cancel.set()
        self.action.configure(state='disabled')
        self.message.configure(text='Stopping preview…')

    def poll(self):
        self.timer=None
        while True:
            try:kind,value=self.events.get_nowait()
            except queue.Empty:
                self.timer=self.win.after(60,self.poll)
                return
            if kind=='progress':
                if not self.cancel.is_set():self.message.configure(text=value)
                continue
            self.busy=False
            if self.cancel.is_set() or self.closing:
                if isinstance(value,media.Frames):value.close()
                if self.closing or self.timeline is None:
                    self.close()
                    return
                kind='cancel'
            if kind=='ready':
                if self.timeline is None:
                    self.folder,self.timeline=value
                    t=self.timeline
                    self.sections.configure(values=[f'{i+1:02}   {title}' for i,title in enumerate(t.sections)])
                    self.position=t.marks[[c['line'] for c in self.deck['cards']].index(self.editor.active)]/media.FPS
                    try:self.sound=media.Sound(self.folder/'voice.wav')
                    except (OSError,AttributeError,ValueError):self.mute.set(True)
                else:self.frames=value
            if self.timeline is None:
                self.message.configure(text=value or 'Preview unavailable.',fg=CORAL)
                self.canvas.delete('all')
                self.action.configure(text='Retry',state='normal',command=lambda:self.begin(media.prepare,self.job,self.deck))
                return
            self.sections.configure(state='readonly')
            for b in self.controls:b.configure(state='normal')
            self.action.configure(text='Animated' if self.frames else 'Animate',command=self.animate,
                                  state='disabled' if self.frames else 'normal')
            self.redraw()
            self.track.focus_set()
            self.help()
            if kind=='error':self.message.configure(text=value,fg=CORAL)
            return

    def help(self):
        txt='Animation ready' if self.frames else 'Still portrait. Choose Animate to review facial motion.'
        if self.sound is None:txt+='   Audio unavailable.'
        self.message.configure(text=txt+'    Space plays or pauses. Arrow keys step one frame.',fg=MUTED)

    def animate(self):
        if self.busy or not self.timeline or self.frames:return
        self.pause()
        self.begin(media.animate,self.job,self.folder,self.timeline)

    def edit_card(self):
        if self.busy or self.timeline is None:return
        line=self.deck['cards'][self.index]['line']
        self.close()
        self.editor.commit()
        self.editor.line=line
        self.editor.refresh_list()
        self.editor.show()

    @property
    def index(self):
        return self.timeline.card(self.timeline.frame(self.position))

    def draw_track(self,*_):
        if self.timeline is None:return
        t=self.timeline
        c=self.track
        c.delete('all')
        width=max(1,c.winfo_width()-16)
        for i,start in enumerate(t.marks):
            x=8+width*start/media.FPS/t.duration
            end=8+width*t.stop(i)/t.duration
            c.create_rectangle(x,7,max(x+1,end-2),15,fill=MINT if i==self.index else '#48647e',outline='')
        x=8+width*self.position/t.duration
        c.create_oval(x-7,4,x+7,18,fill=CORAL,outline='')

    def redraw(self,*_):
        if self.timeline is None:return
        t=self.timeline
        i=self.index
        c=self.canvas
        frame=t.frame(self.position)
        size=max(16,min(960,c.winfo_width(),int(c.winfo_height()*16/9)))
        if self.sections.current()!=i:self.sections.current(i)
        self.clock.configure(text=f'{media.stamp(self.position)} / {media.stamp(t.duration)}')
        self.caption.configure(text=t.caption(self.position) if self.cc.get() else '')
        self.draw_track()
        key=(i,frame if self.frames else None,size,c.winfo_width(),c.winfo_height())
        if key==getattr(self,'last',None):return
        self.last=key
        img=Image.new('RGB',(960,540))
        img.paste(t.pages[i])
        img.paste(self.frames.get(frame) if self.frames else self.still,(520,0))
        if size!=960:img=img.resize((size,round(size*9/16)),Image.Resampling.BILINEAR)
        self.photo=ImageTk.PhotoImage(img,master=c)
        c.delete('all')
        c.create_image(c.winfo_width()/2,c.winfo_height()/2,image=self.photo)

    def press(self,e):
        if self.busy or not self.timeline:return
        self.track.focus_set()
        self.resume=self.playing
        self.pause()
        self.dragging=True
        self.seek(e)

    def seek(self,e):
        if not self.dragging:return
        self.position=self.timeline.duration*min(1,max(0,(e.x-8)/max(1,self.track.winfo_width()-16)))
        self.redraw()

    def release(self,e):
        if not self.dragging:return
        self.seek(e)
        self.dragging=False
        if self.resume and self.position<self.timeline.duration:self.play(self.timeline.duration)

    def jump(self,index):
        if self.busy or not self.timeline:return
        was=self.playing
        self.pause()
        idx=max(0,min(len(self.timeline.marks)-1,index))
        self.position=self.timeline.marks[idx]/media.FPS
        self.redraw()
        self.track.focus_set()
        if was:self.play(self.timeline.duration)

    def step(self,delta):
        self.pause()
        t=self.timeline
        self.position=min(t.frames-1,max(0,t.frame(self.position)+delta))/media.FPS
        self.redraw()

    def switch_audio(self):
        if self.playing:
            self.pause()
            self.play(self.until)
        if not self.sound:self.mute.set(True)

    def toggle(self):
        if self.busy or not self.timeline:return
        if self.playing:return self.pause()
        if self.position>=self.timeline.duration-.001:self.position=0.
        self.play(self.timeline.duration)

    def play_card(self):
        self.pause()
        index=self.index
        self.jump(index)
        self.play(self.timeline.stop(index))

    def play(self,end):
        self.until=end
        self.track.focus_set()
        self.audible=self.sound is not None and not self.mute.get()
        if self.audible:
            try:self.audible=self.sound.play(self.position,end)
            except OSError:self.audio_failure()
        self.origin=time.monotonic()-self.position
        self.playing=True
        self.playbtn.configure(text='Pause')
        self.tick()

    def audio_failure(self):
        self.sound.close()
        self.sound=None
        self.audible=False
        self.mute.set(True)
        self.help()

    def tick(self):
        self.timer=None
        if not self.playing:return
        pos=time.monotonic()-self.origin
        if self.audible:
            try:pos=self.sound.position()
            except OSError:self.audio_failure()
        if pos is None or pos>=self.until:
            self.position=self.until if self.until==self.timeline.duration else max(0,self.until-1/media.FPS)
            self.pause()
            self.redraw()
            return
        old=self.timeline.frame(self.position)
        self.position=max(self.position,pos)
        if old!=self.timeline.frame(self.position) or self.last is None:self.redraw()
        self.timer=self.win.after(12,self.tick)

    def pause(self):
        if not self.playing:return
        self.playing=False
        if self.timer is not None:self.win.after_cancel(self.timer)
        self.timer=None
        if self.sound:
            try:self.sound.stop()
            except OSError:self.audio_failure()
        self.playbtn.configure(text='Play')

    def close(self):
        if self.busy:
            self.closing=True
            self.stop_work()
            return
        self.pause()
        self.win.destroy()

    def cleanup(self,e):
        if e.widget is not self.win:return
        self.cancel.set()
        if self.timer is not None:self.win.after_cancel(self.timer)
        if self.sound:self.sound.close()
        if self.frames:self.frames.close()
        with suppress(tk.TclError):
            self.editor.win.grab_set()
            self.editor.win.focus_set()
