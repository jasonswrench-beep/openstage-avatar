# SPDX-License-Identifier: Apache-2.0
"""Exercise private MSI bytes using disposable data and the existing native test harness."""
from pathlib import Path
import runpy,subprocess,sys,time
import audit68
from private68 import BASE,ROOT,link,tools
extracted=BASE/'Inspected'
python=extracted/'Avatar/Runtime/Python/python.exe'
def run(name,args):
    file=BASE/(name+'.log')
    with file.open('wb') as log:
        subprocess.run(args,cwd=ROOT,check=True,stdout=log,stderr=subprocess.STDOUT)
    print('PASS',name,flush=True)
def cancel():
    link.APP=extracted
    link.AVATAR=extracted/'Avatar'
    runpy.run_path(str(ROOT/'qa62_native.py'),run_name='__main__')
def switch():
    audit68.post()
    for name,extra in [('Launch_Avatar.exe',()),('Launch_Author_Avatar.exe',('author_launcher',))]:
        tools.bundle.launcher(ROOT/name,'dev_launcher','stage68',*extra)
        print(name,link.digest(ROOT/name),flush=True)
if __name__=='__main__':
    if '--cancel' in sys.argv:cancel()
    elif '--switch' in sys.argv:switch()
    else:
        audit=BASE/'audit.log'
        deadline=time.monotonic()+650
        while 'PASS 29075 extracted MSI hashes' not in audit.read_text('utf-8-sig',errors='replace'):
            if time.monotonic()>deadline or 'Traceback' in audit.read_text('utf-8-sig',errors='replace'):
                raise RuntimeError('Check inspection log')
            time.sleep(5)
        run('native',[sys.executable,'-B',__file__,'--cancel'])
        run('drop',[sys.executable,'-B','qa65_drop.py','--msi68'])
        run('codec',[python,'-B','-I','qa67_codec.py','--msi68'])
        run('cache',[python,'-B','-I','qa65_media.py','--msi68'])
        print('All test processes exited',flush=True)
