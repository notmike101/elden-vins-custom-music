"""Update Wwise MusicTrack streaming-media lengths using a verified WEM overlay."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
from workspace import workspace


def patch_bank_sizes(bank: dict, overlay: list[dict]) -> dict:
    """Patch only references to the listed source IDs; reject missing/stale entries.

    Validation completes before any mutation. All existing source IDs and object
    order remain unchanged; duration, routing, and embedded media are untouched.
    """
    by_id = {r['source_id']: r for r in overlay}
    if len(by_id) != len(overlay):
        raise ValueError('Duplicate overlay IDs')
    refs = defaultdict(list)
    for section in bank['sections']:
        for obj in section['body'].get('HIRC', {}).get('objects', []):
            for source in obj['body'].get('MusicTrack', {}).get('sources', []):
                info = source['media_information']
                if info['source_id'] in by_id:
                    refs[info['source_id']].append(info)
    if refs.keys() != by_id.keys():
        raise ValueError('Bank does not contain every normalized source ID')
    for source_id, row in by_id.items():
        if not 0 < row['bytes'] < 2**32:
            raise ValueError(f'Invalid normalized size for source {source_id}')
        if any(info['in_memory_media_size'] != row['previous_bytes'] for info in refs[source_id]):
            raise ValueError(f'Bank original media size mismatch for source {source_id}')
    for source_id, row in by_id.items():
        for info in refs[source_id]:
            info['in_memory_media_size'] = row['bytes']
    return {'sources':len(refs), 'references':sum(map(len, refs.values()))}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('soundbank_json', type=Path)
    parser.add_argument('package_overlay_json', type=Path)
    parser.add_argument('output_json', type=Path)
    args = parser.parse_args()
    if args.output_json.resolve() == args.soundbank_json.resolve() or args.output_json.exists():
        parser.error('Choose a new output JSON file')
    workspace(args.output_json.resolve().parent)
    bank = json.loads(args.soundbank_json.read_text(encoding='utf-8'))
    overlay = json.loads(args.package_overlay_json.read_text(encoding='utf-8'))
    report = patch_bank_sizes(bank, overlay)
    args.output_json.write_text(json.dumps(bank, ensure_ascii=False), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
