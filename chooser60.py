# SPDX-License-Identifier: Apache-2.0
"""Common selection dialog controls for Avatar."""
import tkinter as tk
from tkinter import ttk
import workspace41 as ui
import suite57 as suite


def header(win,app,title,icon):
    win.configure(bg=suite.PAGE)
    bar=tk.Frame(win,bg=suite.SHELL,padx=18,pady=11)
    bar.pack(fill='x')
    tk.Label(bar,text=title,image=ui.icon(app,icon,suite.ON_SHELL,22,9),compound='left',
             bg=suite.SHELL,fg=suite.WHITE,font=(suite.FONT,14,'bold')).pack(side='left')
    return bar


def filters(win,query,group,choices,caption):
    band=tk.Frame(win,bg=suite.WHITE,padx=18,pady=12)
    band.pack(fill='x')
    def label(text):
        tk.Label(band,text=text,bg=suite.WHITE,fg=suite.TEXT,font=(suite.FONT,10,'bold')).pack(side='left')
    label('Search')
    entry=ttk.Entry(band,textvariable=query,width=10,font=(suite.FONT,11))
    entry.pack(side='left',fill='x',expand=True,padx=(8,18),ipady=3)
    label(caption)
    box=ttk.Combobox(band,textvariable=group,values=choices,state='readonly',width=max(map(len,choices))+2,
                     font=(suite.FONT,11))
    box.pack(side='left',padx=(8,0),ipady=3)
    def focus(event):
        entry.focus_set()
        entry.selection_range(0,'end')
        return 'break'
    win.bind('<Control-f>',focus)
    tk.Frame(win,bg=suite.LINE,height=1).pack(fill='x')
    return entry


def footer(win):
    bar=tk.Frame(win,bg=suite.WHITE,padx=16,pady=11)
    bar.pack(side='bottom',fill='x')
    tk.Frame(win,bg=suite.LINE,height=1).pack(side='bottom',fill='x')
    return bar


def present(win,focus,width=None,height=None):
    win.update_idletasks()
    # Withdrawn windows can still report their minimum size until first shown.
    w=min(width or win.winfo_reqwidth(),win.winfo_screenwidth()-48)
    h=min(height or win.winfo_reqheight(),win.winfo_screenheight()-94)
    owner=win.master
    x=owner.winfo_rootx()+(owner.winfo_width()-w)//2
    y=owner.winfo_rooty()+(owner.winfo_height()-h)//2
    position=f'+{x}+{y}' if owner.winfo_ismapped() and x>=0 and y>=0 else ''
    win.geometry(f'{w}x{h}{position}')
    win.deiconify()
    win.grab_set()
    focus.focus_set()
