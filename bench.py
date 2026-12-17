# SPDX-License-Identifier: Apache-2.0
"""OpenStage Avatar, matched local render bench."""
import runtime34
import argparse, hashlib, json, os, shutil, subprocess, time, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
import motion

ROOT=Path(__file__).resolve().parent
ARCHIVE=Path(os.environ.get('OPENSTAGE_TRIAL',r'D:\Documents\OpenStage-presenter-trial'))
FILES={
'portrait':('work/harold/neutral-original.png','AD761F83E95D2E0629FD3455A0E215A4A004BBE073E140FC7BF07468ED73C754'),
'crop':('work/harold/crop512.png','0AAC80814BC7CF3590234568B364869C5F2AE1C8A6411CF814BEFA3F0FCC063D'),
'control':('work/harold/harold-talking-true25.mp4','2A897030AF9E11DABE21946FFA0EBC316C02A3B641166F22E1218FE5215F5DA6'),
'A_json':('work/sentence-timing.json','C13B43D1F10796EF302791562446AFAA26362AC6D807D5DFD459C13C3241ECC7'),
'A_wav':('e2e/minimal.osproj/.cache/narration/017925c3*.wav','4B52944E3C57DA2F00B305D53F051F39D2DD5775D2D8EE0CEE347CB7BCC0CC8A'),
'B_wav':('fixtures/B.wav','2A42D8CC8F5F41D07F450735D0A039FC10C051CB4D18F3BCEFE22B9B0702C678'),
'B_json':('fixtures/B.json','22CA7D06617AC4B143215F68ED5EA0BF9042DD308873D881357A70A2BC993DF2')}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest().upper()
def event(kind,**kw):print(json.dumps(dict(event=kind,**kw)),flush=True)
def save(path,obj):path.write_text(json.dumps(obj,indent=2),encoding='utf8')
def sources(archive):
    paths={}
    for k,(pattern,digest) in FILES.items():
        base=ROOT if k.startswith('B_') else archive
        matches=list(base.glob(pattern))
        if len(matches)!=1 or sha(matches[0])!=digest:raise ValueError('Missing, ambiguous or changed file: '+pattern)
        paths[k]=matches[0]
    return paths
def check(file,duration,fps,frames):
    metadata=json.loads(subprocess.check_output([runtime34.media('ffprobe'),'-v','error','-show_streams','-show_frames','-show_entries','frame=media_type,best_effort_timestamp_time:stream=codec_type,duration,width,height,nb_frames,avg_frame_rate','-of','json',file]))
    st={s['codec_type']:s for s in metadata['streams']}
    for typ in ('audio','video'):
        stamps=[float(f['best_effort_timestamp_time']) for f in metadata['frames'] if f['media_type']==typ]
        if not stamps or abs(stamps[0])>.002 or np.any(np.diff(stamps)<=0):raise ValueError('Timestamp error '+typ)
        if typ=='video' and (len(stamps)!=frames or np.max(np.abs(np.array(stamps)-np.arange(frames)/fps))>.0001):raise ValueError('Frame error')
    if abs(float(st['audio']['duration'])-duration)>.002 or abs(float(st['video']['duration'])-duration)>1/fps+.0001:raise ValueError('Duration error')
    subprocess.run([runtime34.media('ffmpeg'),'-v','error','-xerror','-i',file,'-f','null','-'],check=True)
    return {k:{name:v for name,v in row.items() if name not in ("tags","disposition")} for k,row in st.items()}
def compile_engine():
    build=ROOT/'build';build.mkdir(exist_ok=True)
    target=build/('render.exe' if os.name=='nt' else 'render')
    subprocess.run(['rustc','--edition=2021','-O',ROOT/'render.rs','-o',target],check=True)
    return target
def render(tmp,executable,paths,case,fps,lead,still):
    wav=paths[case+'_wav']
    meta=json.loads(paths[case+'_json'].read_text(encoding='utf8'))
    data,contacts,duration=motion.plan(wav,meta,fps,lead/1000,still)
    out=tmp/(case+'.mp4')
    trace=tmp/(case+'.tsv')
    np.savetxt(trace,data,fmt='%.7f',header='\t'.join(motion.KEYS),delimiter='\t',comments='')
    pose=tmp/'pose.txt';np.savetxt(pose,data,fmt='%.7f')
    event('rendering',case=case,frames=len(data))
    start=time.perf_counter()
    with subprocess.Popen([executable,tmp/'skin.rgb',pose],stdout=subprocess.PIPE) as worker:
        try:
            subprocess.run([runtime34.media('ffmpeg'),'-v','error','-xerror','-f','rawvideo','-pix_fmt','rgb24','-s','512x512','-framerate',str(fps),'-i','pipe:0','-i',wav,
                '-map','0:v','-map','1:a','-vf','gblur=sigma=1.12,format=yuv444p','-c:v','libx264','-threads','4','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',out],stdin=worker.stdout,check=True)
        finally:
            worker.stdout.close()
            if worker.wait(): raise RuntimeError('Renderer stopped')
    elapsed=time.perf_counter()-start
    streams=check(out,duration,fps,len(data))
    result=dict(case=case,seconds=duration,native_fps=fps,frames=len(data),render_seconds=round(elapsed,3),real_time_factor=round(elapsed/duration,3),streams=streams,contacts=contacts,video_sha256=sha(out))
    save(tmp/(case+'.json'),result)
    event('verified',case=case,seconds=duration,elapsed=round(elapsed,2))
    return result
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--archive',type=Path,default=ARCHIVE)
    parser.add_argument('--fps',type=int,default=25,choices=[25,30,50,60])
    parser.add_argument('--lead',type=int,choices=[0,40],default=40)
    parser.add_argument('--still',action='store_true',help='Disable secondary head and eye movement')
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    paths=sources(args.archive)
    event('verified-inputs',count=len(paths))
    if args.verify:return
    exe=compile_engine()
    runs=ROOT/'runs';runs.mkdir(exist_ok=True)
    job=time.strftime('%Y%m%d-%H%M%S')+'-'+str(time.time_ns()%1000000)
    tmp=Path(tempfile.mkdtemp(dir=runs,prefix='.work-'))
    try:
        with Image.open(paths['crop']) as img:(tmp/'skin.rgb').write_bytes(img.convert('RGB').tobytes())
        manifest=dict(schema=1,job=job,engine='Harold relief v0.2.0',timing='Kokoro phonemes + RMS',fps=args.fps,lead_ms=args.lead,still=args.still,
            inputs=FILES,code={n:sha(ROOT/n) for n in ['bench.py','motion.py','render.rs']},renderer=sha(exe),
            toolchain=[subprocess.check_output(cmd,text=True).splitlines()[0] for cmd in [['rustc','--version'],[runtime34.media('ffmpeg'),'-version']]])
        save(tmp/'manifest.json',manifest)
        for case in 'AB':render(tmp,exe,paths,case,args.fps,args.lead,args.still)
        for f in ['skin.rgb','pose.txt']:(tmp/f).unlink()
        tmp.rename(runs/job);event('complete',path=str(runs/job))
    finally:
        if tmp.exists():shutil.rmtree(tmp)
if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:event('cancelled');raise SystemExit(130)
    except Exception as exc:event('error',reason=str(exc));raise

