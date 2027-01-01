# Outdoor exploration rotation (native Wwise bank)

This module patches an existing locally decoded Elden Ring `cs_smain` music bank. It creates a cyclic outdoor playlist while preserving all preexisting boss/event music routes and the native exterior combat soundtrack.

## Inputs and outputs

Required inputs are the local bank's decoded directory (`soundbank.json` plus its original embedded media), a manifest describing already encoded and verified **local** exploration WEMs, the directory containing those WEMs, and the local native-compatible Wwise bank packer. No network or music acquisition is performed. You must supply your own legitimate local game and music files; do not put songs, game banks, decoded game data or generated game packages in this source repository.

Each manifest media row contains:

- `id`: unique string identifying the track.
- `wem`: simple filename in the provided media directory.
- `wem_bytes` and `wem_sha256`: verified byte count and SHA-256.
- `sample_rate`: 48000, `channels`: 2, and positive integer `sample_count`.

The recommended source content is about 20 distinct, long, instrumental, mellow yet epic tracks. Normalize separately to approximately -20 LUFS and a safe decoded true peak, then run this patch.

```powershell
python src/python/patch_exploration.py `
  --input-bank <local-decoded-bank-directory> `
  --manifest <normalized-exploration-manifest.json> `
  --media-dir <verified-exploration-wem-directory> `
  --output <new-output-directory> `
  --packer <local-bnk2json.exe> `
  --archive-keys <local-sd.txt> <local-sd_dlc02.txt>
```

`--archive-keys` is strongly recommended; it checks reserved media IDs against the names in the user's local archive path lists in addition to all referenced bank media IDs. The output directory must be new. Existing inputs are never overwritten.

The output comprises:

- `package/sd/cs_smain.bnk` with the new exploration graph.
- `package/sd/wem/95/*.wem` with only the supplied unique exploration media.
- `bank-work` and `bank-readback` for local diagnostics.
- `exploration-report.json` with precise changed routes, gate IDs, playlist order, source IDs, preserved specialized routes and the expected raw track durations.

Prepare a private JSON selection and perform the audio normalization steps described in [normalization](normalization.md); the resulting manifest and media directory are the inputs here.

Apply this patch **last**, after field-boss and normalized boss/media size corrections, using their current decoded bank directory as input. Copy only the resulting bank and exploration WEMs into the new candidate package's existing `sd` directory; do not overwrite unrelated game events, normalized boss WEMs, or profiles. Keep prior candidate intact for rollback.

## Integrated upgrade for existing packages

For an earlier locally generated package, use `src/python/build_candidate.py --help` for the one-step normalization overlay plus exploration composition. Supply the independently verified normalized package-overlay output, the existing local package, the local packer, and optional exploration manifest/media/archive lists. Pass `--field-events` with the separate checked overlay produced by [field-fix](field-bosses.md) when upgrading an old field package. It clones the package, validates original and replacement hashes, updates media sizes, applies exploration last and equalizes static leaf gain before pack/readback. The integrated build uses -4 dB effective static gain for exploration; the standalone exploration patch uses -4.5 dB. The source-normalization target remains approximately -20 LUFS. It never modifies the original package.

## Scope and safety

The patch locates the known master music switch and validates its state-group order before making changes. It selects 18 explicit outdoor place states, including DLC exterior regions, only on wildcard LoopCheck, enemy, and boss-battle paths. Ordinary wildcard and day/night exterior leaves are switched; intentional silence, short transition placeholders, standalone scripted segments, hub, interior, dungeon, named boss, and global LoopCheck routes are not touched. `Bgm_041_SnowUnder` and base fortress-interior categories are deliberately unmodified rather than guessed as open world.

For each modified native routing target, the new gate selects exploration on explicit `FieldNormal` or the default noncombat state and selects a faithful private clone of the original subtree on `FieldBattle`. The original subtree remains untouched because it may also be referenced by indoor or specialized routes. All combat source IDs, native clips, segment timings, child structure, state/RTPC settings, and old transition memberships are preserved; object and playlist item references are remapped within the clone as needed. The parent gate is neutral so it does not change native track volume. The exploration playlist uses the verified outdoor bus and a static effective object-chain gain of -4.5 dB relative to source (not a claim about game bus/user volume).

Each region-specific playlist uses a deterministic shuffled order of all local tracks, then continuous sequential playback: one repetition of each leaf, infinite root cycles. Day/night switch paths pointing to the same native target share the same gate and playlist. A move into a different native routing target can restart at its own deterministic order. No persistent random state is injected into the game. New exploration transition rules use immediate short fades so combat should not wait for a long exploration track to finish. This is a design and structural guarantee; native engine behavior needs an isolated gameplay acceptance test.

The packer must preserve HIRC order: children before parents. New HIRC and playlist-item IDs are allocated from a separate range, with collision checks; new external source IDs are in a distinct 950003000+ allocation. The packer readback must match all old and new object bodies/IDs/order (except derived serialized object sizes and harmless float roundoff) and all embedded original WEM hashes. Every copied external exploration WEM is checksum verified.

## Tests

Run `python -m unittest discover -s tests -v` from the repository root. The integration suite needs the user's locally decoded bank. Set environment variable `ELDEN_RING_LOCAL_BANK` to the full `soundbank.json` path to enable these optional tests. No game-bank fixtures are distributed.

Development validation on the user's existing v1 corrected bank: 8 structural tests passed; a 20-track synthetic-metadata roundtrip created 36 routes across 18 exterior states, 20 gates and 977 new HIRC objects while preserving 6 scripted/silence exterior paths. A separate three-tone synthetic **non-musical test** package with 8, 10 and 12-second signals (317, 503, 719 Hz) was encoded, independently decoded, packed, and read back with verified embedded WEM hashes.

Native gameplay acceptance must use an isolated copied save/profile and current field/normalization candidate, not the user's actual save:

1. In a quiet outdoor region, capture at least 35 seconds of game-only audio from the test package and verify all three expected frequencies, correct region order, approximate segment durations, and a repeat.
2. Trigger ordinary field combat and confirm the test tone stops promptly and native combat plays. Disengage and verify the exploration track returns.
3. Trigger Tree Sentinel (and additional field boss routes) and confirm their custom boss music remains continuous until death/disengage; exploration does not override it. Confirm retry transitions.
4. Confirm menu, major story boss, indoor dungeon, DLC and special silence/native event paths remain unaffected.
5. Repeat with the verified locally supplied exploration tracks and normalized boss soundtrack before deploying. Never install the synthetic test-tone package in the live profile.

If the source library lacks fitting songs, do not substitute heavy boss music silently. Obtain explicit suitable local audio first or omit exploration from the actual deployed profile; the configurable rotation remains ready for verified tracks.

A full local 20-track playlist (2 hours, 31 minutes, 35 seconds of distinct original instrumental recordings) was independently encoded and verified at -20.1 to -19.9 LUFS, with maximum true peak -5.1 dBTP. It was packed and independently read back with the corrected event overlay and normalized soundtrack. The final corrected candidate contains 496 local package files, 295 custom WEM sources, and 1,846,119,271 bytes; the bank and media are unchanged from the earlier build, with only verified local event updates. These measurements describe one specific authorized local build, not a guaranteed size or downloadable release. No media, manifests, game assets, or native captures are distributed. Isolated native playback of the integrated synthetic test package subsequently produced the complete 8-, 12- and 10-second sequence (317, 719 and 503 Hz non-musical diagnostic tones), then returned to the first tone. Native WEM open order matched the planned source sequence. These diagnostic signals verify playlist advance and wraparound without exposing music. The integrated retry also interrupted exploration when the Tree Sentinel custom combat track began and sustained its expected playback. A separate stationary native A/B test also demonstrated that the correct release parameter restores diagnostic exploration playback, whereas deliberate silence does not. This is the event-side fix in [field bosses](field-bosses.md), and it preserves the same original exploration bank. Ordinary field combat, broader field bosses, and native playback of the complete exploration set remain separate acceptance checks.
