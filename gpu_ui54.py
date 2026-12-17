# SPDX-License-Identifier: Apache-2.0
"""Shared local rendering preferences for the desktop and Author script editor."""
import queue,threading,tkinter as tk
import gpu54,workspace41 as ui

def show(app):
    if app.busy:return
    window=tk.Toplevel(app.w)
    window.transient(app.w)
    window.title('Rendering settings')
    window.configure(bg=ui.WHITE,padx=22,pady=18)
    window.resizable(False,False)
    selected=tk.StringVar(window,gpu54.preference())
    cancel=threading.Event()
    results=queue.Queue()
    def label(parent,text,size=10,color=ui.MUTED,bold=False):
        return tk.Label(parent,text=text,bg=parent['bg'],fg=color,anchor='w',justify='left',
                        wraplength=470,font=(ui.FONT,size,'bold' if bold else 'normal'))
    label(window,'Rendering on this computer',16,ui.TEXT,True).pack(fill='x')
    label(window,'Applies to Avatar and videos sent to OpenStage Author.').pack(fill='x',pady=(2,7))
    options=[]
    def clear():
        result.config(text='Test this setting with sample frames. No photos or scripts are used.',fg=ui.MUTED)
    for name,detail in zip(gpu54.MODES,(
            'Use available hardware for MP4. Keep transparent WebM on the CPU for consistent edges.',
            'Also try GPU resizing for transparent portraits. Edges may vary slightly and some exports may take longer.',
            'Skip hardware checks and use software rendering for every video.')):
        button=tk.Radiobutton(window,text=name,variable=selected,value=name,command=clear,
            font=(ui.FONT,11,'bold'),fg=ui.TEXT,bg=ui.WHITE,activebackground=ui.TINT,
            selectcolor=ui.TINT,highlightcolor=ui.FOCUS,anchor='w',takefocus=True)
        button.pack(fill='x',pady=(7,0))
        options.append(button)
        label(window,detail).pack(fill='x',padx=(25,0))
    panel=tk.Frame(window,bg=ui.SOFT,padx=12,pady=9)
    panel.pack(fill='x',pady=(14,8))
    result=label(panel,'')
    result.configure(height=3)
    result.pack(fill='x')
    clear()
    label(window,'If the GPU fails, Avatar retries on the CPU. Speech and facial motion use the CPU in every mode.').pack(fill='x')
    foot=tk.Frame(window,bg=ui.WHITE)
    foot.pack(fill='x',pady=(16,0))
    def close(event=None):
        cancel.set()
        window.destroy()
    def save():
        try:gpu54.save(selected.get())
        except OSError:
            result.config(text='Could not save the setting. Check your local Avatar data folder.',fg='#963F08')
            return
        close()
    def run(mode):
        try:
            gpu54.reset()
            import media68
            if media68.enabled():media68.find(media68.rt.manifest())
            lines=[]
            for key,caption in [('portrait','Portrait MP4'),('lesson','Lesson MP4'),('alpha','Transparent portrait')]:
                device=gpu54.choose(key,cancel,mode=mode)
                lines.append(caption+'   /   '+gpu54.LABELS[device])
            results.put(('\n'.join(lines),ui.TEAL))
        except Exception as exc:
            if not cancel.is_set():results.put((str(exc)[:140],'#963F08'))
    def poll():
        if results.empty():
            window.after(100,poll)
            return
        message,color=results.get()
        result.config(text=message,fg=color)
        for button in [*options,test,apply]:button.config(state='normal')
        test.focus_set()
    def check():
        for button in [*options,test,apply]:button.config(state='disabled')
        result.config(text='Checking the selected mode on this computer...',fg=ui.MUTED)
        threading.Thread(target=run,args=(selected.get(),),daemon=True).start()
        window.after(100,poll)
    test=ui.btn(app,foot,'Test setting',check,'list-checks')
    test.pack(side='left')
    apply=ui.btn(app,foot,'Save setting',save,'save','accent')
    apply.pack(side='right')
    ui.btn(app,foot,'Cancel',close).pack(side='right',padx=8)
    window.protocol('WM_DELETE_WINDOW',close)
    window.bind('<Escape>',close)
    window.grab_set()
    options[gpu54.MODES.index(selected.get())].focus_set()
    return window
