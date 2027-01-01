# Offline soundtrack loudness normalization

This code operates only on local audio files you provide. It does not acquire music or contain recordings, Wwise banks, embedded media, generated packages, game assets, or personal library metadata. Do not commit those inputs or outputs to a public repository.

## Requirements

- Python 3.12 or newer, FFmpeg with the `ebur128` and `alimiter` filters, available locally.
- A compatible local WAV-to-Wwise-Vorbis encoder (`wav2wem.py`) and independent `vgmstream-cli` decoder, supplied separately. The encoder must accept 48 kHz stereo signed 16-bit PCM and `--quality N`.
- Existing local source audio and an input manifest. `prepare_local_manifest.py` can create a baseline manifest from a local selection if no earlier conversion exists.

## Existing manifest

The default build command `convert` performs whole-file normalization at -16 LUFS; `package` applies static bank compensation. For upgrading a previously built package, the standalone normalizer expects an object with a `media` array. Each record has a unique `id`, `source` relative to the local source directory, `source_sha256`, `source_bytes`, `wem` filename (`<id>.wem`), previous `wem_sha256`/`wem_bytes`, `sample_rate` (48000), `channels` (2), exact `sample_count`, `quality`, and optional descriptive/cue fields. Existing manifests can carry other fields; those remain unchanged. Menu metadata uses the same record schema. For unconverted local files the prior media hash is `null` and size zero.

```text
python src/python/normalize.py --source-dir <local-audio-dir> --manifest <input.json> \
    --menu-manifest <optional-menu.json> --package-manifest <optional-package.json> \
    --output <new-output-dir> --encoder <local-wav2wem.py> \
    --decoder <local-vgmstream-cli> --target -16 --workers 6
```

The menu and package arguments are optional. The package manifest, if supplied, is either the build verification report with its `files` array or a standalone array of relative `path`, `sha256`, and `bytes` entries for previously installed files. Every `.wem` must correspond unambiguously to a normalized source by its old content hash; multiple distinct numeric source IDs may refer to the same recording. Package overlays are generated under `overlay/sd/wem/` using the previous numeric source-ID filenames; `package-overlay.json` records exact source IDs, old and new checksums, byte sizes and sample counts. No installed file is modified by this code.

## New exploration recordings

Prepare a local JSON array with one object per selected recording. `path` is either relative to, or contained in, your explicit local source directory. Optional `artist`, `title`, and `cue_keys` fields are preserved. The script refuses traversal outside that directory and duplicate file content. FFmpeg decodes all audio to count exact stereo frames before encoding.

```text
python src/python/prepare_local_manifest.py <local-selection.json> <local-source-dir> <new-baseline.json>
python src/python/normalize.py --source-dir <local-source-dir> --manifest <new-baseline.json> \
    --output <new-exploration-output-dir> --encoder <local-wav2wem.py> \
    --decoder <local-vgmstream-cli> --target -20 --workers 3
```

This is deliberately separate from combat normalization. Exploration should remain quieter than combat while still being internally balanced.

## Signal processing

For every local recording:

1. Verify its input SHA-256, then measure decoded 48 kHz stereo audio over the entire duration with FFmpeg's EBU R128 meter (integrated LUFS, true peak, loudness range).
2. Apply the difference between target and measured loudness as a constant gain. This preserves dynamic contrast. Only if the expected true peak is above the processing ceiling (-2 dBTP by default) insert a latency-compensated, oversampled 192 kHz peak limiter; no automatic make-up gain or extra compression.
3. Encode a new WEM with the same sample rate, channels and exact frame length and the caller's quality setting.
4. Independently decode the resulting WEM, verify its format and exact length, and re-measure the full decoded waveform. Accept only when integrated loudness matches the target within +/-0.5 LUFS and measured true peak is at or below -1 dBTP. If necessary, adjust gain and ceiling and repeat, failing explicitly after five attempts. Source files are checksum-verified again and never modified.
5. Save new hashes, byte counts, old/new loudness, true peak, loudness ranges, applied gain, processing ceiling and whether limiter was used. Valid sidecars permit safe restart only when the source checksum, prior/current WEM checksums and byte counts, loudness target, sample count, sample rate, channels and encoder quality match. Changed encoding settings require a fresh output directory rather than silently reusing stale media. A partial/conflicting output causes an explicit failure instead of overwriting it.

## Installing into a locally built Wwise bank

The generated WEMs have identical lengths but potentially different byte sizes. Numeric source identifiers remain unchanged; `bank_sizes.py` updates `MusicTrack.sources[].media_information.in_memory_media_size` for every reference to each source. It refuses missing source IDs, ambiguous overlay IDs, and stale original sizes. This prevents stale bank metadata with newly encoded streams. Copy the generated media overlay to a *new candidate package*, not a live package.

Use `bank_levels.py` before bank repacking to equalize differences in inherited Wwise gain. Static Wwise Volume properties add across a MusicTrack's parent hierarchy. The script sets only the track leaf's own static Volume to `requested_effective_volume - sum(ancestor_volumes)`, leaving shared playlists, switches, other tracks, state properties, dynamics, effects, and routes unchanged. Recommended effective node hierarchy targets: combat and menu -2.5 dB; exploration -4 dB. The function accepts distinct target gains per source ID. It refuses mixed tracks with conflicting targets, missing parents, cycles, and missing source IDs. A report gives per-reference ancestry and effective gain before/after, including dynamic state/RTPC/range presence.

```python
from bank_sizes import patch_bank_sizes
from bank_levels import compensate_track_volumes

# bank: already decoded soundbank JSON, overlay: normalized package-overlay.json
patch_bank_sizes(bank, overlay)
report = compensate_track_volumes(bank, {r['source_id']: -2.5 for r in overlay})
# For exploration, merge its additional source-ID/-4.0 dB targets before calling.
```

Static gain compensation does not override an output bus, music slider, state or RTPC changes, transition fades, virtual voice handling, filters, or effects. An in-game measurement remains important; menu and combat may route through different output buses. Repack and independently read back the candidate bank to verify object order, source byte sizes and static level targets before native gameplay testing. Never assume equal source loudness alone guarantees equal in-game volume.

## Tests

`python -m unittest discover -s tests -v` executes the local deterministic tests. The fixture audio consists only of basic test tones/silence generated in temporary directories; no copyrighted media is needed. Unit tests cover gain planning, decoded PCM loudness, peak ceiling handling, source preservation, exact sample counting, source-size patching and leaf gain compensation. Full WEM conversion separately verifies every recording.

### Validation against a locally built candidate

In the initial full candidate, 275 custom sources appeared in 282 MusicTrack references. Static hierarchy gains ranged from -5 to +12.1 dB; 243 references already inherited -2.5 dB. This explains why source loudness normalization alone would leave an audible imbalance of up to 17.1 dB. The leaf compensation changed 39 references and the re-packed/re-decoded bank had all 282 references at -2.5 dB (floating-point tolerance), preserving all 2,575 HIRC object identities/order. No tracked ancestor contained nonempty ranged modifiers, state-property/group structures or RTPCs. Different output-bus and gameplay conditions still need native playback testing, because those are intentionally left untouched.

The completed local v2 candidate independently decoded 275 combat/menu recordings at -16.3 to -16.0 LUFS, with a maximum true peak of -1.7 dBTP. A separate 20-recording exploration set measured -20.1 to -19.9 LUFS (maximum true peak -5.1 dBTP). Both sets retained original source checksums and exact frame counts. These are aggregate measurements from locally supplied sources, not distributed audio or fixed requirements for a private playlist.
