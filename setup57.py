# SPDX-License-Identifier: Apache-2.0
"""First launch, standalone project defaults and quick access to local checks."""
import tkinter as tk
from tkinter import filedialog, ttk
from PIL import Image, ImageOps, ImageTk
import check34
import gpu54
import preferences57 as settings
import studio20 as studio
import workspace41 as ui


def launch(app, selected=None):
    # The shell must have its real screen coordinates before centering a dialog.
    app.w.update_idletasks()
    app.w.after_idle(lambda: start(app, selected))


def start(app, selected=None):
    if app.author_session:
        return
    prefs, note = settings.load()
    app.dir = prefs.directory()
    if selected is not None:
        return app.open_project(selected)
    app.apply_project(prefs.job(prefs.start == 'Sample script'), None, None, None, True)
    if any(app.recovery_dir.glob('Draft_*.osavatar')):
        note = note or 'Local drafts available in Project > Recover draft.'
    app.status.set(note or ('Sample script loaded' if prefs.start == 'Sample script' else 'New project'))
    if prefs.start == 'Welcome screen':
        return welcome(app)
    app.text.focus_set()


def dialog(owner, title):
    win = tk.Toplevel(owner)
    win.withdraw()
    win.transient(owner)
    win.title(title)
    win.configure(bg=ui.WHITE)
    win.resizable(False, False)
    win.bind('<Escape>', lambda e: win.destroy())
    return win


def present(win, focus):
    win.update_idletasks()
    owner = win.master
    x = owner.winfo_rootx() + (owner.winfo_width()-win.winfo_reqwidth())//2
    y = owner.winfo_rooty() + max(0, (owner.winfo_height()-win.winfo_reqheight())//2)
    win.geometry(f'+{x}+{y}')
    win.deiconify()
    win.grab_set()
    focus.focus_set()


def label(parent, text, size=10, bold=False, color=ui.MUTED, **kwargs):
    return tk.Label(parent, text=text, bg=parent['bg'], fg=color,
                    font=(ui.FONT, size, 'bold' if bold else 'normal'),
                    anchor='w', justify='left', **kwargs)


def welcome(app):
    if app.busy or app.author_session:
        return
    from avatar20 import portrait
    win = dialog(app.w, 'Welcome to OpenStage Avatar')
    hero = tk.Frame(win, bg=ui.SHELL, padx=20, pady=10)
    hero.pack(fill='x')
    ui.suite.brand(app,hero)
    label(hero, 'Standalone editor', 10, False, ui.suite.QUIET).pack(side='right')
    body = tk.Frame(win, bg=ui.SOFT, padx=32, pady=24)
    body.pack(fill='both')
    card = tk.Frame(body, bg=ui.WHITE, highlightthickness=1, highlightbackground=ui.LINE)
    card.pack(side='right', fill='y', padx=(32,0))
    photo = label(card, '', color=ui.TEXT)
    photo.pack(expand=True, fill='both')
    caption = label(card, '', 10, True, ui.TEXT, wraplength=190)
    caption.configure(anchor='center', justify='center', pady=8)
    caption.pack(fill='x')
    actions = tk.Frame(body, bg=ui.SOFT)
    actions.pack(side='left', fill='both', expand=True)
    label(actions, 'Create an avatar video', 21, True, ui.TEXT).pack(fill='x')
    label(actions, 'Choose a presenter and voice. Write one caption per line, then preview the first line.', 11,
          wraplength=365).pack(fill='x', pady=(3,12))

    def act(fn):
        win.destroy()
        fn()

    def option(text, icon, fn, kind='plain'):
        button = ui.btn(app, actions, text, lambda: act(fn), icon, kind)
        button.configure(padding=(16,10))
        button.pack(fill='x', pady=(0,8))
        return button

    first = option('New blank project', 'file-plus', app.new_project, 'accent')
    option('Open a saved project...', 'folder-open', app.open_project)
    option('Try the sample script', 'play', lambda: app.new_project(sample=True))
    if any(app.recovery_dir.glob('Draft_*.osavatar')):
        option('Recover a draft...', 'clock', app.recover_project)
    label(actions, 'You can also use a personal portrait. Choose Presenter > Add your photo in the editor.',
          wraplength=365).pack(fill='x', pady=(6,0))
    below=tk.Frame(win,bg=ui.SOFT,padx=32,pady=0)
    below.pack(fill='x')
    note = label(below, '', wraplength=580)
    note.pack(fill='x', pady=(0,16))

    def refresh():
        prefs, warning = settings.load()
        try:
            image = ImageOps.contain(portrait(prefs.presenter, full=True), (208,258), Image.Resampling.LANCZOS)
            photo.image = ImageTk.PhotoImage(image, master=win)
            photo.config(image=photo.image, text='')
        except (OSError, ValueError, KeyError):
            photo.config(image='', text='Choose a presenter')
        caption.config(text=f'{prefs.presenter}   /   {prefs.voice}')
        note.config(text=warning or f'{len(studio.STOCK_ALIASES)} built-in presenters   /   {len(studio.VOICES)} English voices   /   {gpu54.preference()} rendering\n'
                    'Avatar creates voice and video locally. Choose how it starts in Preferences.',
                    fg='#8B5918' if warning else ui.MUTED)

    def nested(show):
        win.grab_release()
        try:
            child = show()
            if child is not None:
                win.wait_window(child)
        finally:
            if win.winfo_exists():
                refresh()
                win.grab_set()
                first.focus_set()

    tk.Frame(win,bg=ui.LINE,height=1).pack(fill='x')
    foot = tk.Frame(win, bg=ui.WHITE, padx=20, pady=12)
    foot.pack(fill='x')
    ui.btn(app, foot, 'Preferences...', lambda: nested(lambda: preferences(app,win)),
           'settings').pack(side='left')
    ui.btn(app, foot, 'System check...', lambda: nested(lambda: check34.show(app,win)),
           'list-checks').pack(side='left', padx=8)
    import media68
    if media68.enabled():
        ui.btn(app, foot, 'Media setup...', lambda: nested(lambda: media68.show(app,win)),
               'folder-open').pack(side='left')
    ui.btn(app, foot, 'Back to editor', win.destroy, kind='link').pack(side='right')
    refresh()
    present(win, first)
    return win


def preferences(app, owner=None):
    if app.busy or app.author_session:
        return
    win = dialog(owner or app.w, 'Avatar preferences')
    body = tk.Frame(win, bg=ui.WHITE, padx=20, pady=16)
    body.pack(fill='x')
    label(body, 'Standalone preferences', 16, True, ui.TEXT).pack(fill='x')
    label(body, 'New projects use these defaults. Open projects and Author slides keep their settings.',
          wraplength=520).pack(fill='x', pady=(2,10))
    fields = tk.Frame(body, bg=ui.WHITE)
    fields.pack(fill='x')
    fields.columnconfigure(1, weight=1)
    current, warning = settings.load()
    values = {key:tk.StringVar(win, value) for key,value in vars(current).items()}
    boxes = {}
    for row, (key, title, choices) in enumerate([
            ('start','On launch',settings.STARTS), ('presenter','Presenter',studio.PRESENTERS),
            ('voice','Voice',studio.VOICES), ('style','Delivery',studio.MODES), ('speed','Speed',studio.SPEEDS)]):
        label(fields,title,10,True,ui.TEXT).grid(row=row,column=0,sticky='w',padx=(0,20))
        box = ttk.Combobox(fields, textvariable=values[key], values=list(choices),
                           state='readonly', font=(ui.FONT,10), width=32)
        box.grid(row=row,column=1,sticky='ew',pady=3)
        boxes[key] = box

    def use_current():
        for key, var in [('presenter',app.presenter),('voice',app.voice),('style',app.mode),('speed',app.speed)]:
            values[key].set(var.get())

    use = ui.btn(app,body,'Use current presenter and narration',use_current,'user-round','link')
    if app.presenter.get() not in studio.PRESENTERS or app.imported:
        use.configure(state='disabled')
    use.pack(anchor='e',pady=(0,6))
    label(body,'Starting folder for exports',10,True,ui.TEXT).pack(fill='x')
    folder = tk.Frame(body,bg=ui.WHITE)
    folder.pack(fill='x',pady=(4,6))
    def browse():
        path = filedialog.askdirectory(parent=win, title='Choose a starting folder for exports', mustexist=True)
        if path:
            values['folder'].set(path)
    ui.btn(app,folder,'Choose...',browse,'folder-open').pack(side='right',padx=(6,0))
    ui.btn(app,folder,'Default',lambda:values['folder'].set(''),kind='link').pack(side='right')
    path = ttk.Entry(folder,state='readonly',font=(ui.FONT,10),width=38)
    path.pack(side='left',expand=True,fill='x')
    def display(*args):
        path.configure(state='normal')
        path.delete(0,'end')
        path.insert(0,values['folder'].get() or 'Avatar exports folder')
        path.xview_moveto(1)
        path.configure(state='readonly')
    values['folder'].trace_add('write',display)
    display()
    message = label(body,warning or 'For GPU and CPU options, choose Project > Rendering settings.',
                    color='#8B5918' if warning else ui.MUTED,wraplength=520)
    message.pack(fill='x',pady=(3,0))

    def reset():
        for key,value in vars(settings.Defaults()).items():
            values[key].set(value)
        message.config(text='Save to restore the standard defaults.',fg=ui.MUTED)

    def save():
        prefs = settings.Defaults(**{key:var.get() for key,var in values.items()})
        try:
            settings.save(prefs)
        except (ValueError,OSError) as exc:
            message.config(text=f'Could not save preferences. {exc}',fg='#963F08')
            return
        app.dir = prefs.directory()
        app.status.set('Preferences saved for new projects.')
        win.destroy()

    tk.Frame(win,bg=ui.LINE,height=1).pack(fill='x')
    foot = tk.Frame(win,bg=ui.WHITE,padx=20,pady=12)
    foot.pack(fill='x')
    ui.btn(app,foot,'Reset defaults',reset,'rotate-ccw','link').pack(side='left')
    ui.btn(app,foot,'Save preferences',save,'save','accent').pack(side='right')
    ui.btn(app,foot,'Cancel',win.destroy).pack(side='right',padx=7)
    present(win,boxes['start'])
    return win
