# SPDX-License-Identifier: Apache-2.0
"""Run a new recording of an existing test without touching the reference run."""
from pathlib import Path
import argparse, tempfile, os
import align_reading, render_v8
from shutil import copyfile

def take(who,recording,output):
    recording=Path(recording).resolve(strict=True)
    output=Path(output).resolve()
    if output.suffix.lower()!='.mp4':raise ValueError('Choose an MP4 output')
    if output.exists():raise FileExistsError(output)
    base=Path.cwd()
    texture,_,wav,_=render_v8.ACTORS[who]
    metadata='build/visual_speech/speech.json' if who=='woman' else 'build/diction.json'
    inputs=[texture,metadata,wav,'portrait08.rs']
    for f in inputs:
        if not Path(f).is_file(): raise FileNotFoundError(f)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        root=Path(folder)
        try:
            for f in inputs:
                (root/f).parent.mkdir(exist_ok=True,parents=True)
                copyfile(base/f,root/f)
            os.chdir(root)
            align_reading.OUT.mkdir(parents=True,exist_ok=True)
            render_v8.OUT.mkdir(parents=True,exist_ok=True)
            align_reading.prepare(who,recording)
            render_v8.render(who,matched=True)
            movie=render_v8.OUT/(who+'_matched.mp4')
            if output.exists():raise FileExistsError(output)
            movie.rename(output)
        finally:
            os.chdir(base)
    print('Saved',output)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('actor',choices=['man','woman'])
    ap.add_argument('recording',type=Path)
    ap.add_argument('output',type=Path)
    args=ap.parse_args()
    take(args.actor,args.recording,args.output)


