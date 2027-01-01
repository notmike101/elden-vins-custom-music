"""Build a baseline manifest from a selection of explicitly provided local files."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
from normalize import sha
from workspace import workspace


def count_frames(ffmpeg: str, source: Path) -> int:
    with subprocess.Popen([ffmpeg, '-hide_banner', '-v', 'error', '-nostdin', '-i', str(source),
                           '-map', '0:a:0', '-ac', '2', '-ar', '48000', '-c:a', 'pcm_s16le',
                           '-f', 's16le', '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        total = 0
        while chunk := process.stdout.read(1024 * 1024):
            total += len(chunk)
        if process.wait() or not total or total % 4:
            raise ValueError(f'Unable to decode exact sample count for {source.name}')
    return total // 4


def prepare_local_manifest(selection: list[dict], root: Path, ffmpeg: str) -> dict:
    root = root.resolve(strict=True)
    records = []
    seen = set()
    for row in selection:
        item = row.get('path', row.get('file', row.get('local_file', row.get('local_path'))))
        if not isinstance(item, str):
            raise ValueError('Expected a local path for each selected file')
        src = (root / item).resolve(strict=True)
        if not src.is_relative_to(root) or not src.is_file():
            raise ValueError('Selected source must remain within explicitly provided local source directory')
        digest = sha(src)
        if digest in seen:
            raise ValueError('Duplicate local file content in selection')
        seen.add(digest)
        key = digest[:20]
        record = {'id':key, 'artist':row.get('artist',''), 'song':row.get('title',row.get('song',src.stem)),
                  'cue_keys':row.get('cue_keys',[]), 'encounters':row.get('encounters','Exploration'),
                  'source':str(src.relative_to(root)), 'source_bytes':src.stat().st_size,
                  'source_sha256':digest, 'wem':key+'.wem', 'wem_bytes':0, 'wem_sha256':None,
                  'sample_rate':48000, 'channels':2, 'sample_count':count_frames(ffmpeg, src), 'quality':6}
        records.append(record)
    return {'tracks':len(records), 'cues':sum(len(r['cue_keys']) for r in records),
            'source_bytes':sum(r['source_bytes'] for r in records),'wem_bytes':0,'errors':[],'media':records}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('selection', type=Path, help='JSON list of objects with local path, optional artist/title')
    parser.add_argument('source_dir', type=Path)
    parser.add_argument('output_manifest', type=Path)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    args = parser.parse_args()
    data = json.loads(args.selection.read_text(encoding='utf-8-sig'))
    if isinstance(data, dict):
        data = data.get('tracks', data.get('selection', data.get('media')))
    if not isinstance(data,list) or not data:
        parser.error('Expected a nonempty local selection list')
    workspace(args.output_manifest.resolve().parent)
    records = prepare_local_manifest(data, args.source_dir, args.ffmpeg)
    with args.output_manifest.open('x',encoding='utf-8') as file:
        json.dump(records, file, ensure_ascii=False, indent=2)
    print(f'Prepared {records["tracks"]} fully decoded local tracks')


if __name__ == '__main__':
    main()
