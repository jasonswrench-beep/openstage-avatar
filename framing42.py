# SPDX-License-Identifier: Apache-2.0
"""Personal portrait framing within the registered motion-safe area."""
import math
import numpy as np
import tkinter as tk
from tkinter import ttk,messagebox,colorchooser
import backdrop43,stage44
from PIL import Image,ImageTk
import portraits24 as model
from workspace41 import WHITE,TEXT,SOFT,TEAL,MUTED,btn

def bounds(original,eyes,chin,width):
    w,h,x,y=original
    if type(width)!=int or width%2 or not 640<=width<=w:
        raise ValueError('Unsupported crop width.')
    height=2*round(width*1490/2400)
    # Leave at least the margins required by automatic registration.
    x0=max(x,math.ceil(eyes[2]+140-width))
    x1=min(x+w-width,math.floor(eyes[0]-140))
    y0=max(y,math.floor(chin+50-height)+1)
    y1=min(y+h-height,math.ceil(min(eyes[1],eyes[3])-190)-1)
    if x0>x1 or y0>y1:raise ValueError('Too close to the edge of the portrait.')
    return height,x0,x1,y0,y1

def valid(original,eyes,chin,crop):
    if not isinstance(crop,list) or len(crop)!=4 or any(type(v)!=int for v in crop):return False
    if crop==original:return True
    w,h,x,y=crop
    try:height,x0,x1,y0,y1=bounds(original,eyes,chin,w)
    except ValueError:return False
    return h==height and x0<=x<=x1 and y0<=y<=y1

def adjust(original,eyes,chin,zoom,center):
    maximum=original[0]
    width=max(640,min(maximum,2*round(maximum*50/zoom)))
    for w in range(width,maximum+1,2):
        try:h,x0,x1,y0,y1=bounds(original,eyes,chin,w)
        except ValueError:continue
        return [w,h,max(x0,min(x1,round(center[0]-w/2))),max(y0,min(y1,round(center[1]-h/2)))]
    return original.copy()

def check(portrait):
    info=portrait.info
    points=info['points']
    span=points[1][0]-points[0][0]
    face=portrait.texture.crop((440,476,740,905)).convert('L').resize((130,186),Image.Resampling.BILINEAR)
    values=np.asarray(face,dtype=float)
    warnings=[]
    if span<155:warnings.append('Small face. A higher resolution photo may give a clearer result.')
    if abs(points[0][1]-points[1][1])>.085*span:warnings.append('The eyes are tilted. Check both pupil markers.')
    if (values<10).mean()>.18:warnings.append('Deep shadows hide facial detail.')
    elif (values>247).mean()>.18:warnings.append('Bright highlights hide facial detail.')
    if np.std(values)<12 or np.percentile(np.abs(np.diff(values,axis=0)),95)<4:
        warnings.append('Low detail. Check sharpness around the eyes and lips.')
    return warnings

def reopen(name):
    import json,portable33,projects27
    parts=portable33.collect(name,projects27.fingerprint(name))
    info=json.loads(parts['portrait/fit.json'])
    q,_,_=model.geometry(info['size'],info['points'])
    info.update(eyes=q[:2].flatten().tolist(),chin=float(q[5,1]))
    return model.Portrait(Image.frombytes('RGB',model.SIZE,parts['portrait/skin.rgb']),
                          np.fromstring(parts['portrait/profile.txt'],sep=' '),info,parts.get('portrait/full.rgba'))

def middle(crop):
    w,h,x,y=crop
    return x+w/2,y+h/2

class Framing:
    def __init__(self,app,editor,side):
        self.editor=editor
        self.drag=None
        self.view=tk.Frame(side,bg=WHITE)
        self.zoom=tk.IntVar(editor.win,100)
        self.label=app.label(self.view,'',11,True,TEXT)
        self.label.pack(anchor='w',pady=(8,2))
        self.scale=ttk.Scale(self.view,from_=100,to=140,variable=self.zoom,command=self.resize,takefocus=True)
        self.scale.pack(fill='x',pady=(6,8))
        self.scale.bind('<Left>',lambda e:self.step(-1))
        self.scale.bind('<Right>',lambda e:self.step(1))
        controls=self.controls=tk.Frame(self.view,bg=WHITE)
        controls.pack(fill='x')
        for title,fn in [('−',lambda:self.step(-5)),('+',lambda:self.step(5)),('Center',self.center),('Reset',self.reset)]:
            b=btn(app,controls,title,fn)
            b.config(padding=(7,5))
            b.pack(side='left',padx=1,expand=True,fill='x')
        self.background_label=app.label(self.view,'Background',10,True,TEXT)
        self.background_label.pack(anchor='w',pady=(5,2))
        self.choice=ttk.Combobox(self.view,state='readonly',width=17,font=('Segoe UI',10),
                                 values=[*backdrop43.COLORS,'Custom...'])
        self.choice.pack(fill='x')
        self.choice.bind('<<ComboboxSelected>>',self.recolor)
        self.selected='Original'
        self.color=None
        self.check_label=app.label(self.view,'Photo check',10,True,TEXT)
        self.check_label.pack(anchor='w',pady=(6,1))
        self.full=tk.BooleanVar(editor.win,False)
        self.switch=tk.Checkbutton(self.view,text='Full transparent portrait',variable=self.full,command=self.switch_mode,
                                   bg=WHITE,activebackground=WHITE,fg=TEXT,font=('Segoe UI',10,'bold'))
        self.matte=tk.StringVar(editor.win,'Light')
        self.selector=ttk.Combobox(self.view,textvariable=self.matte,state='readonly',width=17,font=('Segoe UI',10),
                                   values=['Light','Dark','Checkerboard'])
        self.selector.bind('<<ComboboxSelected>>',lambda e:self.preview_bg())
        self.preview_label=app.label(self.view,'Slide preview only',10,True,TEXT)
        self.raw=None
        self.report=app.label(self.view,'',10,False,TEAL,justify='left',wraplength=236)
        self.report.pack(anchor='w')
        self.guide=tk.BooleanVar(editor.win,False)
        tk.Checkbutton(self.view,text='Show framing guides',variable=self.guide,command=editor.draw,
                       bg=WHITE,activebackground=WHITE,fg=TEXT,font=('Segoe UI',10)).pack(anchor='w',pady=(10,0))
    def preview_bg(self):
        if not self.raw or not self.full.get():return
        image=Image.frombytes('RGBa',model.SIZE,self.raw).convert('RGBA')
        color=self.matte.get()
        base=Image.new('RGB',model.SIZE,'#182a41' if color=='Dark' else '#e9eef1')
        if color=='Checkerboard':
            from PIL import ImageDraw
            draw=ImageDraw.Draw(base)
            for x in range(0,base.width,60):
                for y in range(x%120,base.height,120):draw.rectangle((x,y,x+59,y+59),fill='#c2cbd6')
        base.paste(image,mask=image.getchannel('A'))
        self.full_preview=base
        self.editor.draw()

    def switch_mode(self):
        ed=self.editor
        self.drag=None
        self.switch.pack_forget()
        self.selector.pack_forget()
        self.preview_label.pack_forget()
        for widget in (self.label,self.scale,self.controls,self.background_label,self.choice):widget.pack_forget()
        if self.raw:
            self.switch.pack(anchor='w',before=self.check_label,pady=(0,4))
        if self.raw and self.full.get():
            ed.preview.full=self.raw
            ed.preview.texture=self.background.photo
            ed.hint.config(text='Keep the whole cutout, including the shoulders. Author will use transparent video. Clear the box for a close-up.')
            ed.canvas.config(cursor='arrow')
            self.preview_label.pack(anchor='w',before=self.check_label,pady=(5,2))
            self.selector.pack(fill='x',before=self.check_label)
            self.preview_bg()
        else:
            ed.preview.full=None
            ed.preview.texture=self.background.apply(self.color)
            ed.hint.config(text=self.close_hint)
            ed.canvas.config(cursor='fleur')
            self.label.pack(anchor='w',before=self.check_label,pady=(4,2))
            self.scale.pack(fill='x',before=self.check_label,pady=(4,6))
            self.controls.pack(fill='x',before=self.check_label)
            self.background_label.pack(anchor='w',before=self.check_label,pady=(5,2))
            self.choice.pack(fill='x',before=self.check_label)
            ed.draw()

    def recolor(self,event=None):
        item=self.choice.get()
        if item=='Custom...':
            color=colorchooser.askcolor(self.color or '#e9eef1',title='Choose a background color',parent=self.editor.win)[1]
            if not color:
                self.choice.set(self.selected)
                return
            item=color
        else:color=backdrop43.COLORS[item]
        try:self.editor.preview.texture=self.background.apply(color)
        except ValueError as exc:
            self.choice.set(self.selected)
            messagebox.showinfo('Background unchanged',str(exc),parent=self.editor.win)
            return
        self.selected,self.color=item,color
        self.choice.set(item)
        self.editor.draw()

    def start(self):
        ed=self.editor
        info=ed.preview.info
        q,_,(x,y,w,h)=model.geometry(info['size'],info['points'])
        self.original=[w,h,x,y]
        if getattr(self,'previous_points',None)==info['points']:self.crop[:]=self.previous_crop
        self.eyes,self.chin=info['eyes'],info['chin']
        self.zoom.set(round(100*w/self.crop[0]))
        self.drag=None
        max_zoom=max(100,min(140,math.floor(self.original[0]*100/640)))
        self.max_zoom=max_zoom
        self.scale.configure(to=max(101,max_zoom),state='normal' if max_zoom>100 else 'disabled')
        notes=check(ed.preview)
        self.raw=ed.preview.full
        if hasattr(ed.im,'portrait_rgba'):
            try:self.raw=stage44.prepare(ed.im.portrait_rgba,info)
            except ValueError as exc:notes.insert(0,str(exc))
        self.full.set(bool(self.raw) and getattr(self,'previous_full',True))
        self.background=backdrop43.Background(ed.im,ed.preview,self.original)
        self.background_label.config(text='Background / cutout' if self.background.cutout is not None else 'Background / plain photos')
        try:ed.preview.texture=self.background.apply(self.color)
        except ValueError:
            self.color=None
            self.selected='Original'
            notes.insert(0,'Background reset. Check the new framing.')
        self.choice.set(self.selected)
        self.report.configure(text='\n'.join(notes) if notes else 'No exposure, tilt or detail warnings.',fg='#8B5918' if notes else TEAL)
        ed.markers.pack_forget()
        self.view.pack(fill='x')
        ed.navigation.pack_forget()
        self.close_hint=('Zoom in, then drag the photo or use arrow keys to position it. Check the eyes and chin.' if max_zoom>100 else
            'The original photo is already tightly framed. Choose a wider photo for more room.')
        ed.canvas.config(cursor='fleur')
        self.label.config(text=f'Zoom   {self.zoom.get()}%')
        self.switch_mode()
    def hide(self):
        self.previous_full=self.full.get()
        self.previous_points=self.editor.preview.info['points']
        self.previous_crop=self.crop.copy()
        self.drag=None
        self.background=None
        self.view.pack_forget()
        self.editor.markers.pack(fill='x')
        self.editor.navigation.pack(side='bottom',fill='x',pady=(5,0),before=self.editor.canvas)
    @property
    def crop(self):return self.editor.preview.info['crop']
    def resize(self,value):
        if not self.editor.preview:return
        self.zoom.set(round(float(value)))
        self.refresh()
    def step(self,amount):
        if self.full.get():return 'break'
        self.zoom.set(max(100,min(self.max_zoom,self.zoom.get()+amount)))
        self.refresh()
        return 'break'
    def reset(self):
        self.zoom.set(100)
        self.center()
    def center(self):
        self.refresh(middle(self.original))
    def refresh(self,center=None):
        if self.full.get():return
        self.crop[:]=adjust(self.original,self.eyes,self.chin,self.zoom.get(),center or middle(self.crop))
        self.label.config(text=f'Zoom   {round(self.original[0]*100/self.crop[0])}%')
        self.editor.draw()
    def press(self,event):
        if self.full.get():return
        self.editor.canvas.focus_set()
        self.drag=(event.x,event.y,middle(self.crop))
    def move(self,event):
        if self.drag is None:return
        x,y,(cx,cy)=self.drag
        self.refresh((cx+(x-event.x)/self.factor,cy+(y-event.y)/self.factor))
    def nudge(self,dx,dy):
        cx,cy=middle(self.crop)
        self.refresh((cx-dx*4,cy-dy*4))
    def paint(self,width,height):
        ed=self.editor
        canvas=ed.canvas
        frame=self.full_preview if self.full.get() else ed.preview.framed()
        self.factor=min(width/frame.width,height/frame.height)
        frame=frame.resize((max(1,round(frame.width*self.factor)),max(1,round(frame.height*self.factor))),Image.Resampling.LANCZOS)
        ed.photo=ImageTk.PhotoImage(frame,master=canvas)
        x,y=(width-frame.width)//2,(height-frame.height)//2
        canvas.create_image(x,y,anchor='nw',image=ed.photo)
        if self.guide.get():
            for f in (1/3,2/3):
                u,v=x+f*frame.width,y+f*frame.height
                for coords in ((u,y,u,y+frame.height),(x,v,x+frame.width,v)):
                    canvas.create_line(*coords,fill='#192A43',width=2)
                    canvas.create_line(*coords,fill=WHITE,width=1,dash=(4,3))

