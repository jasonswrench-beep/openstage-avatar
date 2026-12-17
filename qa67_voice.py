# SPDX-License-Identifier: Apache-2.0
"""Use only the isolated speech interpreter. No model download or user profile."""
from pathlib import Path
import sys,tempfile,os,importlib.util
app=Path(sys.executable).resolve().parents[2]
assert app.is_relative_to(Path(__file__).resolve().parent/'build/v67')
assert sys.flags.isolated and sys.flags.no_user_site
for name in ('phonemizer','espeakng_loader'):
    assert importlib.util.find_spec(name) is None
with tempfile.TemporaryDirectory(dir=app.parent.parent) as temp:
    os.environ.update(OPENSTAGE_AVATAR_DATA=temp,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='2')
    sys.path.insert(0,str(app))
    import make_reading
    from kokoro import KPipeline
    for lang in ('a','b'):
        pipe=KPipeline(lang_code=lang,repo_id='hexgrad/Kokoro-82M',model=False)
        known='A blue folder is ready.'
        words=pipe.g2p(known)[0]
        assert len(words)>10
        name='Qzivvarko'
        phonemes,tokens=pipe.g2p(name)
        assert phonemes and phonemes==pipe.g2p.lexicon.get_NNP(name)[0],ascii(phonemes)
        print('PASS',lang,'dictionary words and unfamiliar name spelled,',len(phonemes),'phonemes',flush=True)
    assert 'phonemizer' not in sys.modules and 'espeakng_loader' not in sys.modules
    print('PASS isolated English pipeline without optional speech engines')
