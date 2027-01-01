"""Normalize user-supplied audio to loudness-matched Wwise media (offline only)."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from workspace import workspace


def sha(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def run(*args: object) -> str:
    result = subprocess.run([str(arg) for arg in args], capture_output=True,
                            text=True, errors='replace', check=False)
    if result.returncode:
        raise RuntimeError(f'{args[0]} failed ({result.returncode}): {result.stderr[-1000:]}')
    return result.stdout + result.stderr


@dataclass(frozen=True)
class Measurement:
    integrated: float
    true_peak: float
    loudness_range: float


def measure(ffmpeg: str | Path, source: Path) -> Measurement:
    """Measure full-length stereo audio, using BS.1770/EBU R128 and true peaks."""
    output = run(ffmpeg, '-hide_banner', '-nostdin', '-nostats', '-i', source,
                 '-map', '0:a:0', '-af',
                 'aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,'
                 'ebur128=peak=true:framelog=verbose', '-f', 'null', '-')
    summary = output.rsplit('Summary:', 1)[-1]
    patterns = (r'\bI:\s+([+-]?[\d.]+) LUFS', r'\bPeak:\s+([+-]?[\d.]+) dBFS',
                r'\bLRA:\s+([+-]?[\d.]+) LU')
    values = []
    for pattern in patterns:
        found = re.search(pattern, summary)
        if not found:
            raise ValueError(f'Cannot measure nonfinite or silent audio: {source.name}')
        values.append(float(found.group(1)))
    result = Measurement(*values)
    if not all(math.isfinite(value) for value in values) or result.integrated <= -70:
        raise ValueError(f'Cannot normalize nonfinite or effectively silent audio: {source.name}')
    return result


def gain_plan(integrated: float, true_peak: float, target: float, ceiling: float) -> tuple[float, bool]:
    if not all(math.isfinite(x) for x in (integrated, true_peak, target, ceiling)):
        raise ValueError('All levels must be finite')
    gain = target - integrated
    return gain, true_peak + gain > ceiling


def choose_adjustment(target: float, measured: float, true_peak: float,
                      gain: float, ceiling: float) -> tuple[float, float]:
    next_gain = gain + target - measured
    next_ceiling = ceiling - max(0.0, true_peak + 1.0 + 0.35) if true_peak > -1 else ceiling
    return next_gain, next_ceiling


def verify_pcm(file: Path, frames: int) -> None:
    with wave.open(str(file), 'rb') as stream:
        if (stream.getframerate(), stream.getnchannels(), stream.getsampwidth(),
            stream.getnframes()) != (48000, 2, 2, frames):
            raise ValueError(f'PCM format or length mismatch: {file.name}')


def normalize_pcm(ffmpeg: str | Path, source: Path, out: Path, frames: int,
                  gain: float, ceiling: float, limit: bool) -> None:
    """Constant gain unless peaks need attenuation; peak limiter only if needed."""
    filters = ['aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo',
               f'volume={gain:.8f}dB:precision=double']
    if limit:
        filters.extend(('aresample=192000',
                        f'alimiter=limit={10**(ceiling/20):.8f}:attack=5:release=50:level=0:latency=1',
                        'aresample=48000'))
    filters += [f'atrim=end_sample={frames}', f'apad=whole_len={frames}']
    run(ffmpeg, '-hide_banner', '-nostdin', '-v', 'error', '-y', '-i', source,
        '-map', '0:a:0', '-af', ','.join(filters), '-ac', '2', '-ar', '48000',
        '-c:a', 'pcm_s16le', out)
    verify_pcm(out, frames)


def normalize_record(record: dict, args: argparse.Namespace) -> dict:
    key = record['id']
    if not re.fullmatch(r'[a-zA-Z0-9_-]+', key) or record['wem'] != key + '.wem':
        raise ValueError('Unsafe or inconsistent media ID')
    root = args.source_dir.resolve(strict=True)
    src = (root / record['source']).resolve(strict=True)
    if not src.is_relative_to(root) or not src.is_file():
        raise ValueError('Source must be a local file within source directory')
    old_hash = record['wem_sha256']
    source_hash = sha(src)
    if source_hash != record['source_sha256']:
        raise ValueError(f'Local input checksum changed: {key}')
    frames = record['sample_count']
    if (record['sample_rate'], record['channels']) != (48000, 2) or frames <= 0:
        raise ValueError(f'Invalid input metadata: {key}')
    output = args.output / 'media' / record['wem']
    sidecar = output.with_suffix('.json')
    if sidecar.exists() and output.exists():
        existing = json.loads(sidecar.read_text(encoding='utf-8'))
        n = existing['normalization']
        encoding_fields = ('sample_count', 'sample_rate', 'channels', 'quality')
        if (n['target_lufs'] == args.target and n['previous_wem_sha256'] == old_hash
            and n['previous_wem_bytes'] == record['wem_bytes']
            and all(existing.get(field) == record[field] for field in encoding_fields)
            and existing['source_sha256'] == source_hash and existing['wem_sha256'] == sha(output)
            and existing['wem_bytes'] == output.stat().st_size):
            return existing
        raise ValueError(f'Output exists with different settings or checksum: {key}')
    if output.exists() or sidecar.exists():
        raise ValueError(f'Partial previous output: {key}')
    before = measure(args.ffmpeg, src)
    gain, limit = gain_plan(before.integrated, before.true_peak, args.target, -2.0)
    ceiling = -2.0
    with tempfile.TemporaryDirectory(prefix='normalize-', dir=args.output) as td:
        temp = Path(td)
        pcm, wem, decoded = temp/'input.wav', temp/'output.wem', temp/'decoded.wav'
        for attempt in range(1, 6):
            limit = before.true_peak + gain > ceiling
            normalize_pcm(args.ffmpeg, src, pcm, frames, gain, ceiling, limit)
            run(sys.executable, args.encoder, pcm, wem, '--quality', record['quality'])
            metadata = run(args.decoder, '-m', wem)
            samples = re.search(r'stream total samples: (\d+)', metadata)
            if (not samples or int(samples.group(1)) != frames or 'Custom Vorbis' not in metadata
                or 'channels: 2' not in metadata or 'sample rate: 48000 Hz' not in metadata):
                raise ValueError(f'WEM format or duration mismatch: {key}')
            if decoded.exists():
                decoded.unlink()
            run(args.decoder, '-o', decoded, wem)
            verify_pcm(decoded, frames)
            after = measure(args.ffmpeg, decoded)
            if abs(after.integrated - args.target) <= .5 and after.true_peak <= -1.0:
                break
            gain, ceiling = choose_adjustment(args.target, after.integrated, after.true_peak, gain, ceiling)
        else:
            raise ValueError(f'Could not meet target on decoded WEM after 5 passes: {key}; {after}')
        if source_hash != sha(src):
            raise ValueError(f'Input changed during encode: {key}')
        updated = {**record, 'wem_bytes': wem.stat().st_size, 'wem_sha256': sha(wem),
                   'normalization': {'target_lufs': args.target, 'ceiling_db_tp': -1.0,
                   'processing_ceiling_db_tp': ceiling, 'gain_db': gain, 'limiter_used': limit,
                   'attempts': attempt, 'before': asdict(before), 'after': asdict(after),
                   'previous_wem_sha256': old_hash, 'previous_wem_bytes': record['wem_bytes']}}
        wem.replace(output)
        pending = sidecar.with_suffix('.tmp')
        pending.write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding='utf-8')
        pending.replace(sidecar)
        return updated


def write_json(path: Path, value: object) -> None:
    pending = path.with_suffix('.tmp')
    pending.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')
    pending.replace(path)


def package_overlay(records: list[dict], manifest_path: Path, output: Path) -> list[dict]:
    prior = json.loads(manifest_path.read_text(encoding='utf-8'))
    if isinstance(prior, dict):
        prior = prior.get('files')
    if not isinstance(prior, list):
        raise ValueError('Expected a package file manifest array or verification report with a files array')
    by_hash = {r['normalization']['previous_wem_sha256']: r for r in records}
    if None in by_hash or len(by_hash) != len(records):
        raise ValueError('Package overlay requires unique previous media hashes')
    overlay = []
    seen = set()
    source_ids = set()
    for original in prior:
        rel = original['path']
        if not rel.endswith('.wem'):
            continue
        if not re.fullmatch(r'sd/wem/\d{2}/\d+\.wem', rel):
            raise ValueError('Unexpected package media path')
        if original['sha256'] not in by_hash:
            raise ValueError('Unmatched old package WEM hash')
        seen.add(original['sha256'])
        record = by_hash[original['sha256']]
        source_id = int(Path(rel).stem)
        if source_id in source_ids or Path(rel).parent.name != str(source_id)[:2]:
            raise ValueError('Duplicate or inconsistent numeric media path')
        source_ids.add(source_id)
        out = output / 'overlay' / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.exists() and sha(out) != record['wem_sha256']:
            raise ValueError('Existing overlay file differs')
        if not out.exists():
            shutil.copyfile(output / 'media' / record['wem'], out)
        if sha(out) != record['wem_sha256']:
            raise ValueError('Overlay checksum mismatch')
        overlay.append({'path': rel, 'source_id': source_id, 'id':record['id'],
                        'previous_sha256':original['sha256'], 'previous_bytes':original['bytes'],
                        'sha256': record['wem_sha256'], 'bytes': record['wem_bytes'],
                        'sample_count': record['sample_count'], 'sample_rate': record['sample_rate']})
    if seen != set(by_hash):
        raise ValueError('Incomplete package overlay')
    return overlay


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-dir', required=True, type=Path)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--menu-manifest', type=Path)
    parser.add_argument('--package-manifest', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    parser.add_argument('--encoder', required=True, type=Path)
    parser.add_argument('--decoder', required=True, type=Path)
    parser.add_argument('--target', default=-16., type=float, help='Integrated LUFS (exploration suggested -21)')
    parser.add_argument('--workers', default=6, type=int)
    args = parser.parse_args()
    args.output = workspace(args.output)
    if args.output.is_relative_to(args.source_dir.resolve()) or args.source_dir.resolve().is_relative_to(args.output):
        parser.error('Output must be separate from source files')
    if not -30 <= args.target <= -8 or args.workers < 1:
        parser.error('Invalid target/workers')
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output/'media').mkdir(exist_ok=True)
    baseline = json.loads(args.manifest.read_text(encoding='utf-8'))
    if baseline.get('errors'):
        raise ValueError('Input manifest has errors')
    tracks = list(baseline['media'])
    menu = json.loads(args.menu_manifest.read_text(encoding='utf-8')) if args.menu_manifest else None
    if menu:
        tracks.append(menu)
    unique = {}
    for record in tracks:
        previous = unique.setdefault(record['id'], record)
        if any(previous.get(key) != record.get(key) for key in ('source_sha256','wem_sha256','sample_count','quality')):
            raise ValueError('Conflicting media IDs')
    tracks = list(unique.values())
    results, errors = [], []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(normalize_record, record, args): record['id'] for record in tracks}
        for count, future in enumerate(as_completed(futures), 1):
            key = futures[future]
            try:
                record = future.result()
                results.append(record)
                n = record['normalization']
                print(f'{count}/{len(tracks)} OK {key}: {n["before"]["integrated"]:.1f} -> {n["after"]["integrated"]:.1f} LUFS, {n["after"]["true_peak"]:.1f} dBTP, limiter={n["limiter_used"]}', flush=True)
            except Exception as exc:
                errors.append({'id':key, 'error':str(exc)})
                print(f'{count}/{len(tracks)} ERROR {key}: {exc}', flush=True)
    results.sort(key=lambda r: r['id'])
    write_json(args.output/'all-results.json', {'tracks':len(results), 'errors':errors, 'media':results})
    if errors:
        return 1
    lookup = {r['id']:r for r in results}
    new_media = [{**lookup[r['id']], 'cue_keys': r.get('cue_keys', [])} for r in baseline['media']]
    summary = {**baseline, 'media':new_media, 'wem_bytes':sum(r['wem_bytes'] for r in new_media)}
    write_json(args.output/'manifest.json', summary)
    if menu:
        write_json(args.output/'menu-manifest.json', {**lookup[menu['id']], 'cue_keys': menu.get('cue_keys', [])})
    if args.package_manifest:
        write_json(args.output/'package-overlay.json', package_overlay(results, args.package_manifest, args.output))
    print(f'All {len(results)} tracks verified with target {args.target} LUFS.', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
