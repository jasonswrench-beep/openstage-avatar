# SPDX-License-Identifier: Apache-2.0
"""Separate private staging root. Never modify Phase 65's review copy."""
import json,sys
import private65 as tools
from private65 import bundle,link
BASE=tools.BASE=bundle.ROOT/'build/v66'
PREVIEW=tools.PREVIEW=bundle.OUT=link.PREVIEW=BASE/'WindowsPreview'
bundle.RUNTIME=PREVIEW/'Runtime'
link.QA=BASE
link.APP=BASE/'OpenStage Author'
link.AVATAR=link.APP/'Avatar'
tools.RECORD=BASE/'Avatar-content.json'

def posttest():
    data=json.loads((BASE/'Combined-content.json').read_bytes())
    tools.diff(data,tools.snapshot(link.APP))
    print('Verified all',len(data),'files against the combined content manifest.')

def shortcuts():
    posttest()
    for name,extra in [('Launch_Avatar.exe',()),('Launch_Author_Avatar.exe',('author_launcher',))]:
        bundle.launcher(bundle.ROOT/name,'dev_launcher','stage66',*extra)

if __name__=='__main__':
    for name in sys.argv[1:]:
        {'prepare':tools.prepare,'freeze':tools.freeze,'stage':tools.stage,'build':link.build,
         'verify':tools.verify,'posttest':posttest,'shortcuts':shortcuts}[name]()
