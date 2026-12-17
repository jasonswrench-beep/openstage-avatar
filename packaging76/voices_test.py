# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import os, sys, json, tempfile, importlib.util
base=Path(__file__).resolve().parent
app=base/'Trial/Avatar'
baseline='--baseline' in sys.argv
if baseline:
    app=base.parent/'v71/LocalInstaller/Inspected/Avatar'
assert sys.flags.isolated and sys.flags.no_user_site and sys.flags.dont_write_bytecode
assert Path(sys.executable).resolve()==app/'Runtime/Speech/python.exe'
os.chdir(app)
with tempfile.TemporaryDirectory(dir=base) as tmp:
    os.environ.update(OPENSTAGE_AVATAR_DATA=tmp, MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='1', HF_HUB_OFFLINE='1')
    sys.path.insert(0,str(app))
    for name in (('espeakng_loader','phonemizer') if baseline else ('soundfile','_soundfile','autocommand','espeakng_loader','phonemizer')):
        assert importlib.util.find_spec(name) is None
    import samples35,make_reading,voices34
    make_reading.torch.set_num_threads(2)
    for lang in 'ab':
        p=make_reading.KPipeline(lang_code=lang,repo_id='hexgrad/Kokoro-82M',model=False)
        for line in ('Show me 12 slides in 2026.', 'The 3rd visit cost $12.50.', 'Qzivvarko'):
            assert p.g2p(line)[0]
        del p
    print('PASS US and UK number and name processing', flush=True)
    expected=json.loads((app/'Runtime/Samples/index.json').read_bytes())
    assert expected['text']==samples35.LINE and len(expected['samples'])==28
    dest=Path(tmp)/'samples'
    samples35.build(sorted(expected['samples']),dest)
    actual=json.loads((dest/'index.json').read_bytes())
    reference=base/'reference-voice-hashes.json'
    if baseline:
        reference.write_text(json.dumps(actual['samples'],sort_keys=True,indent=2))
    else:
        (base/'trial-voice-hashes.json').write_text(json.dumps(actual['samples'],sort_keys=True,indent=2))
        ref=json.loads(reference.read_bytes())
        assert actual['samples']==ref, [k for k,v in ref.items() if actual['samples'].get(k)!=v]
        print('PASS 28 fresh trial previews exactly match fresh reference output')
    same=sum(actual['samples'][k]==v for k,v in expected['samples'].items())
    print('Valid voices:',len(actual['samples']),'Byte-identical to saved WAV previews:',same)
    optional=[x for x in ('soundfile','autocommand','phonemizer','espeakng_loader') if x in sys.modules]
    print('Optional imports:',optional)
    if not baseline:assert not optional
    assert not any(f.suffix=='.pyc' for f in app.rglob('*.pyc'))
    print('PASS reference generated' if baseline else 'PASS removed components not imported')
