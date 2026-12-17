# SPDX-License-Identifier: Apache-2.0
"""Read two decoded videos and measure the movement visible in the rendered beard."""
from pathlib import Path
import json,subprocess,sys
import numpy as np

def measure(path):
    raw = subprocess.check_output(['ffmpeg','-v','error','-i',path,'-an','-vf',
        'crop=136:184:192:280,format=gray','-f','rawvideo','-'])
    strip = np.frombuffer(raw,np.uint8).reshape(-1,184,136).astype(float)
    def centroid(a):
        return np.sum(a*np.arange(a.shape[1]),axis=1)/np.maximum(a.sum(axis=1),1e-9)
    nose = strip[:,21:45,55:86].mean(axis=2)
    bridge = 301 + centroid(np.exp(-(nose-nose.min(axis=1)[:,None])/6.))
    def fall(lo,hi,first,last):
        col=strip[:,lo-280:hi-280,first:last].mean(axis=2)
        diff=(col[:,:-4]-col[:,4:]).clip(0)
        return lo+2+centroid(diff**4)
    central=fall(414,462,53,86)-bridge
    left=fall(389,448,13,34)-bridge
    right=fall(389,448,103,122)-bridge
    initial=np.median(central[2:16])
    print(path,'initial nose/chin distance',round(initial,2))
    print('relative chin movement',np.round(np.percentile(central-initial,[5,50,90,99,100]),2))
    for name,start,end in [('please',25,39),('folder',82,99),('five',178,193),('draft',281,299),('choose',362,379),('make',439,455)]:
        print(name,round(max(central[start:end])-initial,2),round(max(left[start:end])-np.median(left[:16]),2),round(max(right[start:end])-np.median(right[:16]),2))
    return central-initial

if __name__=='__main__':
    for item in sys.argv[1:]:
        measure(item)
