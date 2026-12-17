# SPDX-License-Identifier: Apache-2.0
"""Local installation checks. These never synthesize, download or send anything."""
import shutil,tempfile,os,queue,threading
import tkinter as tk
from tkinter import ttk
import runtime34 as rt,studio20 as studio,voices34

def report(checks):
    """Keep the data directory, error text and user project details off the clipboard."""
    from workspace41 import VERSION
    rows=[f'OpenStage Avatar | Preview {VERSION}']
    for name,ok,_ in checks:
        rows.append(f'{name} | {"OK" if ok else "Check required"}')
    return '\n'.join(rows)

def presenter_check():
    import stage44,stock29
    if len(studio.STOCK_ALIASES)!=15:
        raise ValueError(f'{len(studio.STOCK_ALIASES)} of 15 loaded. Restore the stock pack.')
    if not rt.PACKAGED:return 'All 15 named talking heads loaded'
    stage44._check.cache_clear()
    approved=stock29.approved(stock29.ROOT)
    for name in studio.STOCK_ALIASES.values():
        try:
            folder=studio.PRESENTERS[name][1]
            if not folder or folder.parent!=stock29.ROOT/'Catalog' or not stage44.find(folder):
                raise ValueError()
            for part in stock29.FILES:
                rt.verified(folder/part,approved[folder.name][part])
        except (ValueError,OSError,KeyError,RuntimeError,TypeError) as exc:
            raise ValueError(f'Restore the stock pack for {name}. Check the portrait and full image.') from exc
    return 'All 15 presenters and full images verified'

def narration_check():
    if not studio.LAUNCH.is_file():raise ValueError('Restore the local speech runtime.')
    model=voices34.snapshot()
    if not (voices34.home()/'site-packages/en_core_web_sm').is_dir():
        raise ValueError('Restore the English language pack.')
    if rt.PACKAGED:
        import audition35
        rt.verify_speech(studio.VOICES.values())
        for name in studio.VOICES:
            try:audition35.sample(name)
            except Exception as exc:
                raise ValueError(f'Restore the voice previews. The sample for {name} could not be verified.') from exc
        return f'Speech model, {len(studio.VOICES)} voices and their previews verified'
    missing=[n for n,k in studio.VOICES.items() if not (model/'voices'/(k+'.pt')).is_file()]
    if missing:raise ValueError('Missing voices: '+', '.join(missing))
    return f'{len(studio.VOICES)} English voices and model files found'

def inspect():
    # Explicit rechecks read the files again even if their timestamps match.
    rt._hash.cache_clear()
    def versions():
        source=studio.runner12.digest(rt.ROOT/'portrait10.rs')
        if rt.PACKAGED:
            for motion in ('standard','soft-neutral'):rt.tools('man',motion,source)
            return 'Both renderers and both media tools verified'
        missing=[name for name in ('rustc','ffmpeg','ffprobe') if not shutil.which(name)]
        if missing:raise ValueError('Missing tools: '+', '.join(missing))
        return 'Compiler and media tools found'
    def disk():
        studio.CACHE.mkdir(exist_ok=True,parents=True)
        with tempfile.TemporaryFile(dir=studio.CACHE) as f:f.write(b'check')
        gb=shutil.disk_usage(studio.CACHE).free/(1024**3)
        return f'Writable with {gb:.1f} GB free'
    for title,check in [('Rendering',versions),('Narration',narration_check),('Presenters',presenter_check),('Local storage',disk)]:
        try:yield title,True,check()
        except Exception as exc:yield title,False,str(exc)

def show(app,owner=None):
    from avatar20 import NAVY,ACCENT,WHITE,PAGE,MUTED
    w=tk.Toplevel(owner or app.w)
    w.withdraw()
    w.transient(owner or app.w)
    w.title('Avatar system check')
    w.configure(bg=PAGE,padx=20,pady=16)
    w.resizable(False,False)
    app.label(w,'System check',16,True,NAVY).pack(anchor='w')
    info=app.label(w,'Checking this computer…',10,False,MUTED)
    info.pack(anchor='w',pady=(2,12))
    rows=tk.Frame(w,bg=WHITE,padx=14,pady=8)
    rows.pack(fill='x')
    app.label(w,'Personal photos and cached recordings stay on this computer.',10,False,MUTED).pack(anchor='w',pady=(12,2))
    app.label(w,str(rt.DATA),9,False,MUTED,wraplength=485,justify='left').pack(anchor='w')
    buttons=tk.Frame(w,bg=PAGE)
    buttons.pack(fill='x',pady=(12,0))
    def folder():
        try:
            rt.DATA.mkdir(exist_ok=True,parents=True)
            os.startfile(rt.DATA)
        except OSError as exc:info.config(text=str(exc),wraplength=480)
    app.button(buttons,'Open data folder',folder,WHITE,NAVY).pack(side='left')
    close=app.button(buttons,'Close',w.destroy,ACCENT,WHITE)
    close.pack(side='right')
    events=queue.Queue()
    def copy():
        try:
            w.clipboard_clear()
            w.clipboard_append(report(results))
            info.config(text='Copied the version and check results without paths or project details.')
        except tk.TclError:
            info.config(text='Clipboard unavailable. Please try again.')
    results=[]
    summary=app.button(buttons,'Copy summary',copy,WHITE,NAVY)
    summary.pack(side='left',padx=(8,0))
    def start():
        for child in rows.winfo_children():child.destroy()
        info.config(text='Checking this computer…')
        again.config(state='disabled')
        summary.config(state='disabled')
        threading.Thread(target=lambda:events.put(list(inspect())),daemon=True).start()
        w.after(75,poll)
    def poll():
        if events.empty():
            w.after(75,poll)
            return
        checks=events.get()
        results[:]=checks
        for i,(name,ok,detail) in enumerate(checks):
            app.label(rows,name,10,True,NAVY).grid(row=i,column=0,sticky='nw',padx=(0,12),pady=7)
            app.label(rows,('OK   ' if ok else 'Check   ')+detail,10,False,ACCENT if ok else '#92370b',
                      justify='left',wraplength=360).grid(row=i,column=1,sticky='w',pady=7)
        info.config(text='All checks passed.' if all(ok for _,ok,_ in checks) else 'Review the items marked Check.')
        again.config(state='normal')
        summary.config(state='normal')
    again=app.button(buttons,'Check again',start,WHITE,NAVY)
    again.pack(side='right',padx=8)
    w.bind('<Escape>',lambda e:w.destroy())
    w.deiconify()
    w.grab_set()
    close.focus_set()
    start()
    app.w.wait_window(w)

