# SPDX-License-Identifier: Apache-2.0
"""Local presenter chooser. A review entry keeps the same project name on release."""
import tkinter as tk
from tkinter import ttk
from PIL import Image,ImageTk
import studio20 as studio
import stock29
import chooser60 as panel,workspace41 as ui

from suite57 import SHELL as NAVY, PAGE, ACTION as ACCENT, FONT, TINT
def group(name):
    folder=studio.PRESENTERS[name][1]
    if folder:
        if folder.parent==stock29.ROOT/'Catalog':return 'Stock'
        if folder.parent==stock29.ROOT/'Review':return 'Review'
        import portable33
        if portable33.eligible(name):return 'Personal'
    return 'Studio'

def matches(category,query):
    query=query.strip().casefold()
    return [n for n in studio.PRESENTERS if (category=='All' or group(n)==category)
            and query in n.casefold()]

class Gallery(tk.Toplevel):
    def __init__(self,app,portrait):
        super().__init__(app.w)
        self.title('Choose a presenter')
        self.transient(app.w)
        self.configure(bg=PAGE)
        self.withdraw()
        self.minsize(460,410)
        self.columns=4
        self.app=app
        self.portrait=portrait
        self.photos={}
        self.compact=False
        self.small={}
        self.category=tk.StringVar(self,'All')
        self.query=tk.StringVar(self)
        panel.header(self,app,'Choose a presenter','users-round')
        groups=['All']+[g for g in ['Stock','Review','Studio','Personal'] if matches(g,'')]
        self.search=panel.filters(self,self.query,self.category,groups,'Group')
        self.search.bind('<Down>',self.first)
        self.search.bind('<Return>',self.first)
        bar=panel.footer(self)
        ui.btn(app,bar,'Cancel',self.destroy).pack(side='right')
        self.add_stock=False
        self.upload=False
        if (stock29.ROOT/'Incoming').is_dir():
            ui.btn(app,bar,'Add to review',self.prepare).pack(side='left',padx=(0,6))
        ui.btn(app,bar,'Add your photo',self.add_photo,'image-plus').pack(side='left')
        self.info=tk.Label(self,bg=PAGE,fg=ui.MUTED,font=(FONT,10),anchor='w',justify='left',padx=18,pady=8)
        self.info.pack(fill='x')
        canvas=self.canvas=tk.Canvas(self,highlightthickness=0,bg=PAGE,takefocus=False)
        scroll=ttk.Scrollbar(self,command=canvas.yview)
        scroll.pack(side='right',fill='y')
        canvas.pack(fill='both',expand=True)
        canvas.configure(yscrollcommand=scroll.set)
        self.tiles=tk.Frame(canvas,bg=PAGE)
        slot=canvas.create_window((0,0),window=self.tiles,anchor='nw')
        self.slot=slot
        canvas.bind('<Configure>',self.resize)
        self.tiles.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        for i in range(self.columns):self.tiles.columnconfigure(i,weight=1,uniform='card')
        self.bind('<MouseWheel>',self.scroll)
        self.bind('<Escape>',lambda e:self.destroy())
        self.category.trace_add('write',self.refresh)
        self.query.trace_add('write',self.refresh)
        self.refresh()
        panel.present(self,self.search,780,688)

    def first(self,event):
        cards=self.tiles.winfo_children()
        if cards:cards[0].focus_set()
        return 'break'

    def move(self,event):
        cards=self.tiles.winfo_children()
        index=cards.index(event.widget)
        target=index+{'Left':-1,'Right':1,'Up':-self.columns,'Down':self.columns}[event.keysym]
        if 0<=target<len(cards):cards[target].focus_set()
        elif target<0:self.search.focus_set()
        return 'break'

    def resize(self,event):
        self.canvas.itemconfig(self.slot,width=event.width)
        self.info.config(wraplength=max(180,event.width-36))
        columns=max(2,min(8,event.width//174))
        compact=event.height<244
        if columns==self.columns and compact==self.compact:return
        self.compact=compact
        for i in range(max(self.columns,columns)):
            self.tiles.columnconfigure(i,weight=int(i<columns),uniform='card' if i<columns else '')
        self.columns=columns
        for i,tile in enumerate(self.tiles.winfo_children()):
            tile.configure(image=self.thumbnail(tile.presenter))
            tile.grid_configure(row=i//columns,column=i%columns)
        focused=self.focus_get()
        if focused and focused.master is self.tiles:
            self.after_idle(lambda:self.show_tile(focused))

    def thumbnail(self,name):
        if not self.compact:return self.photos[name]
        if name not in self.small:
            im=ImageTk.getimage(self.photos[name]).resize((94,117),Image.Resampling.LANCZOS)
            self.small[name]=ImageTk.PhotoImage(im,master=self)
        return self.small[name]

    def add_photo(self):
        self.upload=True
        self.destroy()

    def scroll(self,e):
        if self.tiles.winfo_height()>self.canvas.winfo_height():
            self.canvas.yview_scroll(-1 if e.delta>0 else 1,'units')

    def choose(self,name):
        self.app.presenter.set(name)
        self.destroy()

    def prepare(self):
        self.add_stock=True
        self.destroy()

    def reveal(self,event):
        self.show_tile(event.widget)

    def show_tile(self,tile):
        if not tile.winfo_exists():return
        y=tile.winfo_y()
        bottom=y+tile.winfo_height()
        top=self.canvas.canvasy(0)
        size=self.canvas.winfo_height()
        if y<top or bottom>top+size:
            self.canvas.yview_moveto(max(0,y-6 if y<top else bottom-size+6)/max(1,self.tiles.winfo_height()))

    def refresh(self,*_):
        names=matches(self.category.get(),self.query.get())
        for tile in self.tiles.winfo_children():tile.destroy()
        self.canvas.yview_moveto(0)
        hint='Choose a portrait to use it.' if names else 'No matches. Try another name or group.'
        if any(group(n)=='Review' for n in names):hint='Review portraits are local candidates for the stock collection.'
        self.info.configure(text=f'{len(names)} shown     /     {hint}')
        shown=0
        for name in names:
            try:
                if name not in self.photos:
                    im=self.portrait(name).resize((136,169),Image.Resampling.LANCZOS)
                    self.photos[name]=ImageTk.PhotoImage(im,master=self)
            except (OSError,KeyError,ValueError,TypeError):
                continue
            active=name==self.app.presenter.get()
            tag=group(name)
            label=name if len(name)<=18 else name[:16]+'…'
            b=tk.Button(self.tiles,image=self.thumbnail(name),compound='top',text=label+'\n'+('Selected' if active else tag),
                        bg=ACCENT if active else 'white',fg='white' if active else NAVY,
                        activebackground=TINT,activeforeground=NAVY,font=(FONT,10,'bold'),
                        relief='flat',borderwidth=0,cursor='hand2',pady=7,highlightthickness=2,highlightbackground=ACCENT if active else ui.LINE,highlightcolor=ui.FOCUS,
                        command=lambda n=name:self.choose(n))
            b.presenter=name
            b.grid(row=shown//self.columns,column=shown%self.columns,sticky='ew',padx=7,pady=6)
            shown+=1
            for key in ('Left','Right','Up','Down'):b.bind('<'+key+'>',self.move)
            b.bind('<FocusIn>',self.reveal)
            b.bind('<Return>',lambda e:e.widget.invoke())

        if shown!=len(names):
            self.info.config(text=f'{shown} shown   /   {len(names)-shown} unavailable. Check the presenter files.')

def browse(app,portrait):
    window=Gallery(app,portrait)
    app.w.wait_window(window)
    if window.add_stock:
        app.add_portrait(stock=True)
    elif window.upload:
        app.add_portrait()
