# SPDX-License-Identifier: Apache-2.0
"""Sample the renderer's actual surface projection without drawing pixels.
Positions use the same unit as the 960x1192 output, with no camera rescaling."""
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import subprocess as sp
import io,json

# Upper and lower meshes share a seam. Sample both corners plus the brow,
# cheek, center of each lip, nasal bridge and chin in material coordinates.
groups={'brows':[0,1],'bridge':[2],'cheeks':[3,4],'corners':[5,6,8,9],
        'upper_lip':[7],'lower_lip':[10],'chin':[11]}
patch=r'''
        if !tex { return; }
        let corner=FIT.get().map_or(if SECOND {100.} else {92.},|f|f.p[4]/0.96);
        let (lx,ly)=eye(470.);
        let (rx,ry)=eye(700.);
        let mut sample=|dx:f32,b:f32| {
            let v=f((MOUTH+dx+26.)/1252.,b);
            print!("{} {} ",v.x*0.8,v.y*0.8);
        };
        if ny==207 {
            sample(lx-MOUTH,(ly-10.)/820.);
            sample(rx-MOUTH,(ry-10.)/816.);
            sample(0.,0.77);
            sample(-144.,0.88);
            sample(144.,0.88);
            sample(-corner,1.); sample(corner,1.); sample(0.,1.);
        } else {
            sample(-corner,0.); sample(corner,0.); sample(0.,0.); sample(0.,0.195);
        }
    }
'''
main=r'''
fn main() {
    if let Some(profile) = env::args().nth(2) {
        let p: Vec<f32> = fs::read_to_string(profile).unwrap().split_whitespace()
            .map(|v| v.parse().unwrap()).collect();
        assert!(FIT.set(Fit {p:p.try_into().unwrap()}).is_ok());
    }
    let path=env::args().nth(1).unwrap();
    let raw:Vec<[f32;18]>=fs::read_to_string(path).unwrap().lines().map(|l|
        l.split_whitespace().map(|v|v.parse().unwrap()).collect::<Vec<_>>().try_into().unwrap()).collect();
    let poses=condition(&raw);
    let mut s=Screen{relax:0.,folds:Default::default(),blink:0.,rgb:vec![],depth:vec![],
        material:0,visible:vec![],tex:vec![]};
    for (i,p) in poses.iter().enumerate() {
        render(&mut s,*p,muscles(&poses,i),10);
        println!();
    }
}
'''
def track(src,poses,woman,profile=None):
    if woman and profile is not None:
        raise ValueError('The fixed smiling face does not use a fitted profile')
    flags=['--cfg','second_portrait'] if woman else []
    args=[]
    if profile is not None:
        args=[profile/'profile.txt']
        if json.loads((profile/'fit.json').read_text())['motion']=='soft-neutral':
            flags=['--cfg','soft_neutral']
    code=Path(src).read_text(encoding='utf8')
    a=code.index('let mut row = vec![V::default(); nx + 1];')
    b=code.index('fn pixels(',a)
    end=code.index('fn main()')
    entry=main
    if 'stage: Option<Stage>' in code:
        entry=entry.replace('Screen{','Screen{stage:None,alpha:vec![],mouth:[380,688,800,928],')
    with TemporaryDirectory(dir='build',ignore_cleanup_errors=True) as tmp:
        file=Path(tmp)/'probe.rs'
        file.write_text(code[:a]+patch+code[b:end]+entry,encoding='utf8')
        exe=file.with_suffix('.exe').resolve()
        sp.run(['rustc','--edition=2021','-Awarnings','-O',*flags,file,'-o',exe],check=True)
        return np.loadtxt(io.BytesIO(sp.check_output([exe,poses,*args]))).reshape(-1,12,2)

def measure(t):
    out={}
    for name,ids in groups.items():
        x=t[:,ids,:]
        acc=np.linalg.norm(np.diff(x,n=2,axis=0),axis=2)
        vel=np.linalg.norm(np.diff(x,axis=0),axis=2)
        out[name]=dict(p95_acc=round(float(np.percentile(acc,95)),4),
                       peak_acc=round(float(acc.max()),4),
                       p95_speed=round(float(np.percentile(vel,95)),4),
                       peak_speed=round(float(vel.max()),4),
                       max_at=round((acc.max(axis=1).argmax()+1.5)/30,3))
    return out
if __name__=='__main__':
    import sys
    a=Path('build/v22')
    a.mkdir(exist_ok=True,parents=True)
    poses=Path('build/v19/long/poses.txt')
    inputs=[('man',False,Path('portrait10.rs')),('previous',True,a/'previous.rs'),('current',True,Path('portrait10.rs'))]
    for label,woman,file in inputs:
        if len(sys.argv)>1 and label not in sys.argv:continue
        x=track(file,poses,woman)
        np.save(a/(label+'.npy'),x)
        measures=measure(x)
        print(label,measures)
        (a/(label+'.json')).write_text(json.dumps(measures,indent=2))
