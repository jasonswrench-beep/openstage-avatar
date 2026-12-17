"""Save only the private Author changes locally and verify that the complete patch applies to main."""
import subprocess as sp
from private69 import HOST, ROOT, BASE, link
MAIN='04d8cb3ad85ddefa78f8c50fd903d828887cf2cc'
LIVE=ROOT.parent/'openstage-author'
def git(*args, folder=HOST):
    return sp.check_output(['git',*args],cwd=folder)
if __name__=='__main__':
    if git('rev-parse','HEAD',folder=LIVE).decode().strip()!=MAIN:raise ValueError('Check current main first')
    if git('status','--porcelain'):raise ValueError('Commit selected private changes first')
    merge=BASE/'Author69-merge.patch'
    target=BASE/'Author69-private.patch'
    if not merge.exists():merge.write_bytes(target.read_bytes())
    new=git('diff','--binary','--full-index',MAIN,'HEAD')
    pending=BASE/'Author69-pending.patch'
    pending.write_bytes(new)
    git('apply','--check','--whitespace=nowarn',str(pending),folder=LIVE)
    pending.replace(target)
    bundle=BASE/'Author69-private.bundle'
    git('bundle','create',str(bundle),MAIN+'..HEAD')
    git('bundle','verify',str(bundle),folder=LIVE)
    print('Checked direct patch and local Git bundle for',git('rev-parse','HEAD').decode().strip())
    print('Patch',link.digest(target),'bundle',link.digest(bundle))
    print('Main status',git('status','--porcelain',folder=LIVE).decode().strip() or 'clean')
