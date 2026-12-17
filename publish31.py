# SPDX-License-Identifier: Apache-2.0
"""Choose how an ungraded lesson reports completion."""
import tkinter as tk
from tkinter import ttk
from scorm31 import Options,VERSIONS,RULES

NAVY='#0c1a2e'
ACCENT='#10685c'
MINT='#88e4cf'
WHITE='#ffffff'
PAGE='#edf3f6'

class Publish:
    def __init__(self,editor):
        self.editor=editor
        self.result=None
        self.win=w=tk.Toplevel(editor.win)
        w.title('Publish to LMS')
        w.transient(editor.win)
        w.configure(bg=WHITE)
        app=editor.app
        head=tk.Frame(w,bg=NAVY,padx=22,pady=15)
        head.pack(fill='x')
        app.label(head,'Publish to LMS',15,True,WHITE).pack(side='left')
        app.label(head,'ZIP PACKAGE',10,True,MINT).pack(side='right')
        body=tk.Frame(w,bg=WHITE,padx=22,pady=16)
        body.pack(fill='both',expand=True)
        app.label(body,'Upload the finished ZIP to your learning platform. The lesson reports completion without a grade.',
                  11,wraplength=415,justify='left').pack(anchor='w',pady=(0,12))
        self.format=tk.StringVar(w,next(iter(VERSIONS)))
        self.rule=tk.StringVar(w,next(iter(RULES)))
        for name,var,items in [('Package format',self.format,VERSIONS),('Completion rule',self.rule,RULES)]:
            app.label(body,name,10,True).pack(anchor='w')
            field=ttk.Combobox(body,textvariable=var,values=list(items),state='readonly',width=38,font=('Segoe UI',11))
            field.pack(fill='x',pady=(4,13))
            if var is self.format:field.focus_set()
        self.hint=app.label(body,'',10,False,ACCENT,wraplength=415,justify='left')
        self.hint.pack(anchor='w',pady=(0,10))
        self.rule.trace_add('write',self.describe)
        self.describe()
        bottom=tk.Frame(w,bg=PAGE,padx=18,pady=12)
        bottom.pack(fill='x')
        app.button(bottom,'Choose ZIP location',self.confirm,ACCENT,WHITE).pack(side='right')
        app.button(bottom,'Cancel',w.destroy,PAGE,NAVY).pack(side='right',padx=6)
        w.bind('<Escape>',lambda e:w.destroy())
        w.grab_set()

    def describe(self,*_):
        text=('Learners can confirm completion after watching the video or reading the transcript.'
              if RULES[self.rule.get()] is None else
              'Each part counts once. Learners can resume later and return to skipped sections.')
        self.hint.config(text=text)

    def confirm(self):
        self.result=Options(VERSIONS[self.format.get()],RULES[self.rule.get()])
        self.win.destroy()
