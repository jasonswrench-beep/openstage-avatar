# SPDX-License-Identifier: Apache-2.0
"""Resolve local weights directly. No hub client or model download is required."""
from pathlib import Path
import os,re

def home():
    runtime=Path(__file__).resolve().parent/'Runtime'
    if runtime.is_dir():return runtime/'Voice'
    return Path(os.environ.get('OPENSTAGE_VOICE_HOME',Path.home()/'AppData/Local/com.openstageauthor.editor/narration-engine'))

def snapshot(base=None):
    model=(base or home())/'huggingface/hub/models--hexgrad--Kokoro-82M'
    try:rev=(model/'refs/main').read_text('ascii').strip()
    except OSError:raise ValueError('Local narration is missing. Restore the offline voice pack.') from None
    if not re.fullmatch('[a-f0-9]{40}',rev):raise ValueError('Invalid offline voice pack revision.')
    folder=model/'snapshots'/rev
    for name in ('config.json','kokoro-v1_0.pth'):
        if not (folder/name).is_file():raise ValueError('Incomplete offline speech model. Restore the voice pack.')
    return folder

def voice_file(folder,voice):
    if not re.fullmatch('[ab][mf]_[a-z]+',voice):raise ValueError('Choose an English voice from the list.')
    path=folder/'voices'/(voice+'.pt')
    if not path.is_file():raise ValueError('Voice unavailable. Choose another voice or restore the voice pack.')
    return path

def pipeline(voice):
    folder=snapshot()
    path=voice_file(folder,voice)
    from make_reading import KPipeline,torch
    import spacy
    from kokoro.model import KModel
    if not spacy.util.is_package('en_core_web_sm'):raise ValueError('Restore the offline English language pack.')
    repo='hexgrad/Kokoro-82M'
    model=KModel(repo_id=repo,config=str(folder/'config.json'),model=str(folder/'kokoro-v1_0.pth')).eval()
    pipe=KPipeline(lang_code=voice[0],repo_id=repo,device='cpu',model=model)
    pipe.voices[voice]=torch.load(path,map_location='cpu',weights_only=True)
    return pipe
