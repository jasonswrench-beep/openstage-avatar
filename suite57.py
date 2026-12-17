# SPDX-License-Identifier: Apache-2.0
"""OpenStage suite controls. Color roles follow Author's design/openstage-ui.css."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk

SHELL='#0D1B30'
HOVER='#1C2D49'
QUIET='#B9C4D4'
WHITE='#FFFFFF'
TEXT='#192A43'
MUTED='#5A6980'
PAGE='#EEF1F5'
SOFT='#F7F9FC'
LINE='#DCE3EB'
EDGE='#7A8699'
FOCUS='#0B3FB3'
WARNING='#8B5918'
DANGER='#B44248'
ON_SHELL='#61EBF6'
ACTION='#00697E'
DARK='#005367'
TINT='#DFF5FA'
FONT='Segoe UI'
BRAND=Path(__file__).resolve().parent/'branding'


def mark(app, size=32):
    key=('app',size)
    if key not in app.art:
        app.art[key]=tk.PhotoImage(master=app.w,file=str(BRAND/f'{size}x{size}.png'))
    return app.art[key]


def brand(app, parent):
    tk.Label(parent,image=mark(app),bg=SHELL,bd=0).pack(side='left',padx=(0,8))
    tk.Label(parent,text='OpenStage',font=(FONT,14,'bold'),bg=SHELL,fg=WHITE,padx=0).pack(side='left')
    tk.Label(parent,text='Avatar',font=(FONT,14),bg=SHELL,fg=ON_SHELL,padx=0).pack(side='left',padx=(4,12))


def surface(app, fill, edge, radius=6, ring=None):
    """Stretch the center only. Preserve the corners and focus outline at every width."""
    key=(fill,edge,radius,ring)
    if key in app.art:return app.art[key]
    inset=2 if ring else 0
    def rect(n,r,bg,stroke):
        size=24-2*n
        return (f'<rect x="{n+.5}" y="{n+.5}" width="{size-1}" height="{size-1}" '
                f'rx="{r}" fill="{bg}" stroke="{stroke}"/>')
    body=rect(0,radius,WHITE,ring) if ring else ''
    body+=rect(inset,radius-inset,fill,edge)
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24">{body}</svg>'
    app.art[key]=tk.PhotoImage(master=app.w,data=svg,format='svg')
    return app.art[key]


def install(app):
    w=app.w
    w.iconphoto(True,*(mark(app,size) for size in (32,16,24,48,64,128,256)))
    style=ttk.Style(w)
    if style.theme_use()!='clam':style.theme_use('clam')
    # Button, label, pointer hover and border colors.
    roles={
        'shell':(SHELL,WHITE,HOVER,SHELL),
        'search':(HOVER,WHITE,'#2A4263','#546680'),
        'primary':(ON_SHELL,SHELL,'#9BF2FA',ON_SHELL),
        'accent':(ACTION,WHITE,DARK,ACTION),
        'plain':(WHITE,TEXT,SOFT,EDGE),
        'link':(WHITE,ACTION,TINT,WHITE),
        'danger':('#FBE7E8',DANGER,'#FAD5D7',DANGER)}
    # Older development machines may have Tk 8.6 without an SVG loader.
    try:surface(app,WHITE,LINE,8)
    except tk.TclError:app.rounded=False
    else:app.rounded=True
    for kind,(fill,fg,hover,edge) in roles.items():
        name=kind+'.Avatar.TButton'
        dark=kind in ('search','shell')
        outside=SHELL if dark or kind=='primary' else WHITE
        style.configure(name,background=outside if app.rounded else fill,foreground=fg,bordercolor=edge,anchor='center',width=0,
                        padding=(10,7),font=(FONT,10,'bold' if kind in ('accent','primary') else 'normal'))
        style.map(name,foreground=[('disabled',QUIET if dark else MUTED)],
                  background=[('active',outside if app.rounded else hover)],bordercolor=[('focus',FOCUS)])
        if not app.rounded:continue
        element='Avatar.'+kind+'.surface'
        if element not in style.element_names():
            style.element_create(element,'image',surface(app,fill,edge),
                ('disabled',surface(app,HOVER if dark else SOFT,LINE if not dark else HOVER)),
                ('focus',surface(app,fill,edge,ring=ON_SHELL if dark else FOCUS)),
                ('pressed',surface(app,hover,hover)),('active',surface(app,hover,hover if fill==edge else edge)),
                border=9,padding=0,sticky='nsew')
        style.layout(name,[(element,dict(sticky='nsew',children=[
            ('Button.padding',dict(sticky='nsew',children=[('Button.label',dict(sticky='nsew'))]))]))])
    if app.rounded:
        name='Avatar.panel'
        if name not in style.element_names():
            style.element_create(name,'image',surface(app,WHITE,LINE,8),border=9,padding=0,sticky='nsew')
        style.configure('Avatar.TFrame',background=PAGE)
        style.layout('Avatar.TFrame',[(name,dict(sticky='nsew'))])
    app.roles=roles


class Panel(ttk.Frame):
    def __getitem__(self,key):
        if key=='bg':return WHITE
        return super().__getitem__(key)


class Button(ttk.Button):
    def __getitem__(self,key):
        value=super().__getitem__(key)
        return str(value) if key=='state' else value
