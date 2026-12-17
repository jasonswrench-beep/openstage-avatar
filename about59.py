# SPDX-License-Identifier: Apache-2.0
"""Offline component notices shared by the desktop and Author companion."""
import hashlib,json
import tkinter as tk
from tkinter import ttk
import runtime34 as rt
import suite57 as suite


def load(root=None):
    if root is None:root=rt.ROOT if rt.PACKAGED else rt.ROOT/'build/WindowsPreview'
    try:
        expected=json.loads((root/'Runtime/manifest.json').read_text('utf8'))['notices']
        with (root/'Notices.json').open('rb') as stream:raw=stream.read(8_000_001)
        if len(raw)>8_000_000 or hashlib.sha256(raw).hexdigest()!=expected:raise ValueError()
        data=json.loads(raw)
        rows=data['entries']
        if data['schema']!=1 or not isinstance(rows,list) or not 1<=len(rows)<=2000:raise ValueError()
        for row in rows:
            if not all(isinstance(row[k],str) for k in ('name','version','role','text')):raise ValueError()
            if not row['name'].strip() or not row['text'].strip():raise ValueError()
        return rows
    except (KeyError,TypeError,ValueError,RecursionError,OSError) as exc:
        raise ValueError('The local notices are missing or changed. Restore the application files.') from exc


def matches(rows,query):
    terms=query.casefold().split()
    return [r for r in rows if all(t in ' '.join((r['name'],r['version'],r['role'])).casefold() for t in terms)]


def show(app):
    import workspace41 as ui
    w=tk.Toplevel(app.w)
    w.withdraw()
    w.transient(app.w)
    w.title('About OpenStage Avatar')
    w.configure(bg=suite.PAGE)
    w.minsize(640,395)
    top=tk.Frame(w,bg=suite.SHELL,padx=18,pady=10)
    top.pack(fill='x')
    suite.brand(app,top)
    tk.Label(top,text=f'Local preview {ui.VERSION}',bg=suite.SHELL,fg=suite.QUIET,
             font=(suite.FONT,10)).pack(side='right')
    body=tk.Frame(w,bg=suite.PAGE,padx=18,pady=14)
    body.pack(fill='both',expand=True)
    def label(parent,text,size=10,bold=False,fg=suite.TEXT):
        return tk.Label(parent,text=text,bg=parent['bg'],fg=fg,anchor='w',
                        font=(suite.FONT,size,'bold' if bold else 'normal'))
    heading=label(body,'Licenses and notices',15,True)
    heading.pack(anchor='w')
    hint=label(body,'Search by component, version or role. All notices open locally.',fg=suite.MUTED)
    hint.pack(anchor='w',pady=(1,12))
    def resize(event):
        if event.widget!=w:return
        if event.height<475 and hint.winfo_manager():
            hint.pack_forget()
            heading.pack_configure(pady=(0,6))
        elif event.height>=475 and not hint.winfo_manager():
            heading.pack_configure(pady=0)
            hint.pack(after=heading,anchor='w',pady=(1,12))
    w.bind('<Configure>',resize)
    foot=tk.Frame(body,bg=suite.PAGE)
    foot.pack(side='bottom',fill='x',pady=(12,0))
    status=label(foot,'',fg=suite.MUTED)
    status.pack(side='left')
    close=ui.btn(app,foot,'Close',w.destroy,kind='accent')
    close.pack(side='right')
    left=tk.Frame(body,bg=suite.WHITE,highlightthickness=1,highlightbackground=suite.LINE,highlightcolor=suite.LINE)
    left.pack(side='left',fill='y')
    search=tk.StringVar(w)
    field=ttk.Entry(left,textvariable=search,width=27,font=(suite.FONT,10))
    field.pack(fill='x',padx=10,pady=10,ipady=3)
    listing=tk.Listbox(left,font=(suite.FONT,10),width=27,selectmode='browse',activestyle='none',
                       exportselection=False,relief='flat',bd=0,bg=suite.WHITE,fg=suite.TEXT,
                       selectbackground=suite.ACTION,selectforeground=suite.WHITE,
                       highlightthickness=1,highlightbackground=suite.WHITE,highlightcolor=suite.FOCUS)
    bar=ttk.Scrollbar(left,command=listing.yview)
    bar.pack(side='right',fill='y')
    listing.config(yscrollcommand=bar.set)
    listing.pack(fill='both',expand=True,padx=(6,0),pady=(0,6))
    panel=tk.Frame(body,bg=suite.WHITE,padx=14,pady=10,highlightthickness=1,highlightbackground=suite.LINE)
    panel.pack(side='left',expand=True,fill='both',padx=(12,0))
    title=label(panel,'',13,True)
    title.pack(fill='x')
    subtitle=label(panel,'',fg=suite.ACTION)
    subtitle.pack(fill='x',pady=(0,9))
    view=tk.Text(panel,wrap='word',font=(suite.FONT,10),width=1,height=1,bg=suite.WHITE,fg=suite.TEXT,
                 spacing2=2,spacing3=2,bd=0,highlightthickness=1,highlightbackground=suite.WHITE,
                 highlightcolor=suite.FOCUS,takefocus=True)
    vbar=ttk.Scrollbar(panel,command=view.yview)
    vbar.pack(side='right',fill='y')
    view.config(yscrollcommand=vbar.set)
    view.pack(fill='both',expand=True)
    error=''
    try:rows=load()
    except ValueError as exc:
        rows=[]
        error=str(exc)
        field.configure(state='disabled')
    current=[]
    def display(event=None):
        selected=listing.curselection()
        row=current[selected[0]] if selected else None
        title.config(text=row['name'] if row else 'Notices unavailable' if error else 'No matches')
        subtitle.config(text='   /   '.join(filter(None,(row['role'],row['version']))) if row else '')
        view.config(state='normal')
        view.delete('1.0','end')
        view.insert('1.0',row['text'] if row else error or 'Try another name, version or role.')
        view.yview_moveto(0)
        view.config(state='disabled')
    def refresh(*args):
        current[:]=matches(rows,search.get())
        listing.delete(0,'end')
        for row in current:
            listing.insert('end',row['name']+('   /   '+row['role'] if row['name'].lower() in duplicates else ''))
        if current:
            i=next((i for i,r in enumerate(current) if not search.get() and r['name']=='OpenStage Avatar'),0)
            listing.selection_set(i)
            listing.activate(i)
            listing.see(i)
        status.config(text=f'{len(current)} of {len(rows)} entries' if rows else '')
        display()
    names=[r['name'].lower() for r in rows]
    duplicates={name for name in names if names.count(name)>1}
    search.trace_add('write',refresh)
    listing.bind('<<ListboxSelect>>',display)
    field.bind('<Down>',lambda e:(listing.focus_set(),'break')[1])
    field.bind('<Return>',lambda e:(listing.focus_set(),'break')[1])
    w.bind('<Escape>',lambda e:w.destroy())
    w.bind('<Control-f>',lambda e:(field.focus_set(),field.selection_range(0,'end'),'break')[-1])
    refresh()
    w.geometry(f'{min(880,w.winfo_screenwidth()-60)}x{min(570,w.winfo_screenheight()-96)}')
    w.update_idletasks()
    x=app.w.winfo_rootx()+(app.w.winfo_width()-w.winfo_width())//2
    y=app.w.winfo_rooty()+max(0,(app.w.winfo_height()-w.winfo_height())//2)
    if x>=0 and y>=0:w.geometry(f'+{x}+{y}')
    w.deiconify()
    w.grab_set()
    (field if rows else close).focus_set()
    return w
