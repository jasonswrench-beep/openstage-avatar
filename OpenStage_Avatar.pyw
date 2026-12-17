# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import runtime34
import os,sys,tkinter as tk
from tkinter import messagebox

host=sys.argv[1:2]==['--author']
selected=Path(sys.argv[1]).absolute() if len(sys.argv)>1 and sys.argv[1] else None
os.chdir(Path(__file__).resolve().parent)
if sys.platform=='win32':
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('OpenStage.Avatar')
root=tk.Tk()
root.withdraw()
try:
    import media65,recovery66
    session_lease=recovery66.attach(sys.argv[2]) if host else None
    if runtime34.PACKAGED:
        import workspace77
        skipped=[]
        media65.startup(runtime34.CACHE,lambda:skipped.append('media'))
        for check,args in ((recovery66.sweep_portraits,(runtime34.CACHE/'PortraitSessions',)),
                           (workspace77.sweep,(runtime34.DATA/'Presenters',workspace77.IMPORT)),
                           (recovery66.maintain,(runtime34.CACHE/'recovery',))):
            try:
                if check(*args) is False:skipped.append('temporary')
            except (OSError,ValueError):skipped.append('temporary')
        if skipped:
            messagebox.showwarning('Avatar recovery','Some cached or temporary files could not be protected or removed. Close other Avatar windows and restart to try again. Check the Avatar data folder if this continues.',parent=root)
    from avatar20 import Window
    if host and (Path(sys.argv[2])/'scripts.json').is_file():
        import scripts48
        window=scripts48.Editor(root,sys.argv[2])
    else:
        window=Window(root)
        if host:
            import bridge32
            bridge32.attach(window,sys.argv[2])
except Exception as error:
    messagebox.showerror('OpenStage Avatar',str(error))
    root.destroy()
    raise SystemExit(1)
else:
    root.deiconify()
    if not host:
        import setup57
        setup57.launch(window,selected)
    root.mainloop()
