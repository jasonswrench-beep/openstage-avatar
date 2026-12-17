# SPDX-License-Identifier: Apache-2.0
"""Local portrait registration. All landmarks are in oriented source pixels."""
from pathlib import Path
import workspace77
from uuid import uuid4
from dataclasses import dataclass
import json
import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage as ndi, signal

ROOT = Path(__file__).resolve().parent
LABELS = ('Left pupil', 'Right pupil', 'Left lip corner', 'Center of lip line',
          'Right lip corner', 'Bottom of chin')
SIZE = (1200, 1490)

def load_photo(path):
    with Image.open(path) as src:
        if src.format not in ('PNG','JPEG','WEBP') or getattr(src,'is_animated',False):
            raise ValueError('Choose a still JPEG, PNG or WebP portrait.')
        if src.width*src.height > 40000000 or min(src.size)<480:
            raise ValueError('Choose a photo at least 480 pixels on each side and under 40 megapixels.')
        im = ImageOps.exif_transpose(src)
        if 'A' in im.getbands() or 'transparency' in im.info:
            rgba = im.convert('RGBA')
            bg = Image.new('RGB',im.size,(233,238,241))
            bg.paste(rgba, mask=rgba.getchannel('A'))
            if rgba.getchannel('A').getextrema()[0]<255:bg.portrait_rgba=rgba
            return bg
        return im.convert('RGB')

def contrast(a):
    a = np.asarray(a,dtype=np.float32)
    hi = a-ndi.gaussian_filter(a,4)
    return hi / np.sqrt(64+ndi.gaussian_filter(hi**2,5))

def suggest(im):
    """Paired eye templates seed editable landmarks. Never accept a fit automatically."""
    refs=[]
    for path,eyes in [(ROOT/'build/v23/neutral/skin.rgb',((473,558),(693,549))),
                      (ROOT/'build/actor.rgb',((473,534),(701,528)))]:
        if path.is_file():
            base=Image.frombytes('RGB',SIZE,path.read_bytes()).convert('L')
            refs.append([contrast(base.crop((x-60,y-32,x+60,y+32)).resize((30,16))) for x,y in eyes])
    if not refs:
        # Stock eye positions provide initial suggestions when developer portraits are absent.
        import stock29
        for slug in ('stock-09','stock-03','stock-06','stock-13'):
            folder=stock29.ROOT/'Catalog'/slug
            try:
                stock29.check_folder(folder)
                left,y,right,z=map(round,stock29.read(folder/'fit.json')['eyes'])
                base=Image.frombytes('RGB',SIZE,(folder/'skin.rgb').read_bytes()).convert('L')
                refs.append([contrast(base.crop((x-60,t-32,x+60,t+32)).resize((30,16)))
                             for x,t in ((left,y),(right,z))])
            except (ValueError,TypeError,KeyError,OSError):continue
    if not refs:return []
    # Search both eyes together. A single eyebrow or glasses frame cannot win on its own.
    best=None
    gray=im.convert('L')
    for width in (182,222,273,290,335,411,505):
        z=width/im.width
        height=min(round(im.height*z),610)
        a=contrast(gray.resize((width,height),box=(0,0,im.width,min(im.height,height/z))))
        y0=max(0,int(height*.12)-8)
        area=a[y0:min(height-42,int(height*.50)+8)]
        if area.shape[0]<32: continue
        corr=lambda k:signal.correlate(area,k,mode='valid',method='fft')
        norm=np.sqrt(1+np.maximum(0,signal.correlate(area**2,np.ones((16,30),np.float32),mode='valid',method='fft')))
        for pair in refs:
            l,r=[corr(k)/(norm*np.sqrt(np.sum(k*k)+1)) for k in pair]
            peaks=np.argwhere((l==ndi.maximum_filter(l,size=11)) & (l>.29))
            for i,j in peaks:
                top=max(0,i-5)
                patch=r[top:i+6,j+47:j+65]
                if not patch.size: continue
                dy,dx=np.unravel_index(patch.argmax(),patch.shape)
                k,m=top+dy,j+47+dx
                quality=min(l[i,j],r[k,m])
                if quality<.29: continue
                score=quality+.22*(l[i,j]+r[k,m])-.004*abs(m-j-55)-.005*abs(k-i)-.18*abs((j+m+30)/width-1)
                if best is None or score>best[0]:
                    best=(score, np.array([[j+15,i+y0+8],[m+15,k+y0+8]],float)/z)
    if best is None or best[0]<.47: return []
    eyes=best[1]
    span=eyes[1,0]-eyes[0,0]
    cx,cy=eyes.mean(axis=0)
    result=eyes.tolist()
    # Find the dark seam using local contrast and red chroma.
    if cy+1.48*span>=im.height: return result
    box=(cx-.64*span,cy+.85*span,cx+.64*span,cy+1.48*span)
    if box[0]<0 or box[2]>im.width: return result
    rgb=np.asarray(im.resize((256,126),box=box),float)
    lum=rgb@np.array([.3,.59,.11])
    red=(rgb[:,:,0]-rgb[:,:,1])/(rgb[:,:,0]+rgb[:,:,1]+30)
    score=ndi.gaussian_filter(lum,(7,4))-ndi.gaussian_filter(lum,(1,2))
    score+=80*(ndi.gaussian_filter(red,(7,7))-np.median(red))
    row=ndi.gaussian_filter1d(score[:,88:168].mean(1),1.5)
    mid=int(row.argmax())
    if not 8<mid<118 or row[mid]<6: return result
    sy=np.indices(score.shape)[0]
    line=ndi.gaussian_filter1d((score-.045*(sy-mid)**2).argmax(0).astype(float),3)
    power=ndi.gaussian_filter1d(score[line.round().astype(int),np.arange(256)],4)
    mask=ndi.binary_closing(power>max(5,.24*np.median(power[98:158])),iterations=9)
    runs=[q[0] for q in ndi.find_objects(ndi.label(mask)[0]) if q[0].start<128<q[0].stop]
    if not runs: return result
    a,b=runs[0].start+4,runs[0].stop-5
    if not 118<=b-a<=218: return result
    for x in (a,(a+b)//2,b):
        result.append([float(box[0]+x*span/200),float(box[1]+line[x]*span/200)])
    mx,my=result[3]
    if my+span*.94>=im.height: return result
    chin=np.asarray(im.convert('L').resize((60,100),box=(mx-.16*span,my+.44*span,mx+.16*span,my+.94*span)),float)
    edge=-np.gradient(ndi.gaussian_filter1d(chin.mean(1),4))-.001*(np.arange(100)-50)**2
    result.append([mx,my+(.44+int(edge.argmax())/200)*span])
    return result

def geometry(size,points):
    if len(points)!=6: raise ValueError('Place all six markers.')
    p=np.asarray(points,float)
    if p.shape!=(6,2) or not np.isfinite(p).all() or (p<0).any() or (p>=size).any():
        raise ValueError('Keep the markers inside the photo.')
    l,r,a,c,b,chin=p
    span=r[0]-l[0]
    if span<100 or abs(l[1]-r[1])>.14*span:
        raise ValueError('Check pupil order and tilt. Use a closer, front-facing portrait.')
    scale=220/span
    q=(p-c)*scale+[589,796]
    l,r,a,c,b,chin=q
    if not (450<l[0]<518 and 480<l[1]<591 and 480<r[1]<591):
        raise ValueError('Check pupils and lip center. Use a straight-on face.')
    if not (65<c[0]-a[0]<119 and 65<b[0]-c[0]<119 and
            abs(a[0]+b[0]-2*c[0])<27 and max(abs(a[1]-796),abs(b[1]-796))<28):
        raise ValueError('Place both corners and the center along the closed lip line.')
    if not (900<chin[1]<1002 and abs(chin[0]-589)<54):
        raise ValueError('Place the chin marker where the chin meets the neck.')
    left,top=np.maximum([0,0],np.ceil(c-p[3]*scale+32)).astype(int)
    right,bottom=np.minimum(SIZE,np.floor(c+(size-p[3])*scale-32)).astype(int)
    # Keep the head centered and leave enough room for rotation and breathing.
    for w in range(1060,639,-10):
        h=2*round(w*1490/2400)
        x=590-w//2
        y=max(int(top),min(round(796-h*.615),int(bottom)-h))
        if x>=left and x+w<=right and y+h<=bottom and y<min(l[1],r[1])-190 and y+h>chin[1]+50:
            return q,float(scale),[x,y,w,h]
    raise ValueError('Use a wider photo with space above the eyes, below the chin and on both sides.')

@dataclass
class Portrait:
    texture: Image.Image
    profile: np.ndarray
    info: dict
    full: bytes|None=None

    def framed(self):
        w,h,x,y=self.info['crop']
        return self.texture.crop((x,y,x+w,y+h))

def fit(im,points):
    q,scale,(x,y,w,h)=geometry(im.size,points)
    mx,my=points[3]
    tex=im.transform(SIZE,Image.Transform.AFFINE,(1/scale,0,mx-589/scale,0,1/scale,my-796/scale),Image.Resampling.BICUBIC)
    # Anchor a local dark-line search at all three mouth markers.
    a,c,b=q[2:5]
    dx=np.arange(-120,121,6)
    xs=np.clip(589+dx,a[0],b[0])
    seed=np.interp(xs,[a[0],589,b[0]],[a[1],796,b[1]])
    band=np.asarray(tex.crop((460,750,720,842)).convert('L'),float)
    darkness=ndi.gaussian_filter(band,(6,4))-ndi.gaussian_filter(band,(1,2))
    offsets=np.arange(-5,6)[:,None]
    values=ndi.map_coordinates(darkness,[seed+offsets-750,np.broadcast_to(xs-460,(11,41))],order=1)
    correction=ndi.gaussian_filter1d(offsets[:,0][np.argmax(values-.7*offsets**2,axis=0)].astype(float),.9)
    seam=seed+correction*np.minimum(1,np.minimum(abs(xs-589),np.minimum(xs-a[0],b[0]-xs))/12)
    profile=np.r_[q[:2].flatten(),max(65,(b[0]-a[0])*.48),q[5,1],seam]
    info=dict(crop=[w,h,x,y],motion='soft-neutral',scale=scale,eyes=profile[:4].tolist(),
              chin=float(profile[5]),lip_half_width=float(profile[4]),size=list(im.size),
              points=np.asarray(points).tolist())
    return Portrait(tex,profile,info)

def catalog(root):
    found={}
    for file in sorted(root.glob('portrait-*/fit.json')):
        try:
            d=file.parent
            name=json.loads(file.read_text(encoding='utf8'))['name']
            if not isinstance(name,str) or not name.strip() or len(name)>30 or not name.isprintable(): continue
            if (d/'skin.rgb').stat().st_size==1200*1490*3 and (d/'profile.txt').is_file():
                found[name]=('man',d)
        except (OSError,TypeError,ValueError,KeyError):
            continue
    return dict(sorted(found.items(),key=lambda item:item[0].casefold()))

def save(root,name,portrait,existing):
    name=' '.join(name.split())
    if not 1<=len(name)<=30: raise ValueError('Enter a presenter name of 1 to 30 characters.')
    if name.casefold() in {n.casefold() for n in [*existing,*catalog(root)]}:
        raise ValueError('This name is in use. Choose another name.')
    root.mkdir(parents=True,exist_ok=True)
    dest=root/('portrait-'+uuid4().hex)
    with workspace77.staging(root,workspace77.IMPORT) as tmp:
        stage=Path(tmp)/'ready'
        stage.mkdir()
        (stage/'skin.rgb').write_bytes(portrait.texture.tobytes())
        np.savetxt(stage/'profile.txt',portrait.profile,fmt='%.4f')
        info=dict(portrait.info,name=name)
        info.pop('full_sha256',None)
        if portrait.full is not None:
            import stage44,hashlib
            info['full_sha256']=hashlib.sha256(portrait.full).hexdigest()
            stage44.validate(portrait.full,info)
            (stage/stage44.FULL).write_bytes(portrait.full)
        (stage/'fit.json').write_text(json.dumps(info,indent=2,allow_nan=False),encoding='utf8')
        stage.rename(dest)
    return name,dest
