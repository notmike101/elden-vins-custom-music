# Prepare your local soundtrack

Use recordings you are authorized to access and adapt. This repository does not provide music acquisition instructions or a song library. Do not share your generated personal soundtrack or upload private recording metadata.

Generate the inventory from the public cue profile:

~~~powershell
$work = "C:\mod-work\elden-music"
python src/python/build.py --workspace $work inventory "$work\inventory.csv"
~~~

The CSV has four columns:

| Column | Meaning |
|---|---|
| cue_key | Stable encounter/phase route key; do not change |
| encounter | Descriptive encounter label from the profile |
| local_file | Path relative to your selected local music folder, or an absolute path within it |
| track_label | Optional local-only descriptive name |

The initial profile expects every listed cue, including main-menu. Multiple rows may reference a single local source intentionally. All Dancing Lion phases in the Belurat encounter must share a source where the native routing collapses them; the planner rejects phase assignments it cannot keep distinct. Other exceptions can be discovered through the local planning errors; do not force a guessed route.

The inventory is intentionally blank and contains no curated copyrighted song assignments. The track-label column, your file paths, input hashes and WEM hashes go only into local generated manifests, never Git.

The converter groups local sources, decodes to stereo 48 kHz signed 16-bit PCM, encodes via the pinned WEM encoder, confirms stream sample rate/channel count and duration, independently decodes with vgmstream, and verifies source and output hashes. The menu is represented separately as a manifest. Supported source file suffixes are opus, ogg, wav, flac, mp3, m4a and aac.

~~~powershell
python src/python/build.py --workspace $work convert --inventory "$work\inventory.csv" --music-root "C:\local-music"
~~~

The initial converter preserves normal audio dynamics but does not yet apply target loudness matching. Tracks with the same peak can still sound substantially louder or softer. Integrated loudness and true-peak validated normalization are planned.

## Troubleshooting

- Missing cue: fill the corresponding CSV record, not an unrelated song assignment.
- Outside source root: point --music-root at the intended dedicated local library folder, and use only files within it.
- WEM decoder disagreement: check the encoder and decoder versions. Do not ignore a duration mismatch.
- Cache conflict: leave the original successful output intact. Use a fresh workspace for re-encoding or intentional source changes.
- Multiple phases sharing a native container: the route planner reports the limitation. Assign one file to those cues or implement and verify distinct native state routing for that encounter.

## Loudness

The default local conversion targets -16 integrated LUFS for combat and title music, with independent decoded true peak at or below -1 dBTP. The separate exploration workflow uses a quieter target around -20 LUFS. See [normalization](normalization.md) for details.
