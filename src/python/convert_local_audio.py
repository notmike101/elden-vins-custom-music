"""Encode only recordings supplied by the operator; no network audio acquisition."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import hashlib
import json
import os
from pathlib import Path
from workspace import PROFILE, workspace
from normalize import normalize_record
from prepare_local_manifest import prepare_local_manifest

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

def convert(inventory, media_root, target=-16.0, workers=6):
    root = workspace()
    media_root = Path(media_root).resolve(strict=True)
    if root.is_relative_to(media_root) or media_root.is_relative_to(root):
        raise ValueError("Music source and generated workspace must be separate.")
    groups = read_inventory(inventory, media_root)
    ffmpeg = os.environ.get("FFMPEG", "ffmpeg")
    encoder = root / "tools/wem-encoder/wav2wem.py"
    decoder = root / "tools/vgmstream/vgmstream-cli.exe"
    if not encoder.is_file() or not (encoder.parent / "build/encode.exe").is_file() or not decoder.is_file():
        raise FileNotFoundError("Install the pinned local encoder and independent decoder first.")
    if not -30 <= target <= -8 or workers < 1:
        raise ValueError("Invalid target loudness or worker count")
    # Merge duplicate file content while preserving every cue assignment.
    content_groups = {}
    for source, group in groups.items():
        digest = sha256(source)
        item = content_groups.setdefault(digest, {"source": source, "cue_keys": [], "label": group["label"]})
        item["cue_keys"].extend(group["cue_keys"])
    selection = [
        {"path": str(group["source"]), "cue_keys": group["cue_keys"], "title": group["label"]}
        for group in content_groups.values()
    ]
    baseline = prepare_local_manifest(selection, media_root, ffmpeg)
    (root / "media").mkdir(exist_ok=True)
    args = argparse.Namespace(source_dir=media_root, output=root, ffmpeg=ffmpeg,
                              encoder=encoder, decoder=decoder, target=target)
    records = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = {pool.submit(normalize_record, row, args): row for row in baseline["media"]}
        for count, future in enumerate(as_completed(pending), 1):
            row = pending[future]
            result = future.result()
            # The physical media cache is independent of changes to cue assignment.
            records.append({**result, "cue_keys": row["cue_keys"], "song": row["song"]})
            print(f"{count}/{len(pending)} normalized and independently decoded", flush=True)
    boss, menu = [], None
    for rec in sorted(records, key=lambda x: x["id"]):
        if "main-menu|1" in rec["cue_keys"]:
            menu = {**rec, "cue_keys": ["main-menu|1"]}
        boss_keys = [key for key in rec["cue_keys"] if key != "main-menu|1"]
        if boss_keys:
            boss.append({**rec, "cue_keys": boss_keys})
    if menu is None or sum(len(x["cue_keys"]) for x in boss) != len(catalog()) - 1:
        raise ValueError("Incomplete soundtrack conversion")
    for name, data in (
        ("manifest.json", {"tracks": len(boss), "cues": len(catalog()) - 1, "media": boss}),
        ("menu-manifest.json", menu),
    ):
        target_path = root / name
        temp = target_path.with_suffix(".tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(target_path)
    print(f"Validated {len(catalog())} cues from {len(records)} unique local recordings.")
