# SPDX-License-Identifier: Apache-2.0
"""Local asset inventory for review. Catalog matches are not redistribution clearance."""
import csv
import hashlib
import json
import os
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'build/v74'
APP = Path(os.environ['ProgramFiles']) / 'OpenStage Avatar Review 71'


def main():
    raw = (OUT/'MSI-content.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != 'f5049b6e347a9a6de7116cb455a37f022b7da033782fb1bae432c0682f4b04f7':
        raise ValueError('Expected the Review 71 application manifest')
    files = json.loads(raw)
    groups = {}

    def catalog(name):
        data = (APP/name).read_bytes()
        if hashlib.sha256(data).hexdigest() != files[name]['sha256']:
            raise ValueError('Catalog changed: ' + name)
        return json.loads(data)

    def check(group, name, expected):
        if files[name]['sha256'] != expected:
            raise ValueError('Catalog mismatch: ' + name)
        groups[name] = group

    stock = catalog('Avatar/Stock/Catalog/index.json')['presenters']
    stage = catalog('Avatar/Stock/Stage/index.json')
    if len(stock) != 15 or {row['id'] for row in stock} != set(stage):
        raise ValueError('Incomplete stock catalog')
    for row in stock:
        key = row['id']
        if set(row['files']) != {'fit.json','profile.txt','skin.rgb'} or row['files']['fit.json'] != stage[key]['fit']:
            raise ValueError('Incomplete presenter: ' + key)
        for leaf, sha in row['files'].items():
            check('Presenter', f'Avatar/Stock/Catalog/{key}/{leaf}', sha)
        check('Presenter', f'Avatar/Stock/Stage/{key}.rgba', stage[key]['sha256'])
    runtime = catalog('Avatar/Runtime/manifest.json')
    for label, sha in runtime['workers'].items():
        check('Renderer', f'Avatar/Runtime/Engines/{label}.exe', sha)
    speech = runtime['speech']
    model = 'Avatar/Runtime/Voice/huggingface/hub/models--hexgrad--Kokoro-82M/snapshots/' + speech['revision']
    samples = catalog('Avatar/Runtime/Samples/index.json')['samples']
    voices = {key[:-3] for key in speech['files'] if key.endswith('.pt')}
    if len(voices) != 28 or set(samples) != voices:
        raise ValueError('Voice/sample pairing failed')
    for voice, sha in samples.items():
        check('Sample', f'Avatar/Runtime/Samples/{voice}.wav', sha)
        check('Voice', f'{model}/voices/{voice}.pt', speech['files'][voice+'.pt'])
    for name in ('config.json','kokoro-v1_0.pth'):
        check('Model', model+'/'+name, speech['files'][name])
    for name in files:
        if name.lower().endswith(('.exe','.pyd','.dll','.node','.so','.dylib')):
            groups.setdefault(name,'Native binary')
        if name.startswith('Avatar/build/v9/'):
            groups[name]='Listening example'
    with (OUT/'Asset-inventory.csv').open('w', encoding='utf-8-sig', newline='') as out:
        writer = csv.writer(out)
        writer.writerow(['Group','Package path','Bytes','SHA-256','Redistribution review'])
        for name,group in sorted(groups.items()):
            writer.writerow([group,name,files[name]['bytes'],files[name]['sha256'],'Pending'])
    print('PASS 15 presenter sets, 28 voice/sample pairs, model and renderer catalog hashes')
    print(len(groups),'records for source and notice review')


if __name__ == '__main__':
    main()
