# SPDX-License-Identifier: Apache-2.0
"""Create a new, portable OpenScroll project from verified local renders."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import workspace77
from uuid import uuid4
from zipfile import ZipFile

import clips46
import projects27
import studio20 as studio

# OpenScroll schema 4 and default server limits. An instance may be stricter.
FILE_LIMIT = 64 * 1024**2
COURSE_LIMIT = 160 * 1024**2
JSON_LIMIT = 2 * 1024**2


def units(text):
    return len(text.encode('utf-16-le')) // 2


def check(title, groups):
    if not title.strip() or units(title.strip()) > 300:
        raise ValueError('Enter a course title of up to 300 characters.')
    if not 1 <= len(groups) <= 200:
        raise ValueError('Use 1 to 200 lessons. Combine captions or export separate courses.')
    for i, part in enumerate(groups, 1):
        script = part.job.script()
        lines = script.splitlines()
        if len(lines) > 500 or units(script) > 100000:
            raise ValueError(f'Split lesson {i} into shorter lessons with a blank line.')
        if any(units(line) > 5000 for line in lines):
            raise ValueError(f'Shorten the long caption in lesson {i} to 5,000 characters.')


def document(title, lessons, assets):
    now = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    course = dict(id='course-' + uuid4().hex, title=title.strip(), description='', author='',
                  language='en', createdAt=now, updatedAt=now, cover=None,
                  theme=dict(accentColor='#10685C', font='sans', pageWidth='standard'),
                  settings=dict(navigation='free', completion='all-lessons', passingScore=80),
                  sections=[dict(id='section-1', title='Lessons', lessons=lessons)])
    return dict(format='openscroll', schemaVersion=4, course=course, assets=assets)


def lesson(i, script, recording):
    if not recording:
        raise ValueError(f'Lesson {i} has no verified recording.')
    meta, _ = studio.runner12.validate(recording.verify())
    captions = [dict(start=c['start'], end=c['end'], text=c['text'].strip()) for c in meta['captions']]
    if '\n'.join(c['text'] for c in captions) != script or len(captions) != len(script.splitlines()):
        raise ValueError(f'Lesson {i} captions differ from the script.')
    first = captions[0]['text']
    title = first if len(first) <= 72 else first[:69].rstrip() + '…'
    content = dict(title=f'Lesson {i}', assetId=f'video-{i}', transcript=script,
                   captionLanguage='en', captions=captions)
    block = dict(id=f'block-{i}', type='video', variant='player', content=content,
                 appearance=dict(width='reading', padding='medium', background='page'))
    return dict(id=f'lesson-{i}', title=title, blocks=[block])


def package(path, folder, title, groups, notify, cancel):
    assets, lessons = [], []
    count = len(groups)
    total = 0
    with ZipFile(path, 'x') as archive:
        for i, part in enumerate(groups, 1):
            studio.ensure_active(cancel)
            notify(f'Adding lesson {i} of {count}', 90 + 8*(i-1)/count)
            stem = f'Clip {i:0{max(2,len(str(count)))}d}'
            job = projects27.open_project(folder/clips46.PRIVATE/'Editable'/(stem+'.osavatar')).job
            lessons.append(lesson(i, part.job.script(), job.recording))
            movie = folder/clips46.SHARE/(stem+'.mp4')
            size = movie.stat().st_size
            if size > FILE_LIMIT:
                raise ValueError(f'Lesson {i} exceeds 64 MiB. Add a blank line to split it.')
            total += size
            if total > COURSE_LIMIT:
                raise ValueError('The course exceeds 160 MiB. Export separate courses.')
            asset_id = f'video-{i}'
            digest = sha256()
            with movie.open('rb') as src, archive.open(f'assets/{asset_id}.mp4', 'w') as dst:
                if src.read(8)[4:] != b'ftyp':
                    raise ValueError(f'Invalid MP4 in lesson {i}.')
                src.seek(0)
                while chunk := src.read(1024**2):
                    studio.ensure_active(cancel)
                    dst.write(chunk)
                    digest.update(chunk)
                if src.tell() != size:
                    raise ValueError(f'Lesson {i} changed during export.')
            assets.append(dict(id=asset_id, fileName=movie.name, mediaType='video/mp4',
                               byteLength=size, sha256=digest.hexdigest()))
        data = json.dumps(document(title, lessons, assets), ensure_ascii=False, indent=2).encode('utf8')
        # Leave room for the defaults populated by the OpenScroll editor on save.
        reserve = 4096 + count * 1024
        if len(data)+reserve > JSON_LIMIT or total+len(data)+reserve > COURSE_LIMIT:
            raise ValueError('The videos and course data need more space. Export separate courses.')
        archive.writestr('course.json', data)
    notify('Verifying the OpenScroll course', 98)
    with ZipFile(path) as archive:
        if archive.testzip() or archive.read('course.json') != data:
            raise ValueError('Could not verify the saved OpenScroll course.')


def export(job, mode, title, destination, notify, cancel, description=None):
    studio.ensure_active(cancel)
    dest = Path(destination)
    if dest.exists():
        raise FileExistsError('Choose a new folder for this course.')
    groups = clips46.plan(job, mode)
    check(title, groups)
    with workspace77.staging(dest.parent,workspace77.EXPORT) as tmp:
        folder = Path(tmp)/'render'
        ready = Path(tmp)/'ready'
        ready.mkdir()
        def progress(message, percent):
            if percent < 100:
                notify(message, percent*.9)
        clips46.export(job, mode, 'mp4', folder, progress, cancel, description)
        package(ready/'Course.openscroll', folder, title, groups, notify, cancel)
        (folder/clips46.PRIVATE/'Editable').rename(ready/'Editable')
        (ready/'Read me.txt').write_text(
            'Open Course.openscroll in OpenScroll as a new course.\n'
            'The course contains the rendered presenter, voice, captions and transcript.\n'
            'Keep Editable private. Open Full script.osavatar in Avatar to revise and export again.\n'
            'Each numbered project corresponds to the same lesson number.\n'
            'A new export does not merge changes made in OpenScroll.\n'
            f'Course title: {title.strip()}\nSplit at: {mode}\n', encoding='utf8')
        studio.ensure_active(cancel)
        if dest.exists():
            raise FileExistsError('The destination is now in use.')
        ready.rename(dest)
    notify('Open Course.openscroll in OpenScroll. Keep the Editable folder private.', 100)
    return dest
