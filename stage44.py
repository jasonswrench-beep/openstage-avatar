# SPDX-License-Identifier: Apache-2.0
"""Keep the registered face and full transparent presenter separate."""
import hashlib,json,os
from pathlib import Path
from PIL import Image
from functools import lru_cache

ROOT=Path(__file__).resolve().parent/'Stock'
SIZE=(1200,1490)
BG=(233,238,241)
def layout(info):
    w,h=info['size']
    factor=min(1140/w,1450/h)
    if 'full_sha256' in info:factor=min(factor,info['scale']*.998)
    width,height=round(w*factor),round(h*factor)
    left,top=(SIZE[0]-width)//2,SIZE[1]-height
    x,y=info['points'][3]
    z=info['scale']
    sx,sy=width/w/z,height/h/z
    return (width,height,left,top),(sx,sy,left+(x+.5)*width/w-589.5*sx,top+(y+.5)*height/h-796.5*sy)

FULL='full.rgba'
LENGTH=SIZE[0]*SIZE[1]*4

def check_layout(info):
    (w,h,x,y),(sx,sy,ox,oy)=layout(info)
    if min(sx,sy)<.35 or max(sx,sy)>1 or not (
            1<380*sx+ox<800*sx+ox<1199 and 1<688*sy+oy<928*sy+oy<1489):
        raise ValueError('Face too small or too close to the edge for full framing. Try a closer photo.')
    return w,h,x,y

def prepare(rgba,info):
    # Apply the same registration as the full stock frame, preserving the original silhouette.
    if list(rgba.size)!=info['size']:raise ValueError('Portrait dimensions changed.')
    w,h,x,y=check_layout(dict(info,full_sha256=''))
    tile=rgba.resize((w,h),Image.Resampling.LANCZOS)
    mask=tile.getchannel('A')
    histogram=mask.histogram()
    if sum(histogram[:12])<.01*w*h or sum(histogram[245:])<.01*w*h:
        raise ValueError('Use a transparent cutout with a clearly visible presenter for full framing.')
    for px,py in info['points'][:5]:
        if mask.getpixel((min(w-1,int(px*w/rgba.width)),min(h-1,int(py*h/rgba.height))))<200:
            raise ValueError('Check that the eye and lip markers are on the visible face.')
    frame=Image.new('RGBA',SIZE)
    frame.paste(tile,(x,y))
    return frame.convert('RGBa').tobytes()

def validate(data,info):
    check_layout(info)
    if len(data)!=LENGTH or hashlib.sha256(data).hexdigest()!=info['full_sha256']:
        raise ValueError('The full presenter image changed. Restore the original fitted photo.')

def build(source):
    import stock29
    out=ROOT/'Stage'
    out.mkdir(exist_ok=True)
    files={}
    for slug in stock29.approved(ROOT):
        record=stock29.read(ROOT/'Review'/slug/'review.json')
        file=source/(stock29.read(ROOT.parent/'presenters32.json')[slug]['name']+'.png')
        if hashlib.sha256(file.read_bytes()).hexdigest()!=record['sha256']:raise ValueError('Stock source changed: '+slug)
        info=stock29.read(ROOT/'Catalog'/slug/'fit.json')
        (w,h,x,y),_=layout(info)
        with Image.open(file) as im:
            if list(im.size)!=info['size'] or im.mode!='RGBA':raise ValueError('Expected the original RGBA portrait.')
            tile=im.resize((w,h),Image.Resampling.LANCZOS)
        frame=Image.new('RGBA',SIZE)
        frame.paste(tile,(x,y))
        raw=frame.convert('RGBa').tobytes()
        path=out/(slug+'.rgba')
        path.write_bytes(raw)
        files[slug]=dict(sha256=hashlib.sha256(raw).hexdigest(),fit=stock29.digest((ROOT/'Catalog'/slug/'fit.json').read_bytes()))
        print(slug,frame.getbbox(),flush=True)
    (out/'index.json').write_text(json.dumps(files,indent=2),encoding='utf8')

@lru_cache(maxsize=48)
def _check(path,stamp,length,digest):
    if length!=SIZE[0]*SIZE[1]*4 or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError('The full presenter image changed. Restore the original presenter.')
    return path

def find(folder):
    if not folder:return None
    if folder.parent!=ROOT/'Catalog':
        fit=folder/'fit.json'
        if not fit.is_file():return None
        info=json.loads(fit.read_text(encoding='utf8'))
        if 'full_sha256' not in info:return None
        try:check_layout(info)
        except (KeyError,IndexError,ArithmeticError,TypeError) as exc:
            raise ValueError('Invalid full portrait framing. Reimport the original transparent photo.') from exc
        path=folder/FULL
        if not path.is_file() or path.is_symlink() or not isinstance(info['full_sha256'],str):
            raise ValueError('Missing full presenter image. Reimport the original transparent photo.')
        st=path.stat()
        return _check(path,st.st_mtime_ns,st.st_size,info['full_sha256'])
    index=ROOT/'Stage/index.json'
    if not index.exists():return None
    row=json.loads(index.read_text('utf8'))[folder.name]
    if hashlib.sha256((folder/'fit.json').read_bytes()).hexdigest()!=row['fit']:
        raise ValueError('The presenter and full image do not match.')
    path=index.parent/(folder.name+'.rgba')
    st=path.stat()
    return _check(path,st.st_mtime_ns,st.st_size,row['sha256'])

def preview(path):
    return surface_for(path.read_bytes())

def surface_for(data):
    frame=Image.frombytes('RGBa',SIZE,data).convert('RGBA')
    surface=Image.new('RGB',SIZE,BG)
    surface.paste(frame,mask=frame.getchannel('A'))
    return surface

if __name__=='__main__':
    import sys
    build(Path(sys.argv[1]))

