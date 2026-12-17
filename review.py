# SPDX-License-Identifier: Apache-2.0
"""Package two verified local runs into a self-contained, offline review."""
from pathlib import Path
import base64,json,sys
from bench import ROOT,ARCHIVE,sources,sha
def build(first,fast,zero):
    assets=sources(ARCHIVE)
    clips=[]
    a="Not quite. Think about how many people now have to process a message that was only relevant to one of them."
    b=json.loads(assets['B_json'].read_text())['text']
    for title,run,case in [('Archived trial',None,'A'),('New mesh',first,'A'),('New reading',first,'B'),('New mesh at 50 fps',fast,'A'),('New reading at 50 fps',fast,'B'),('New mesh without lead',zero,'A')]:
        if run is None:
            path=assets['control'];fps,frames=25,167
        else:
            manifest=json.loads((run/'manifest.json').read_text())
            if manifest['lead_ms']!=(0 if run==zero else 40) or manifest['still']:raise ValueError("Wrong benchmark variant")
            path=run/(case+'.mp4')
            report=json.loads(path.with_suffix('.json').read_text())
            fps,frames=report['native_fps'],report['frames']
            if fps!=(50 if run==fast else 25) or sha(path)!=report['video_sha256']:raise ValueError('Mismatched output')
        clips.append(dict(title=title,run=run.name if run else 'control',fps=fps,frames=frames,text=a if case=='A' else b,
            jumps=[('how many',1.58),('people',2.04),('of them',5.51)] if case=='A' else [('blue folder',1.06),('Five people',3.28),('changes',7.45)],
            src='data:video/mp4;base64,'+base64.b64encode(path.read_bytes()).decode()))
    page=(ROOT/'review.html.in').read_text(encoding='utf8').replace('__CLIPS__',json.dumps(clips).replace('</','<\\/'))
    output=ROOT/'Harold_Review.html'
    output.write_text(page,encoding='utf8')
    print(output)
if __name__=='__main__':build(*map(Path,sys.argv[1:]))
