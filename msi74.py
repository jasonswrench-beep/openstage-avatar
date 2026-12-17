# SPDX-License-Identifier: Apache-2.0
"""Private branded build. Keep the installed Review 71 and its evidence intact."""
import sys
import hashlib
import json
import subprocess
from pathlib import Path
import uuid
import msi71 as review
from msi71 import m, p, inspection


def configure():
    base = p.ROOT / 'build/v74'
    review.BASE = m.BASE = inspection.BASE = base
    m.TRIAL = base / 'probe'
    m.WIX = m.TRIAL / '.tauri/WixTools314'
    m.LAYOUT = m.TRIAL / 'release/wix/x64'
    m.OUT = inspection.OUT = base / 'msi'
    m.NAME = inspection.NAME = 'OpenStage Avatar Review 74'
    m.NAMESPACE = inspection.NAMESPACE = uuid.UUID('61cbde65-eb7b-43c5-aa16-e5a80871880b')
    m.MSI = inspection.MSI = base / 'OpenStage-Author-Avatar-74-UNSIGNED-REVIEW.msi'


def same_payload():
    if m.link.digest(m.BASE / 'MSI-content.json') != 'f5049b6e347a9a6de7116cb455a37f022b7da033782fb1bae432c0682f4b04f7':
        raise ValueError('Review 74 must use the tested Review 71 application files')
    print('PASS Review 71 payload identity', flush=True)


def verify_cabinets():
    """Stream the cabinet members in archive order without staging a second app tree."""
    from setup_avatar import package_info
    package_info(m.MSI, m.NAMESPACE)
    ids, expected, seq, cabinets = inspection.inspect()
    tool = Path('C:/Program Files/7-Zip/7z.exe')
    first = 1
    for end, name in cabinets:
        cab = m.BASE / 'cabinets' / name[1:]
        listing = subprocess.check_output([tool, 'l', '-slt', '-ba', cab], text=True)
        files = [line[7:] for line in listing.splitlines() if line.startswith('Path = ')]
        if len(files) != end-first+1 or set(files) != {seq[i] for i in range(first,end+1)}:
            raise ValueError('Wrong members in ' + name)
        with subprocess.Popen([tool, 'x', '-so', cab], stdout=subprocess.PIPE) as proc:
            try:
                for key in files:
                    path = ids[key]
                    size = expected[path]['bytes']
                    h = hashlib.sha256()
                    while size:
                        chunk = proc.stdout.read(min(size, 1024*1024))
                        if not chunk:
                            raise ValueError('Truncated member ' + path)
                        h.update(chunk)
                        size -= len(chunk)
                    if h.hexdigest() != expected[path]['sha256']:
                        raise ValueError('Changed member ' + path)
                if proc.stdout.read(1) or proc.wait():
                    raise ValueError('Unexpected data or extraction failure in ' + name)
            finally:
                if proc.poll() is None:
                    proc.kill()
        print('PASS', name, len(files), 'file hashes', flush=True)
        first = end + 1
    setup = m.MSI.with_name(m.MSI.stem + '-Setup.exe')
    records = {f.name:p.record(f) for f in (m.MSI,setup,m.BASE/'MSI-content.json')}
    (m.BASE/'package-hashes.json').write_text(json.dumps(records,indent=2),encoding='utf8')
    print('PASS',len(ids),'files verified against the installed Review 71 manifest')


if __name__ == '__main__':
    configure()
    for action in sys.argv[1:]:
        if action == 'prepare':
            review.prepare()
            same_payload()
        elif action in ('validate', 'review'):
            same_payload()
            m.build(action == 'validate')
        elif action == 'inspect':
            same_payload()
            inspection.extract()
        elif action == 'verify':
            same_payload()
            verify_cabinets()
        elif action == 'native':
            review.native()
        else:
            raise SystemExit('Choose prepare, validate, review, verify, inspect or native')
