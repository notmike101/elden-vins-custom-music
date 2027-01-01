"""Encode only recordings supplied by the operator; no network audio acquisition."""
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from workspace import PROFILE, workspace

def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def catalog():
    with (PROFILE / "cues.csv").open(encoding="utf-8-sig", newline="") as stream:
        return {r["cue_key"]: r for r in csv.DictReader(stream)}

def inventory_template(path):
    with Path(path).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["cue_key", "encounter", "local_file", "track_label"])
        for key, row in catalog().items():
            writer.writerow([key, row["encounter"], "", ""])

def read_inventory(path, media_root):
    """Resolve only existing regular audio files under the configured local root."""
    media_root = Path(media_root).resolve(strict=True)
    path = Path(path)
    expected = catalog()
    groups, seen = {}, set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"cue_key", "local_file"}.issubset(reader.fieldnames or []):
            raise ValueError("Inventory requires cue_key and local_file columns.")
        for row in reader:
            key = row["cue_key"].strip()
            if key not in expected or key in seen:
                raise ValueError(f"Unknown or duplicate cue: {key}")
            seen.add(key)
            if not row["local_file"].strip():
                raise ValueError(f"Missing local audio for {key}")
            source = (media_root / row["local_file"]).resolve(strict=True)
            if media_root not in source.parents or not source.is_file():
                raise ValueError(f"Source outside local music root: {key}")
            if source.suffix.lower() not in {".opus", ".ogg", ".wav", ".flac", ".mp3", ".m4a", ".aac"}:
                raise ValueError(f"Unsupported audio type: {key}")
            group = groups.setdefault(source, {"cue_keys": [], "label": row.get("track_label", "").strip() or source.stem})
            group["cue_keys"].append(key)
    if seen != set(expected):
        raise ValueError("Missing cues: " + ", ".join(sorted(set(expected) - seen)))
    return groups

def run(*args):
    p = subprocess.run([str(a) for a in args], check=True, capture_output=True, text=True, errors="replace")
    return p.stdout + p.stderr

def encode(root, source, group, ffmpeg, encoder, decoder):
    media = root / "media"
    media.mkdir(exist_ok=True)
    digest = sha256(source)
    key = digest[:20]
    output = media / f"{key}.wem"
    record = media / f"{key}.json"
    if record.exists() or output.exists():
        if not record.is_file() or not output.is_file():
            raise ValueError(f"Incomplete existing conversion: {key}")
        cached = json.loads(record.read_text(encoding="utf-8"))
        if cached["source_sha256"] != digest or cached["wem_sha256"] != sha256(output):
            raise ValueError(f"Existing conversion does not match: {key}")
        return {**cached, "cue_keys": group["cue_keys"], "song": group["label"]}
    with tempfile.TemporaryDirectory(prefix="wem-", dir=root) as folder:
        d = Path(folder)
        pcm, wem, decoded = d / "in.wav", d / "out.wem", d / "decoded.wav"
        run(ffmpeg, "-nostdin", "-v", "error", "-i", source, "-map", "0:a:0", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", pcm)
        with wave.open(str(pcm)) as w:
            frames = w.getnframes()
            if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (48000, 2, 2) or frames <= 0:
                raise ValueError("Unexpected intermediate WAV")
        run(sys.executable, encoder, pcm, wem, "--quality", "6")
        info = run(decoder, "-m", wem)
        sample_count = re.search(r"stream total samples: (\d+)", info)
        if not sample_count or int(sample_count.group(1)) != frames or not all(token in info for token in ("Custom Vorbis", "channels: 2", "sample rate: 48000 Hz")):
            raise ValueError("WEM format or duration does not match")
        run(decoder, "-o", decoded, wem)
        with wave.open(str(decoded)) as w:
            if (w.getnframes(), w.getnchannels(), w.getframerate()) != (frames, 2, 48000):
                raise ValueError("Independent decode mismatch")
        data = {
            "id": key, "song": group["label"], "cue_keys": group["cue_keys"],
            "source": source.name, "source_bytes": source.stat().st_size,
            "source_sha256": digest, "wem": output.name, "wem_bytes": wem.stat().st_size,
            "wem_sha256": sha256(wem), "sample_rate": 48000, "channels": 2,
            "sample_count": frames, "quality": 6,
        }
        if sha256(source) != digest or output.exists() or record.exists():
            raise ValueError("Input or output changed during encoding")
        wem.rename(output)
        temp = record.with_suffix(".tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(record)
        return data

def convert(inventory, media_root):
    root = workspace()
    groups = read_inventory(inventory, media_root)
    ffmpeg = os.environ.get("FFMPEG", "ffmpeg")
    encoder = root / "tools/wem-encoder/wav2wem.py"
    decoder = root / "tools/vgmstream/vgmstream-cli.exe"
    # No downloader or network operation; the upstream encoder should be built beforehand.
    if not encoder.is_file() or not (encoder.parent / "build/encode.exe").is_file() or not decoder.is_file():
        raise FileNotFoundError("Install the pinned local encoder and independent decoder first.")
    boss, menu, by_content = [], None, {}
    for count, (source, group) in enumerate(groups.items(), 1):
        rec = encode(root, source, group, ffmpeg, encoder, decoder)
        if "main-menu|1" in rec["cue_keys"]:
            menu = {**rec, "cue_keys": ["main-menu|1"]}
        boss_keys = [key for key in rec["cue_keys"] if key != "main-menu|1"]
        if boss_keys:
            if rec["id"] in by_content:
                by_content[rec["id"]]["cue_keys"].extend(boss_keys)
            else:
                entry = {**rec, "cue_keys": boss_keys}
                by_content[rec["id"]] = entry
                boss.append(entry)
        print(f"{count}/{len(groups)} validated", flush=True)
    if menu is None or sum(len(x["cue_keys"]) for x in boss) != len(catalog()) - 1:
        raise ValueError("Incomplete soundtrack conversion")
    for name, data in (
        ("manifest.json", {"tracks": len(boss), "cues": len(catalog()) - 1, "media": boss}),
        ("menu-manifest.json", menu),
    ):
        target = root / name
        temp = target.with_suffix(".tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(target)
    print(f"Validated {len(catalog())} cues from {len(by_content)} boss recordings plus menu.")
