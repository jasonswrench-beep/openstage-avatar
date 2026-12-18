# SPDX-License-Identifier: Apache-2.0
"""The desktop shell shared by standalone Avatar and the Author companion."""
from pathlib import Path
import json, tkinter as tk
from tkinter import ttk
from xml.sax.saxutils import quoteattr
from PIL import ImageTk,ImageOps,Image
import studio20 as studio

import suite57 as suite
from suite57 import (SHELL,HOVER,ON_SHELL as MINT,ACTION as TEAL,DARK,TINT,WHITE,TEXT,
                     MUTED,PAGE,SOFT,LINE,EDGE,FOCUS,FONT)
VERSION=60  # The design generation the interface checks ask for.
RELEASE='1.0.1'  # What people see. The installer takes its version from here.
ICONS=json.loads(Path(__file__).with_name('avatar-icons.json').read_text('utf8'))['icons']

def icon(app,name,color,size=17,space=0):
    key=(name,color,size,space)
    if key not in app.art:
        shapes=[]
        for part in ICONS[name]:
            attrs=' '.join(f'{k}={quoteattr(str(v))}' for k,v in part.items() if k!='tag')
            shapes.append(f'<{part["tag"]} {attrs}/>')
        svg=(f'<svg xmlns="http://www.w3.org/2000/svg" width="{size+space}" height="{size}" '
             f'viewBox="0 0 {24+24*space/size} 24" fill="none" stroke="{color}" stroke-width="2" '
             'stroke-linecap="round" stroke-linejoin="round">'+''.join(shapes)+'</svg>')
        try:app.art[key]=tk.PhotoImage(master=app.w,data=svg,format='svg')
        except tk.TclError:app.art[key]=''  # Text labels remain usable on older Tk builds.
    return app.art[key]

def btn(a,parent,text,cmd,symbol=None,kind='plain'):
    fg=a.roles[kind][1]
    b=suite.Button(parent,text=text,command=cmd,style=kind+'.Avatar.TButton',takefocus=True,
                   state='normal',cursor='hand2')
    if symbol:b.configure(image=icon(a,symbol,fg,18,6),compound='left')
    b.bind('<Return>',lambda e:(b.invoke(),'break')[1])
    return b

def panel(parent):
    if getattr(parent.winfo_toplevel(),'avatar_rounded',False):
        return suite.Panel(parent,style='Avatar.TFrame',padding=16)
    return tk.Frame(parent,bg=WHITE,highlightthickness=1,highlightbackground=LINE,padx=16,pady=16)

def heading(app,parent,name,symbol):
    a=tk.Label(parent,text=name,image=icon(app,symbol,TEAL,20),compound='left',padx=7,anchor='w',
               bg=WHITE,fg=TEXT,font=(FONT,12,'bold'))
    a.pack(side='left')
    return a

def shortcuts(app):
    win=tk.Toplevel(app.w)
    win.title('Keyboard shortcuts')
    win.transient(app.w)
    win.configure(bg=WHITE,padx=22,pady=18)
    app.label(win,'Keyboard shortcuts',15,True).grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,10))
    for row,(keys,meaning) in enumerate([
        ('Ctrl+N / Ctrl+O','New project / Open project'),
        ('Ctrl+S','Save to Author' if app.author_session else 'Save project'),
        ('Ctrl+Shift+S','Save a separate project copy'),
        ('Ctrl+Shift+R','Edit pronunciation, pause and emphasis'),('Ctrl+K','Search commands'),('F10','Open the Project menu'),
        ('F6 / Shift+F6','Move between work areas'),
        ('Tab / Shift+Tab','Move between controls'),
        ('Ctrl+Enter','Preview the first line'),('Ctrl+/','Show keyboard shortcuts'),
        ('Escape','Dismiss a menu or dialog')],1):
        app.label(win,keys,10,True,TEAL).grid(row=row,column=0,sticky='w',pady=4,padx=(0,25))
        app.label(win,meaning,10).grid(row=row,column=1,sticky='w')
    close=btn(app,win,'Close',win.destroy,kind='accent')
    close.grid(row=row+1,column=1,sticky='e',pady=(16,0))
    win.bind('<Escape>',lambda e:win.destroy())
    win.grab_set()
    close.focus_set()
    return win

def commands(app):
    for button,menu in app.menus:
        for i in range((menu.index('end') or 0)+1):
            if menu.type(i) in ('command','checkbutton') and menu.entrycget(i,'state')=='normal':
                yield button['text'],menu.entrycget(i,'label'),menu,i

def search(app):
    if app.busy:return
    last=app.w.focus_get()
    w=tk.Toplevel(app.w)
    w.configure(bg=WHITE,padx=18,pady=16)
    w.transient(app.w)
    w.title('Find a command')
    app.label(w,'Search commands',14,True).pack(anchor='w')
    query=tk.StringVar(w)
    entry=ttk.Entry(w,textvariable=query,width=46,font=(FONT,12))
    entry.pack(fill='x',pady=(10,8))
    results=tk.Listbox(w,selectmode='browse',exportselection=False,relief='flat',bd=0,font=(FONT,11),
        height=11,selectbackground=TEAL,selectforeground=WHITE,activestyle='none',highlightcolor=FOCUS)
    results.pack(fill='both',expand=True)
    foot=tk.Frame(w,bg=WHITE)
    foot.pack(fill='x',pady=(10,0))
    info=app.label(foot,'',10,False,MUTED)
    info.pack(side='left')
    def close():
        w.destroy()
        if last and last.winfo_exists():last.focus_set()
    rows=[]
    def run(e=None):
        if not results.curselection():return 'break'
        _,_,menu,i=rows[results.curselection()[0]]
        close()
        menu.invoke(i)
        return 'break'
    go=btn(app,foot,'Run command',run,kind='accent')
    go.pack(side='right')
    btn(app,foot,'Cancel',close).pack(side='right',padx=8)
    def find(*_):
        rows.clear()
        results.delete(0,'end')
        terms=query.get().casefold().split()
        for group,label,m,i in commands(app):
            if label.startswith('Search commands'):continue
            if all(word in (group+' '+label).casefold() for word in terms):
                rows.append((group,label,m,i))
                results.insert('end',f'  {group}   /   {label}')
        info.config(text=f'{len(rows)} commands' if rows else 'No matches')
        go.config(state='normal' if rows else 'disabled')
        if rows:results.selection_set(0)
    def jump(e):
        i=results.curselection()
        if i:
            j=max(0,min(len(rows)-1,i[0]+(1 if e.keysym=='Down' else -1)))
            results.selection_clear(0,'end')
            results.selection_set(j)
            results.activate(j)
            results.see(j)
        return 'break'
    query.trace_add('write',find)
    find()
    for key in ('Up','Down'):entry.bind('<'+key+'>',jump)
    for widget in (entry,results):widget.bind('<Return>',run)
    results.bind('<Double-1>',run)
    w.bind('<Escape>',lambda e:close())
    w.protocol('WM_DELETE_WINDOW',close)
    w.grab_set()
    entry.focus_set()
    return w

def setup_menus(app):
    import audition35
    bar=app.menu_row
    app.menus=[]
    def dropdown(name,existing=None):
        b=existing or tk.Menubutton(bar,text=name)
        m=app.project_menu if existing else tk.Menu(b,tearoff=False)
        b.configure(menu=m,indicatoron=False,bg=WHITE,fg=TEXT,font=(FONT,10,'bold'),image=icon(app,'chevron-down',MUTED,14),compound='right',activebackground=TINT,activeforeground=TEAL,
                    relief='flat',cursor='hand2',padx=10,pady=8,takefocus=True,underline=-1,highlightthickness=1,
                    highlightcolor=FOCUS,highlightbackground=WHITE)
        b.pack(side='left',padx=0)
        m.config(font=(FONT,10),bg=WHITE,fg=TEXT,activebackground=TEAL,activeforeground=WHITE)
        def post(e=None,last=False):
            if b['state']=='disabled':return 'break'
            b.focus_set()
            b.tk.call('tk::MbPost',b)
            if last:m.activate('end')
            else:b.tk.call('tk::MenuFirstEntry',m)
            return 'break'
        for key in ('Down','Return','space'):b.bind('<'+key+'>',post)
        b.bind('<Up>',lambda e:post(e,True))
        if existing:app.w.bind('<F10>',post)
        else:app.controls.append(b)
        app.menus.append((b,m))
        return m
    def item(m,label,fn,symbol,key=''):
        m.add_command(label=label,command=fn,image=icon(app,symbol,TEXT,16),compound='left',accelerator=key)
    m=dropdown('Project',app.project_button)
    for i,sym in [(0,'file-plus'),(1,'folder-open'),(2,'save'),(3,'save-all'),(5,'clock'),(8,'users-round'),(9,'list-checks')]:
        m.entryconfigure(i,image=icon(app,sym,TEXT,16),compound='left')
    import media65
    item(m,'Clear cached media...',lambda:media65.dialog(app),'folder')
    m.add_separator()
    import gpu_ui54
    import setup57
    item(m,'Preferences...',lambda:setup57.preferences(app),'settings')
    item(m,'Rendering settings...',lambda:gpu_ui54.show(app),'video')
    import media68
    if media68.enabled():item(m,'Media setup...',lambda:media68.show(app),'folder-open')
    item(m,'Close Avatar',app.close,'log-out','Alt+F4')
    m=dropdown('Edit')
    app.edit_menu=m
    def edit(event):
        app.text.focus_set()
        app.text.event_generate('<<'+event+'>>')
    for label,key,sym,event in [('Undo','Z','undo-2','Undo'),('Redo','Y','redo-2','Redo'),
        ('Cut','X','scissors','Cut'),('Copy','C','copy','Copy'),('Paste','V','clipboard','Paste'),('Select all','A','mouse-pointer-click','SelectAll')]:
        item(m,label,lambda e=event:edit(e),sym,'Ctrl+'+key)
    m=app.presenter_menu=dropdown('Presenter')
    item(m,'Browse presenters…',app.browse_presenters,'users-round')
    item(m,'Add your photo…',app.add_portrait,'image-plus')
    item(m,'Reframe a copy...',app.reframe,'image-plus')
    import photos38
    item(m,'My photos…',lambda:photos38.manage(app),'user-round')
    m=app.narration_menu=dropdown('Narration')
    item(m,'Open text…',app.open_text,'folder-open')
    item(m,'Save text as…',app.save_text,'file-text')
    item(m,'Load sample script',lambda:app.replace(studio.SAMPLE),'book-open')
    m.add_separator()
    item(m,'Compare voices…',lambda:audition35.browse(app),'audio-lines')
    item(m,'Listen to first line',app.listen,'volume-2')
    item(m,'Preview first line',lambda:app.start(True),'play','Ctrl+Enter')
    item(m,'Import Author audio…',app.load_author,'file-volume')
    item(m,'Pronunciation, pauses and emphasis...',app.reading_button.invoke,'audio-lines','Ctrl+Shift+R')
    m=app.export_menu=dropdown('Export')
    item(m,'Export portrait MP4…',app.make.invoke,'video')
    item(m,'Create lesson video…',app.edit_lesson,'clapperboard')
    item(m,'Play last export',app.play.invoke,'play')
    item(m,'Transparent WebM...',lambda:app.start(False,transparent=True),'video')
    import clips_ui46
    item(m,'Split into clips...',lambda:clips_ui46.show(app),'clapperboard')
    item(m,'OpenScroll course...',lambda:clips_ui46.show(app,scroll=True),'video')
    m=dropdown('Help')
    app.help_menu=m
    item(m,'Welcome to Avatar...',lambda:setup57.welcome(app),'book-open')
    item(m,'Search commands…',lambda:search(app),'search','Ctrl+K')
    item(m,'Keyboard shortcuts…',lambda:shortcuts(app),'keyboard','Ctrl+/')
    import check34
    item(m,'System check…',lambda:check34.show(app),'list-checks')
    import about59
    item(m,'About and licenses...',lambda:about59.show(app),'book-open')
    def move(delta):
        focus=app.w.focus_get()
        if app.busy:
            app.stop.focus_set()
            return 'break'
        zones=[app.project_button,app.choices,app.text,app.voice_box,app.make]
        if app.imported:zones[3]=app.delivery_box
        zone=next((z for z in zones if z==focus),None)
        if not zone:
            for parent,z in [(app.left,app.choices),(app.pane,app.text),(app.options,zones[3]),(bar,app.project_button)]:
                if str(focus).startswith(str(parent)+'.'):zone=z
        zones[((zones.index(zone) if zone else -1)+delta)%len(zones)].focus_set()
        return 'break'
    for i,(b,_) in enumerate(app.menus):
        for key,d in [('Left',-1),('Right',1)]:
            b.bind('<'+key+'>',lambda e,n=(i+d)%len(app.menus):(app.menus[n][0].focus_set(),'break')[1])
    w=app.w
    w.bind('<F6>',lambda e:move(1))
    w.bind('<Shift-F6>',lambda e:move(-1))
    for key,fn in [('Control-k',lambda:search(app)),('Control-slash',lambda:shortcuts(app)),('Control-Return',app.preview.invoke),('Control-Shift-R',app.reading_button.invoke)]:
        # Widget bindings run before the Tk Text class (which otherwise inserts a newline).
        for widget in (w,app.text):
            widget.bind('<'+key+'>',lambda e,fn=fn:app.project_shortcut(fn))
    app.text.bind('<Tab>',lambda e:(e.widget.tk_focusNext().focus_set(),'break')[1])
    app.text.bind('<Shift-Tab>',lambda e:(e.widget.tk_focusPrev().focus_set(),'break')[1])
    sync(app)

def sync(a):
    if not hasattr(a,'export_menu'):return
    if a.imported and not a.author_session:
        a.open_script.pack_forget()
        a.author.pack(side='right')
    else:
        a.author.pack_forget()
        if not a.open_script.winfo_manager():a.open_script.pack(side='right',padx=(0,4))
    import portable33
    a.presenter_menu.entryconfigure(2,state='normal' if portable33.eligible(a.presenter.get()) else 'disabled')
    a.export_menu.entryconfigure('Split into clips...',state='disabled' if a.imported else 'normal')
    if not a.author_session:
        a.export_menu.entryconfigure('OpenScroll course...',state='disabled' if a.imported else 'normal')
    a.export_menu.entryconfigure(2,state='normal' if a.last else 'disabled',label='Open clips folder' if a.last and a.last.is_dir() else 'Show last package' if a.last and a.last.suffix.lower()=='.zip' else 'Play last export')
    for i in (0,2,4,5,6):a.narration_menu.entryconfigure(i,state='disabled' if a.imported else 'normal')
    for i in (0,1,2,4):a.edit_menu.entryconfigure(i,state='disabled' if a.imported else 'normal')
    a.narration_menu.entryconfigure('Pronunciation, pauses and emphasis...',state='disabled' if a.imported else 'normal')
    if not a.author_session:a.narration_menu.entryconfigure(7,label='Edit as script' if a.imported else 'Import Author audio…')
    a.stop.pack_forget()
    if a.busy:a.stop.pack(side='right',padx=(6,0))
    a.play.pack_forget()
    if a.last and not a.busy:a.play.pack(side='right',padx=6)
    a.bar.pack_forget()
    if a.busy:a.bar.pack(side='bottom',fill='x',before=a.footer)

def linked(a):
    a.project_menu.delete('Preferences...')
    a.help_menu.delete('Welcome to Avatar...')
    a.export_menu.delete('OpenScroll course...')
    a.save.pack_forget()
    a.make.config(image=icon(a,'save',SHELL,18,6))
    a.narration_menu.delete(7)
    a.export_menu.delete(3)
    a.export_menu.delete(1)
    a.export_menu.insert_command(1,label='Recent returns…',command=lambda:__import__('returns40').browse(a),image=icon(a,'clock',TEXT),compound='left')
    a.export_menu.entryconfigure(0,label='Save to Author',accelerator='Ctrl+S',image=icon(a,'save',TEXT))
    a.link_state.config(text='Editing an Author slide')
    if a.slide_targets:
        import clips_ui46
        a.link_state.pack_forget()
        send=lambda:clips_ui46.show(a,linked=True)
        a.send_slides=btn(a,a.menu_row,'Send to slides...',send,'clapperboard','accent')
        a.send_slides.pack(side='right',padx=(0,10))
        a.controls.append(a.send_slides)
        a.export_menu.add_command(label='Send to slides...',command=send)
    a.project_menu.entryconfigure('Recent returns...',image=icon(a,'clock',TEXT),compound='left')
    sync(a)


def update_count(a):
    text=a.text.get('1.0','end-1c')
    import speech45
    cues=speech45.collect(text,a.reading) if not a.imported else ()
    if hasattr(a,'reading_button'):
        a.reading_button.config(text=f'Edit reading ({len(cues)})' if cues else 'Edit reading')
    a.text.tag_remove('custom_reading','1.0','end')
    if cues:
        a.text.tag_configure('custom_reading',background=TINT)
        targets={row[0] for row in cues}
        caption=0
        for n,line in enumerate(text.split('\n'),1):
            if not line.strip():continue
            caption+=1
            if caption in targets:a.text.tag_add('custom_reading',f'{n}.0',f'{n}.end')
        a.text.tag_raise('sel')
    words=len(text.split())
    lines=sum(bool(line.strip()) for line in text.splitlines())
    if a.imported:
        seconds=0
        duration='Recorded narration'
    else:
        seconds=speech45.duration(text,cues,float(a.speed.get())) if cues else round(words*60/(150*float(a.speed.get()))+.28*max(0,lines-1))
        duration=f'About {seconds//60}:{seconds%60:02d}' if words else '0:00'
    a.count.set(f"{words} word{'' if words==1 else 's'}    /    {lines} caption{'' if lines==1 else 's'}")
    a.estimate.config(text=duration+('   ·   Split over 5:00' if seconds>speech45.MAX_SECONDS else ''),
                      fg='#8B5918' if seconds>speech45.MAX_SECONDS else TEAL)

def shell(a):
    import audition35
    w=a.w
    a.art={}
    style=ttk.Style(w)
    suite.install(a)
    w.avatar_rounded=a.rounded
    style.configure('TCombobox',fieldbackground=WHITE,foreground=TEXT,bordercolor=EDGE,lightcolor=WHITE,
                    darkcolor=WHITE,background=WHITE,padding=6,arrowsize=14,arrowcolor=TEXT)
    style.map('TCombobox',fieldbackground=[('readonly',WHITE)],foreground=[('readonly',TEXT)],
              selectbackground=[('readonly',WHITE)],
              selectforeground=[('readonly',TEXT)],bordercolor=[('focus',FOCUS)])
    style.configure('TEntry',padding=5,bordercolor=EDGE,fieldbackground=WHITE,foreground=TEXT)
    style.configure('Horizontal.TProgressbar',troughcolor=LINE,background=TEAL,borderwidth=0,thickness=5)
    style.configure('Treeview',rowheight=30,font=(FONT,10))
    style.map('Treeview',background=[('selected',TEAL)],foreground=[('selected',WHITE)])
    header=tk.Frame(w,bg=SHELL,padx=16,pady=10)
    header.pack(fill='x')
    suite.brand(a,header)
    tk.Frame(header,width=1,height=24,bg='#46576F').pack(side='left',padx=(3,13))
    project=tk.Frame(header,bg=SHELL)
    a.make=btn(a,header,'Export MP4',lambda:a.start(False),'video','primary')
    a.make.pack(side='right',padx=(6,0))
    a.preview=btn(a,header,'Preview first line',lambda:a.start(True),'play','shell')
    a.preview.pack(side='right')
    a.save=btn(a,header,'Save',a.save_project,'save','shell')
    a.save.pack(side='right')
    a.search_button=btn(a,header,'Search   Ctrl+K',lambda:search(a),'search','search')
    a.search_button.pack(side='right',padx=8)
    a.controls.extend([a.save,a.search_button])
    project.pack(side='left',fill='x',expand=True)
    a.menu_row=tk.Frame(w,bg=WHITE,padx=10)
    a.menu_row.pack(fill='x')
    a.link_state=a.label(a.menu_row,'Standalone editor',9,False,MUTED)
    a.link_state.pack(side='right',padx=(0,10))
    tk.Frame(w,bg=LINE,height=1).pack(fill='x')
    bottom=a.footer=tk.Frame(w,bg=WHITE,padx=18,pady=7)
    bottom.pack(side='bottom',fill='x')
    a.bar=ttk.Progressbar(w,maximum=100)
    a.stop=btn(a,bottom,'Cancel',a.stop_job,'square','danger')
    a.stop.config(state='disabled')
    a.play=btn(a,bottom,'Play last',a.open_last,'play')
    a.play.config(state='disabled')
    a.lesson=btn(a,bottom,'Lesson video…',a.edit_lesson,'clapperboard')
    a.lesson.pack(side='right')
    a.controls.append(a.lesson)
    a.label(bottom,'',10,False,MUTED,textvariable=a.status,wraplength=485,justify='left',anchor='w').pack(side='left')
    a.label(bottom,f'Version {RELEASE}',9,False,MUTED).pack(side='right',padx=12)
    tk.Frame(w,bg=LINE,height=1).pack(side='bottom',fill='x')
    body=tk.Frame(w,bg=PAGE,padx=18,pady=16)
    body.pack(fill='both',expand=True)
    body.rowconfigure(0,weight=1)
    body.columnconfigure(0,weight=34,uniform='studio')
    body.columnconfigure(1,weight=66,uniform='studio')
    left=a.left=panel(body)
    left.grid(row=0,column=0,sticky='nsew',padx=(0,8))
    title=tk.Frame(left,bg=WHITE)
    title.pack(fill='x',pady=(0,10))
    heading(a,title,'Presenter','user-round')
    a.browse=btn(a,title,'Browse',a.browse_presenters,'users-round','plain')
    a.browse.pack(side='right')
    a.controls.append(a.browse)
    a.image=tk.Label(left,bg=SOFT,bd=0,highlightthickness=0)
    a.choices=a.combo(left,a.presenter,studio.PRESENTERS)
    a.add=btn(a,left,'Add your photo',a.add_portrait,'image-plus')
    a.add.pack(side='bottom',fill='x')
    a.choices.pack(side='bottom',fill='x',pady=(12,9))
    a.image.pack(fill='both',expand=True)
    a.controls.append(a.add)
    a.include_portrait=tk.BooleanVar(w,False)
    a.portable=tk.Checkbutton(left,text='Include fitted photo in project',anchor='w',
        variable=a.include_portrait,bg=WHITE,fg=TEXT,font=(FONT,10),activebackground=WHITE,takefocus=True)
    a.controls.append(a.portable)
    a.presenter.trace_add('write',a.refresh)
    a.image.bind('<Configure>',lambda e:draw_portrait(a))
    a.refresh()
    right=tk.Frame(body,bg=PAGE)
    right.grid(row=0,column=1,sticky='nsew',padx=(8,0))
    pane=a.pane=panel(right)
    top=tk.Frame(pane,bg=WHITE)
    top.pack(fill='x')
    heading(a,top,'Script','file-text')
    a.author=btn(a,top,'Author audio',a.load_author,'file-volume','link')
    a.script_tools=top
    a.controls.append(a.author)
    a.open_script=btn(a,top,'Open text',a.open_text,'folder-open','link')
    a.open_script.pack(side='right',padx=(0,4))
    a.controls.append(a.open_script)
    a.default_hint='One caption per line. Leave a blank line between clips.'
    a.hint=a.label(pane,a.default_hint,10,False,MUTED,wraplength=535,justify='left')
    a.hint.pack(anchor='w',pady=(3,10))
    script_footer=tk.Frame(pane,bg=WHITE)
    script_footer.pack(side='bottom',fill='x',pady=(8,0))
    a.label(script_footer,'',10,False,MUTED,textvariable=a.count).pack(side='left')
    a.estimate=a.label(script_footer,'',10,True,TEAL)
    a.estimate.pack(side='right')
    import reading_ui45
    a.reading_button=btn(a,script_footer,'Edit reading',lambda:reading_ui45.edit(a),'audio-lines','link')
    a.reading_button.config(padding=(6,2))
    a.reading_button.pack(side='left',padx=(10,0))
    a.controls.append(a.reading_button)
    a.script_buttons=[a.open_script,a.reading_button]

    def script_options():
        b=a.script_menu
        a.narration_menu.tk_popup(b.winfo_rootx(),b.winfo_rooty()+b.winfo_height())
    a.script_menu=btn(a,top,'More',script_options,'chevron-down','link')
    a.script_menu.pack(side='right',before=a.open_script)
    a.controls.append(a.script_menu)
    frame=tk.Frame(pane,bg=EDGE,padx=1,pady=1)
    frame.pack(fill='both',expand=True)
    a.text=tk.Text(frame,wrap='word',height=5,width=20,font=(FONT,12),bg=WHITE,fg=TEXT,insertbackground=TEXT,
        selectbackground=TEAL,selectforeground=WHITE,padx=13,pady=10,spacing3=6,bd=0,highlightthickness=0,undo=True)
    scroll=ttk.Scrollbar(frame,command=a.text.yview)
    scroll.pack(side='right',fill='y')
    a.text.config(yscrollcommand=scroll.set)
    a.text.pack(fill='both',expand=True)
    a.text.bind('<FocusIn>',lambda e:frame.configure(bg=FOCUS))
    a.text.bind('<FocusOut>',lambda e:frame.configure(bg=EDGE))
    a.text.bind('<<Modified>>',a.update_count)
    a.text.insert('1.0',studio.SAMPLE)
    a.text.edit_reset()
    opts=a.options=panel(right)
    opts.pack(fill='x',side='bottom',pady=(14,0))
    pane.pack(fill='both',expand=True)
    toolbar=tk.Frame(opts,bg=WHITE)
    toolbar.grid(row=0,column=0,columnspan=3,sticky='ew',pady=(0,8))
    heading(a,toolbar,'Narration','audio-lines')
    a.voice_options=[]
    for label,fn,symbol in [('Listen',a.listen,'volume-2'),('Compare voices',lambda:audition35.browse(a),'headphones')]:
        b=btn(a,toolbar,label,fn,symbol,'link')
        b.pack(side='right')
        a.voice_options.append(b)
        a.controls.append(b)
    for j,(label,var,items) in enumerate([('Voice',a.voice,studio.VOICES),('Delivery',a.mode,studio.MODES),('Speed',a.speed,studio.SPEEDS)]):
        opts.columnconfigure(j,weight=(4,4,2)[j],uniform='voice')
        a.label(opts,label,10,True,TEXT).grid(row=1,column=j,sticky='w',pady=(0,4))
        box=a.combo(opts,var,items)
        box.grid(row=2,column=j,sticky='ew',padx=(0,12 if j<2 else 0))
        if var is a.mode:a.delivery_box=box
        else:a.voice_options.append(box)
        if var is a.voice:a.voice_box=box
    a.speed.trace_add('write',lambda *_:update_count(a))
    a.setup_projects(project)
    setup_menus(a)
    update_count(a)

def draw_portrait(a):
    if not getattr(a,'portrait_source',None):return
    width,height=a.image.winfo_width(),a.image.winfo_height()
    if min(width,height)<8:width,height=262,325
    size=(width,height)
    if getattr(a,'portrait_size',None)==size:return
    a.portrait_size=size
    im=ImageOps.contain(a.portrait_source,size,Image.Resampling.LANCZOS)
    a.photo=ImageTk.PhotoImage(im,master=a.w)
    a.image.config(image=a.photo,text='',width=1,height=1)

