# SPDX-License-Identifier: Apache-2.0
"""An Author window owns one private, single-use directory. A complete result/ or batch/ commits."""
import html,json,re,tempfile
from pathlib import Path
import projects27,studio20 as studio
from web30 import vtt_stamp

def checked(folder):
    folder=Path(folder).resolve(strict=True)
    if (not re.fullmatch(r'avatar-\d+-\d+',folder.name) or not folder.is_dir()
            or (folder/'result').exists() or (folder/'batch').exists()):
        raise ValueError('Open a new Avatar session from Author.')
    return folder

def attach(app,folder):
    session=checked(folder)
    path=session/'input.osavatar'
    doc=projects27.open_project(path) if path.exists() else None
    if doc and (doc.job.imported or doc.deck is not None):
        raise ValueError('This session requires a scripted talking avatar.')
    import tkinter as tk
    from tkinter import ttk
    def read_field(filename,maximum):
        path=session/filename
        if not path.exists():return ''
        if path.stat().st_size>maximum:raise ValueError('Slide text exceeds the supported size.')
        return path.read_text('utf8')
    seed=read_field('seed.txt',2_000_000) if not doc else ''
    import clips46
    app.slide_targets=clips46.read_targets(session) if not doc else ()
    app.author_session=session
    # A blank description deliberately entered in Author takes precedence over an old copy.
    description=read_field('description.txt',32000) if (session/'description.txt').exists() else ((doc.description or '') if doc else '')
    app.description=tk.StringVar(app.w,description)
    pane=app.hint.master
    row=tk.Frame(pane,bg=pane['bg'])
    row.pack(fill='x',after=app.hint,pady=(0,8))
    app.label(row,'Video alt text',10,True).pack(side='left',padx=(0,8))
    field=ttk.Entry(row,textvariable=app.description)
    field.pack(fill='x',expand=True)
    app.controls.append(field)
    app.description.trace_add('write',app.update_project)
    app.default_hint='One line per caption. For multiple slides, use Export > Split into clips.'
    if app.slide_targets:
        app.default_hint='One line per caption. Leave a blank line to start the next slide.'
    app.apply_project(doc.job if doc else studio.Job(seed,studio.FIRST_HEAD),None,None,None,doc is None or doc.presenter_ok,description)
    import returns40
    returns40.configure(app,pane,row)
    app.lesson.pack_forget()
    app.author.pack_forget()
    app.make.config(text='Save to Author',command=lambda:app.start(False))
    app.project_menu.entryconfigure('Save project',label='Save to Author',command=app.make.invoke)
    app.w.bind('<Control-s>',lambda e:app.project_shortcut(app.make.invoke))
    app.status.set(('Editing your avatar' if doc.presenter_ok else 'Select a replacement portrait') if doc else 'Choose a talking head and voice')
    if seed:app.status.set('Copied text from the slide')
    import workspace41
    workspace41.linked(app)
    app.text.focus_set()

def render(session,job,notify,cancel,description=None,*,history=None,output=None):
    session=checked(session)
    studio.ensure_active(cancel)
    if description is not None and len(description.encode("utf8"))>32000:raise ValueError("Shorten the video alt text.")
    with tempfile.TemporaryDirectory(dir=session) as tmp:
        ready=Path(tmp)/'ready'
        ready.mkdir()
        import stage44
        if output not in (None,'webm','mp4'):raise ValueError('Unknown video format.')
        if output=='webm' or (output is None and (session/'supports-webm').is_file() and stage44.find(studio.PRESENTERS[job.presenter][1])):
            import transparent43
            take=transparent43.create(job,ready/'clip.webm',notify,cancel)
        else:take=studio.create(job,ready/'clip.mp4',notify,cancel)
        studio.ensure_active(cancel)
        meta=json.loads((take/'timing.json').read_text(encoding='utf8'))
        captions=meta['captions']
        if '\n'.join(c['text'].strip() for c in captions)!=job.script():
            raise ValueError('Captions differ from the script. Please try again.')
        vtt=['WEBVTT\n']
        for c in captions:
            vtt.append(vtt_stamp(c['start'])+' --> '+vtt_stamp(c['end'])+'\n'+html.escape(c['text'],quote=False)+'\n')
        (ready/'clip.vtt').write_text('\n'.join(vtt)+'\n',encoding='utf8',newline='\n')
        (ready/'transcript.txt').write_text(job.script(),encoding='utf8',newline='\n')
        if description is not None:(ready/'description.txt').write_text(description,encoding='utf8',newline='\n')
        projects27.save(ready/'source.osavatar',job,description=description)
        saved=projects27.open_project(ready/'source.osavatar')
        if not saved.presenter_ok or not saved.job.recording or saved.job.script()!=job.script() or saved.description!=description:
            raise ValueError('Could not verify the editable source.')
        studio.ensure_active(cancel)
        # Finish the return even if local recovery storage is unavailable.
        if history is not None:
            import returns40
            try:
                returns40.remember(history,ready/'source.osavatar',saved.revision)
            except (OSError,ValueError) as err:
                ready.rename(session/'result')
                return str(err)
        ready.rename(session/'result')
