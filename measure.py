# SPDX-License-Identifier: Apache-2.0
"""Measure media playback and changes in a fixed mouth rectangle on the encoded clips."""
import json,sys,subprocess
from pathlib import Path
import numpy as np
from bench import ARCHIVE,sources,save
from motion import audio
def measure(path,wav):
    def decode(*flags):return subprocess.check_output(['ffmpeg','-v','error','-i',path,*flags,'-'])
    src,hz=audio(wav)
    y=np.frombuffer(decode('-vn','-ac','1','-ar',str(hz),'-f','f32le'),'<f4')
    # Cross-correlate start and end independently to detect mux offsets.
    lag=[]
    for i in (int(hz*.25),len(src)-int(hz*1.4)):
        reference=src[i:i+hz:4]
        area=y[i-hz//10:i+hz+hz//10:4].astype(float)
        lag.append(float(round(1000*(int(np.argmax(np.correlate(area,reference,'valid')))*4-hz//10)/hz,3)))
    roi=np.frombuffer(decode('-an','-vf','crop=132:70:196:316,format=gray','-f','rawvideo'),np.uint8).reshape(-1,70,132).astype(float)
    diff=abs(np.diff(roi,axis=0)).mean((1,2))
    return dict(frames=len(roi),wav_offset_ms=lag,mean_pixel_delta=round(float(diff.mean()),2),p95_pixel_delta=round(float(np.percentile(diff,95)),2),
                largest_transition=int(diff.argmax()),of_them_delta=round(float(diff[146]),2) if len(roi)<170 else None)
def main(folder):
    assets=sources(ARCHIVE)
    if json.loads((folder/'manifest.json').read_text())['fps']!=25:raise ValueError('Use 25 fps benchmark')
    metrics={k:measure(path,assets[s+'_wav']) for k,path,s in [('control',assets['control'],'A'),('A',folder/'A.mp4','A'),('B',folder/'B.mp4','B')]}
    print(json.dumps(metrics,indent=2));save(folder/'comparison.json',metrics)
if __name__=='__main__':main(Path(sys.argv[1]))
