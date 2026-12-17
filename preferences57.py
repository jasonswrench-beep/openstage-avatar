# SPDX-License-Identifier: Apache-2.0
"""Preferences for this user's standalone editor. Projects carry their own settings."""
from dataclasses import asdict, dataclass, replace
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import projects27
import runtime34 as rt
import studio20 as studio

STARTS = ('Welcome screen', 'Blank project', 'Sample script')
LIMIT = 16384


@dataclass(frozen=True)
class Defaults:
    start: str = STARTS[0]
    presenter: str = studio.FIRST_HEAD
    voice: str = 'Heart'
    style: str = 'Expressive'
    speed: str = '0.95'
    folder: str = ''

    def job(self, sample=False):
        return studio.Job(studio.SAMPLE if sample else '', presenter=self.presenter,
                          voice=self.voice, style=self.style, speed=float(self.speed))

    def directory(self):
        return Path(self.folder) if self.folder else rt.DATA/'Exports'


def validate(prefs):
    if not all(isinstance(value, str) and value.isprintable() for value in asdict(prefs).values()):
        raise ValueError('Invalid preference type.')
    if (prefs.start not in STARTS or prefs.voice not in studio.VOICES
            or prefs.style not in studio.MODES or prefs.speed not in studio.SPEEDS):
        raise ValueError('Check the startup and narration settings.')
    if prefs.folder and not Path(prefs.folder).is_absolute():
        raise ValueError('Choose an export folder.')


def load():
    """Never create files on startup. A removed photo cannot select a namesake."""
    try:
        with (rt.DATA/'preferences.json').open('rb') as source:
            raw = source.read(LIMIT+1)
    except FileNotFoundError:
        return Defaults(), ''
    except OSError:
        return Defaults(), 'Cannot read preferences. Using standard settings.'
    try:
        if len(raw) > LIMIT:
            raise ValueError()
        data = json.loads(raw.decode('utf8'))
        if not isinstance(data, dict) or data.get('version') != 1:
            raise ValueError()
        prefs = Defaults(**data['settings'])
        validate(prefs)
        if not data.get('portrait') or projects27.fingerprint(prefs.presenter) != data['portrait']:
            return replace(prefs, presenter=studio.FIRST_HEAD), 'Default presenter unavailable. Choose a replacement in Preferences.'
        return prefs, ''
    except (ValueError, KeyError, TypeError, RecursionError, OSError):
        return Defaults(), 'Cannot read preferences. Using standard settings.'


def save(prefs):
    validate(prefs)
    portrait = projects27.fingerprint(prefs.presenter)
    if not portrait:
        raise ValueError('Choose an available presenter.')
    payload = json.dumps(dict(version=1, settings=asdict(prefs), portrait=portrait),
                         ensure_ascii=False, indent=2).encode('utf8')
    if len(payload) > LIMIT:
        raise ValueError('Choose a shorter export folder path.')
    rt.DATA.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=rt.DATA) as tmp:
        path = Path(tmp)/'preferences.json'
        path.write_bytes(payload)
        os.replace(path, rt.DATA/path.name)


def export_directory(folder):
    """Only create the built-in directory. Never recreate an unavailable user folder."""
    try:
        if folder == rt.DATA/'Exports':
            folder.mkdir(parents=True, exist_ok=True)
        if folder.is_dir():
            return folder
    except (OSError, ValueError):
        pass
    return Path.home()
