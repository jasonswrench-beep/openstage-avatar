# SPDX-License-Identifier: Apache-2.0
"""Review six source-space landmarks before registering a local portrait."""
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
import framing42
import math
import portraits24 as model
import studio20 as studio

from suite57 import SHELL as NAVY, ON_SHELL as MINT, ACTION as TEAL, WHITE, PAGE, MUTED

class Editor:
    def __init__(self,app,im,marks,stock_source=None,fitted=None):
        self.fitted=fitted
        self.stock_source=stock_source
        self.im=im
        self.points=list(marks)
        self.initial=list(marks)
        self.result=None
        self.active=len(marks)%6
        self.zoom=1.
        self.center=(im.width/2,im.height/2)
        self.drag=None
        self.preview=None
        self.history=[]
        self.win=w=tk.Toplevel(app.w)
        w.title('Add portrait  /  OpenStage Avatar')
        w.transient(app.w)
        w.configure(bg=PAGE)
        w.geometry(f'{min(990,w.winfo_screenwidth()-54)}x{min(708,w.winfo_screenheight()-86)}')
        w.minsize(710,565)
        w.protocol('WM_DELETE_WINDOW',w.destroy)
        w.bind('<Escape>',lambda e:w.destroy())
        head=tk.Frame(w,bg=NAVY,padx=18,pady=10)
        head.pack(fill='x')
        app.label(head,'Reframe a copy' if fitted else 'Add portrait',15,True,WHITE).pack(side='left')
        app.label(head,'STOCK REVIEW' if stock_source else 'LOCAL PRESENTER',10,True,MINT).pack(side='right')
        bottom=tk.Frame(w,bg=WHITE,padx=14,pady=10)
        bottom.pack(side='bottom',fill='x')
        self.next=app.button(bottom,'Review framing',self.advance,TEAL,WHITE)
        self.next.pack(side='right')
        self.back=app.button(bottom,'Cancel',self.back_or_close,PAGE,NAVY)
        self.back.pack(side='right',padx=8)
        self.status=app.label(bottom,'',10,False,MUTED,wraplength=393,justify='left')
        self.status.pack(side='left')
        body=tk.Frame(w,bg=PAGE)
        body.pack(fill='both',expand=True,padx=13,pady=12)
        side=tk.Frame(body,bg=WHITE,padx=15,pady=11)
        side.pack(side='right',fill='y',padx=(12,0))
        app.label(side,'Presenter name',11,True).pack(anchor='w')
        self.name=tk.StringVar(w)
        entry=ttk.Entry(side,textvariable=self.name,font=('Segoe UI',11),width=25)
        entry.pack(fill='x',pady=(4,8))
        if stock_source:
            self.name.set('Automatic stock ID')
            entry.configure(state='readonly')
        self.hint=app.label(side,'',10,False,MUTED,wraplength=235,justify='left')
        self.hint.pack(anchor='w',pady=(0,6))
        side=self.markers=tk.Frame(side,bg=WHITE)
        side.pack(fill='x')
        self.rows=[]
        for i,label in enumerate(model.LABELS):
            row=app.button(side,label,lambda i=i:self.select(i),PAGE,NAVY)
            row.config(anchor='w',pady=4)
            row.pack(fill='x',pady=1)
            self.rows.append(row)
        self.tools=tools=tk.Frame(side,bg=WHITE)
        tools.pack(fill='x',pady=(8,0))
        for label,fn in [('Undo',self.undo),('Reset',self.reset),('Clear',self.clear)]:
            b=app.button(tools,label,fn,PAGE,NAVY)
            b.config(padx=5,pady=4)
            b.pack(side='left',expand=True,fill='x',padx=1)
        self.navigation=nav=tk.Frame(body,bg=PAGE)
        nav.pack(side='bottom',fill='x',pady=(5,0))
        for label,fn in [('Fit',self.home),('−',lambda:self.magnify(.8)),('+',lambda:self.magnify(1.25))]:
            btn=app.button(nav,label,fn,WHITE,NAVY)
            btn.config(pady=3)
            btn.pack(side='left',padx=1)
        app.label(nav,'Wheel to zoom   /   Right-drag to pan',9,False,MUTED).pack(side='left',padx=8)
        self.canvas=c=tk.Canvas(body,bg='#192d40',highlightthickness=0,cursor='crosshair',width=300,height=300)
        c.config(takefocus=True)
        c.pack(fill='both',expand=True)
        c.bind('<Configure>',lambda e:self.draw())
        c.bind('<Button-1>',self.press)
        c.bind('<B1-Motion>',self.move)
        c.bind('<ButtonRelease-1>',self.release)
        c.bind('<MouseWheel>',lambda e:self.magnify(1.25 if e.delta>0 else .8,e.x,e.y))
        c.bind('<Button-3>',self.pan_start)
        c.bind('<B3-Motion>',self.pan)
        for key,dx,dy in [('Left',-1,0),('Right',1,0),('Up',0,-1),('Down',0,1)]:
            c.bind('<'+key+'>',lambda e,x=dx,y=dy:self.nudge(x,y))
        self.framing=framing42.Framing(app,self,side.master) if not stock_source else None
        if fitted:
            self.name.set(fitted.info['name'][:25]+' copy')
            self.advance()
            entry.selection_range(0,'end')
        else:self.edit()
        entry.focus_set()
        w.grab_set()

    def edit(self):
        if self.preview and self.framing:self.framing.hide()
        self.preview=None
        self.hint.config(text='Use a relaxed, front-facing photo. Left and right follow the screen. Drag each marker or select a row and click the photo.')
        self.back.config(text='Cancel')
        self.next.config(text='Review framing')
        self.canvas.config(cursor='crosshair')
        self.draw()

    def back_or_close(self):
        if self.preview is None or self.fitted:self.win.destroy()
        else:self.edit()

    def advance(self):
        try:
            if self.preview is None:
                self.preview=self.fitted or model.fit(self.im,self.points)
                self.hint.config(text='Check that both eyes and the chin are visible. Save only photos you have permission to animate. Manage local copies in Project > My photos.' if not self.stock_source else 'Check the eyes, lips and chin before saving for stock review.')
                self.canvas.config(cursor='arrow')
                self.next.config(text='Save to review' if self.stock_source else 'Save presenter')
                self.back.config(text='Cancel' if self.fitted else 'Adjust markers')
                self.drag=None
                if self.framing:self.framing.start()
                self.draw()
            else:
                if self.stock_source:
                    import stock29
                    source,sha=self.stock_source
                    if stock29.digest(source.read_bytes())!=sha:
                        raise ValueError('Portrait changed during fitting. Reopen it.')
                    folder,self.new=stock29.stage(source,stock29.ROOT,self.points)
                    self.result=stock29.title(folder.name),folder
                else:
                    hidden=model.catalog(studio.PERSONAL/'Hidden')
                    if ' '.join(self.name.get().split()).casefold() in {n.casefold() for n in hidden}:
                        raise ValueError('That name belongs to a hidden photo. Restore it in Project > My photos or choose another name.')
                    self.result=model.save(studio.PERSONAL,self.name.get(),self.preview,studio.PRESENTERS)
                self.win.destroy()
        except (ValueError,OSError) as e:
            messagebox.showerror('Check portrait',str(e),parent=self.win)

    def select(self,i):
        if self.preview is not None or i>len(self.points):return
        self.active=i
        self.canvas.focus_set()
        self.draw(False)

    def snapshot(self):
        self.history=self.history[-39:]+[(self.points.copy(),self.active)]

    def undo(self):
        if self.history and self.preview is None:
            self.points,self.active=self.history.pop()
            self.draw(False)

    def reset(self):
        if self.preview is not None:return
        self.snapshot()
        self.points=self.initial.copy()
        self.active=len(self.points)%6
        self.home()

    def clear(self):
        if self.preview is not None:return
        self.snapshot()
        self.points=[]
        self.active=0
        self.draw(False)

    def home(self):
        self.center=(self.im.width/2,self.im.height/2)
        self.zoom=1.
        self.draw()

    def transform(self):
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        s=min(w/self.im.width,h/self.im.height)*self.zoom
        return s,w/2-self.center[0]*s,h/2-self.center[1]*s

    def source(self,x,y):
        s,l,t=self.transform()
        return ((x-l)/s,(y-t)/s)

    def screen(self,point):
        s,l,t=self.transform()
        return (point[0]*s+l,point[1]*s+t)

    def magnify(self,factor,x=None,y=None):
        if self.preview is not None:
            if self.framing:self.framing.step(5 if factor>1 else -5)
            return
        if x is None:x,y=self.canvas.winfo_width()/2,self.canvas.winfo_height()/2
        old=self.source(x,y)
        self.zoom=min(10.,max(1.,self.zoom*factor))
        if self.zoom==1:return self.home()
        new=self.source(x,y)
        self.recenter(*(c+a-b for c,a,b in zip(self.center,old,new)))

    def recenter(self,x,y):
        self.center=(max(0,min(x,self.im.width)),max(0,min(y,self.im.height)))
        self.draw()

    def pan_start(self,e):
        self.pan_ref=e.x,e.y,self.center

    def pan(self,e):
        if self.preview is not None or not hasattr(self,'pan_ref'):return
        x,y,(cx,cy)=self.pan_ref
        s,_,_=self.transform()
        self.recenter(cx+(x-e.x)/s,cy+(y-e.y)/s)

    def press(self,e):
        if self.preview is not None:
            if self.framing:self.framing.press(e)
            return
        c=self.canvas
        c.focus_set()
        point=self.source(e.x,e.y)
        if not self.inside(point):return
        self.snapshot()
        dist,i=min(((math.dist(self.screen(p),(e.x,e.y)),j) for j,p in enumerate(self.points)),default=(1000,None))
        if dist<=11:
            self.active=i
        elif self.active==len(self.points):
            self.points.append(point)
        else:
            self.points[self.active]=point
        self.drag=self.active
        self.draw(False)

    def inside(self,p):
        return 0<=p[0]<self.im.width and 0<=p[1]<self.im.height

    def move(self,e):
        if self.preview is not None:
            if self.framing:self.framing.move(e)
            return
        if self.drag is None:return
        point=self.source(e.x,e.y)
        if self.inside(point):
            self.points[self.drag]=point
            self.draw(False)

    def release(self,e):
        if self.preview is not None:
            if self.framing:self.framing.drag=None
            return
        if self.drag is None:return
        if len(self.points)<6:self.active=len(self.points)
        self.drag=None
        self.draw(False)

    def nudge(self,x,y):
        if self.preview is not None:
            if self.framing:self.framing.nudge(x,y)
            return
        if self.active>=len(self.points):return
        a,b=self.points[self.active]
        if self.inside((a+x,b+y)):
            self.snapshot()
            self.points[self.active]=(a+x,b+y)
            self.draw(False)

    def draw(self,background=True):
        c=self.canvas
        w,h=c.winfo_width(),c.winfo_height()
        reviewing=self.preview is not None
        for i,b in enumerate(self.rows):
            active=i==self.active and not reviewing
            b.config(bg=MINT if active else PAGE,state='disabled' if reviewing or i>len(self.points) else 'normal',
                     text=f'{i+1}    {model.LABELS[i]}' + ('   ✓' if i<len(self.points) else ''))
        for b in self.tools.winfo_children()+self.navigation.winfo_children():
            if isinstance(b,tk.Button):b.config(state='disabled' if reviewing else 'normal')
        if reviewing:
            self.status.config(text='Check the crop before saving to review.' if self.stock_source else
                               'The preview background stays out of the transparent video.' if self.preview.full else
                               'Check hair and edges before saving a new local copy.' if self.framing.color else 'Enter a name, then save to the presenter list.',fg=MUTED)
            self.next.config(state='normal')
        else:
            ready=False
            if len(self.points)<6:
                msg=f'Place marker {self.active+1} on the {model.LABELS[self.active].lower()}.'
            else:
                try:
                    model.geometry(self.im.size,self.points)
                    ready=True
                    msg='Check all six markers. Arrow keys fine-tune the selected point.'
                except ValueError as e:msg=str(e)
            self.status.config(text=msg,fg='#983d26' if not ready and len(self.points)==6 else MUTED)
            self.next.config(state='normal' if ready else 'disabled')
        if min(w,h)<5:return
        if background:
            c.delete('all')
            if reviewing:
                if self.framing:
                    self.framing.paint(w,h)
                    return
                tile=self.preview.framed()
                tile.thumbnail((w,h),Image.Resampling.LANCZOS)
                self.photo=ImageTk.PhotoImage(tile,master=c)
                c.create_image(w/2,h/2,image=self.photo)
                return
            s,l,t=self.transform()
            tile=self.im.transform((w,h),Image.Transform.AFFINE,(1/s,0,-l/s,0,1/s,-t/s),Image.Resampling.BILINEAR,fillcolor='#192d40')
            self.photo=ImageTk.PhotoImage(tile,master=c)
            c.create_image(0,0,anchor='nw',image=self.photo)
        if reviewing:return
        c.delete('mark')
        for i,p in enumerate(self.points):
            x,y=self.screen(p)
            color='#ffce64' if i==self.active else MINT
            for width,stroke in [(4,NAVY),(2,color)]:
                c.create_oval(x-7,y-7,x+7,y+7,outline=stroke,width=width,tags='mark')
            c.create_oval(x-1,y-1,x+1,y+1,fill=color,outline='',tags='mark')
            ty=y+(18 if i==3 else -18)
            c.create_oval(x-8,ty-8,x+8,ty+8,fill=NAVY,outline='',tags='mark')
            c.create_text(x,ty,text=str(i+1),font=('Segoe UI',9,'bold'),fill=color,tags='mark')
