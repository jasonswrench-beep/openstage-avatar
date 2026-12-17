# SPDX-License-Identifier: Apache-2.0
"""Offline fitting experiment for centered, straight-on, closed-lip headshots."""
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw
import argparse, numpy as np, json
from scipy import ndimage as ndi,signal
from render_v8 import OUT,render

def gray(im):
    return np.asarray(im.convert('L'),float)
def eyes(im):
    # Use the baseline solely as a grayscale feature template.
    ref=Image.frombytes('RGB',(1200,1490),Path('build/actor.rgb').read_bytes())
    base=gray(ref.resize((600,745)))
    target=gray(im.resize((600,745)))
    def normalize(x):
        hi=x-ndi.gaussian_filter(x,8)
        return hi/np.sqrt(100+ndi.gaussian_filter(hi**2,10))
    base=normalize(base); target=normalize(target)
    found=[]
    for ex,ey in [(236,267),(350,264)]:
        template=base[ey-15:ey+15,ex-31:ex+31]
        area=target[175:356,ex-70:ex+70]
        def corr(kernel):return signal.correlate(area,kernel,mode='valid',method='fft')
        scores=corr(template)/np.sqrt(np.sum(template**2)*(1+signal.correlate(area**2,np.ones_like(template),mode='valid',method='fft')))
        y,x=np.indices(scores.shape)
        penalized=scores-0.00005*(x-39)**2-.000007*(y-80)**2
        i,j=np.unravel_index(np.argmax(penalized),scores.shape)
        if scores[i,j]<.42:raise ValueError('Eye match uncertain. Try a wider headshot with both eyes centered.')
        found.append((int(2*(ex-39+j)),int(2*(190+i)),round(float(scores[i,j]),3)))
    if abs(found[0][1]-found[1][1])>28 or not 193<found[1][0]-found[0][0]<273:
        raise ValueError('Eye geometry outside the supported frontal range')
    return found

def framing(im):
    try:
        return eyes(im),1.
    except ValueError:
        pass
    # A second series uses a much closer camera. Search multiple sizes,
    # scoring both eyes and favoring the calibrated interocular span.
    choices=[]
    for z in (.61,.66,.70,.74,.79):
        trial=im.transform(im.size,Image.Transform.AFFINE,(1/z,0,600-600/z,0,1/z,645-530/z),Image.Resampling.BILINEAR)
        try:
            pair=eyes(trial)
        except ValueError:
            continue
        (lx,ly,lq),(rx,ry,rq)=pair
        quality=min(lq,rq)+.25*(lq+rq)-abs(rx-lx-230)*.0025
        if abs((lx+rx)/2-600)<32 and abs(ly-ry)<20:
            choices.append((quality,z,pair))
    if not choices:raise ValueError('No reliable pair of eyes across scales. Use a straight-on portrait.')
    _,z,pair=max(choices)
    return pair,z

def fit(path,dest):
    dest=Path(dest);dest.mkdir(exist_ok=True,parents=True)
    with Image.open(path) as src:
        im=ImageOps.exif_transpose(src).convert('RGB')
        if not .72<=im.width/im.height<=.90 or im.width<560:
            raise ValueError('Expected a centered portrait near 4:5, at least 560 px wide')
        im=ImageOps.fit(im,(1200,1490),method=Image.Resampling.LANCZOS)
    original=im
    ((lx,ly,lq),(rx,ry,rq)),zoom=framing(im)
    if zoom!=1.:
        im=im.transform(im.size,Image.Transform.AFFINE,(1/zoom,0,600-600/zoom,0,1/zoom,645-530/zoom),Image.Resampling.BICUBIC)
    span=rx-lx
    cx=int((lx+rx)/2); cy=int((ly+ry)/2)
    r,g,b=np.asarray(im,float).transpose(2,0,1)
    lum=.32*r+.55*g+.13*b
    y0,y1=cy+int(span*.89),cy+int(span*1.45)
    x0=cx-172
    roi=np.s_[y0:y1,x0:x0+344]
    # A lip seam is a narrow shadow surrounded by relatively red pixels.
    m=lum[roi]
    red=(r[roi]-g[roi])/(r[roi]+g[roi]+30)
    score=ndi.gaussian_filter(m,(8,4))-ndi.gaussian_filter(m,(1.3,2))
    score+=102*(ndi.gaussian_filter(red,(9,8))-np.median(red))
    row=ndi.gaussian_filter1d(score[:,114:230].mean(1),1.3)
    mid=int(np.argmax(row))
    if row[mid]<7 or not 8<mid<len(row)-8:raise ValueError('No confident closed lip seam')
    # Track the seam from the center in both directions with a curvature penalty.
    ys=np.arange(len(row)); curve=np.zeros(344)
    for sign in [-1,1]:
        prev=mid
        for i in range(172):
            j=172+i*sign
            val=score[:,j]-.95*(ys-prev)**2-.017*(ys-mid)**2
            prev=int(np.argmax(val))
            curve[j]=prev
    curve=ndi.gaussian_filter1d(curve,3)
    strength=ndi.gaussian_filter1d(score[np.rint(curve).astype(int),np.arange(344)],5)
    mask=ndi.binary_closing(strength>max(5.,np.median(strength[125:219])*.26),iterations=11)
    runs=ndi.find_objects(ndi.label(mask)[0])
    runs=[s[0] for s in runs if s[0].start<185 and s[0].stop>158]
    if not runs:raise ValueError('Disconnected mouth contour')
    region=runs[0]
    center=int(np.clip((region.start+region.stop)/2,147,197))
    width=np.clip((region.stop-region.start)/2,span*.35,span*.48)
    mx=x0+center; my=y0+curve[center]
    if not 205<my-cy<325:raise ValueError('Mouth too far from expected position')
    # Register the camera with a uniform scale. Keep head proportions intact.
    scale=float(np.clip(262/(my-cy),.87,1.10))
    X=lambda x:(x-mx)*scale+589
    Y=lambda y:(y-my)*scale+796
    chin_profile=ndi.gaussian_filter1d(lum[:,mx-48:mx+48].mean(1),7)
    search=np.arange(int(my+112/scale),int(my+209/scale))
    edge=-np.gradient(chin_profile)[search]-.00032*(Y(search)-957)**2
    chin=Y(search[np.argmax(edge)])
    dx=np.arange(-120,121,6)
    loc=center+np.clip(dx/scale,-width,width)
    seam=Y(np.interp(loc,np.arange(344),curve)+y0)
    if np.max(abs(seam-796))>29:raise ValueError('Lip seam too steep')
    half=float(np.clip(width*scale*.93,74,108))
    profile=np.r_[X(lx),Y(ly),X(rx),Y(ry),half,chin,seam]
    if not (475<Y(ly)<600 and 475<Y(ry)<600):raise ValueError('Eye height outside rig')
    mx=600+(mx-600)/zoom
    my=645+(my-530)/zoom if zoom!=1. else my
    scale*=zoom
    base=original.transform(im.size,Image.Transform.AFFINE,(1/scale,0,mx-589/scale,0,1/scale,my-796/scale),Image.Resampling.BICUBIC)
    # Extend only the unused outer margin when the registration zooms out.
    a=np.array(base)
    bounds=[]
    for axis,origin,offset,n in [(0,my,796,1490),(1,mx,589,1200)]:
        indices=np.arange(n)
        indices=np.clip(indices,max(0,int(np.ceil(offset-origin*scale))+1),min(n-1,int(offset+(n-origin)*scale)-2))
        bounds.append((int(indices[0]),int(indices[-1])))
        a=np.take(a,indices,axis=axis)
    # Keep the visible movie strictly inside the real source. Leave
    # clearance for camera movement, head rotation and breathing.
    (t,b),(l,r)=bounds
    half_view=int(min(550,590-l,r-590,(628-t)/1.24,(b-628)/1.24)-32)
    if half_view<263:raise ValueError('Insufficient image area around the face')
    crop=None
    if zoom==1 and half_view>=450:
        cw=int(min(590-l,r-590,(b-t)/2.48)-32)//10*20
        ch=round(cw*1.24/2)*2
        crop=[cw,ch,590-cw//2,(t+b-ch)//2]
    else:
        cw=half_view//10*20
        ch=round(cw*1.24/2)*2
        crop=[cw,ch,590-cw//2,628-ch//2]
    cw,ch,x0,y0=crop
    if min(x0-l,r-x0-cw,y0-t,b-y0-ch)<24:raise ValueError('Camera margin too small')
    (dest/'skin.rgb').write_bytes(a.tobytes())
    np.savetxt(dest/'profile.txt',profile,fmt='%.4f')
    report=dict(crop=crop,zoom=zoom,source=Path(path).name,eye_scores=[lq,rq],eyes=profile[:4].round(1).tolist(),lip_half_width=round(half,2),chin=round(float(chin),2),scale=round(scale,4))
    (dest/'fit.json').write_text(json.dumps(report,indent=2))
    overlay=Image.fromarray(a);d=ImageDraw.Draw(overlay)
    for ex,ey in profile[:4].reshape(2,2):d.ellipse((ex-17,ey-17,ex+17,ey+17),outline='#4bffd7',width=3)
    d.line([(589+x,y) for x,y in zip(dx,seam) if abs(x)<=half],fill='#4bffd7',width=3)
    d.line((554,chin,624,chin),fill='#4bffd7',width=4)
    overlay.crop((269,385,909,1025)).resize((360,360)).save(dest/'landmarks.png')
    return report

def sample(photo,folder,start=48,end=249):
    folder=Path(folder)
    info=fit(photo,folder)
    print(info,flush=True)
    render('man',custom=(folder/'skin.rgb',folder/'profile.txt',folder/'preview.mp4'),start=start,end=end,crop=info["crop"])

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('image',type=Path)
    ap.add_argument('folder',type=Path)
    ap.add_argument('--inspect',action='store_true')
    args=ap.parse_args()
    if args.folder.exists() and any(args.folder.iterdir()):ap.error('Use a new folder to keep earlier results intact')
    if args.inspect:print(fit(args.image,args.folder))
    else:sample(args.image,args.folder)




