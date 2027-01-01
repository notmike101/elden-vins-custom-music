# Field boss playback and engagement

This update addresses the self-cancelling custom music route in the initial preview. For native field healthbar events, the cloned event retained a condition that asked whether the original **Field Battle BGM Active** state was set. Starting the custom BGM clears the original condition, so the same event treats its own music start as disengagement and stops it. The short initial audio match is not a successful sustained fight.

## Fix and boundaries

The builder still clones the matching local common event templates and changes their custom BGM calls. It replaces exactly three native field-BGM conditions per clone with distance checks against the exact actor parameter. The initial engagement check uses 120 game units and retention uses 160; the wider retention range reduces boundary cycling. The native AI-combat, healthbar, death, reset, and retry instructions remain unchanged. The same instruction indices, condition groups, layer and unrelated parameter mappings are preserved; the actor-binding byte offsets are adjusted deliberately for the replacement condition. If the template shape changes or the expected condition count is wrong, the builder aborts.

A developer must not assume this changes all engine-level routes: independent AI-only encounters use their existing music-only events, and named bosses use separate state/phase logic. Retain the original package to roll back; do not test with a personal save.

## Build or upgrade

For a fresh build, `src/python/build.py package` applies the fix automatically during field clone construction. For an older locally generated full package, retain the original external workspace with its baseline and full plan. After installing the pinned dependency compatibility edits described in [setup](setup.md), run:

~~~powershell
python src/python/build.py --workspace $work self-test-field
python src/python/build.py --workspace $work field-fix
~~~

The first command checks a synthetic three-condition clone, actor binding, radius, untouched unrelated instructions and stale-shape refusal. The second reads the existing locally generated EMEVD files and writes a separate `field-fixed-events` directory. It never changes the old package. The command independently re-reads each output and compares the full structural fingerprint. For this profile it generated 204 replacements in 68 clones across 63 maps.

Use the new `--field-events` argument to [build_candidate.py](../src/python/build_candidate.py) when composing the normalized/optional exploration upgrade into a separate candidate. No EMEVD files or proprietary data are distributed by this repository.

## Evidence and acceptance

An isolated native regression reproduced the original bug: the expected custom Tree Sentinel audio lasted about 1.046 seconds. With the field condition fix, a first native capture sustained the expected custom audio for 20 seconds, followed by a longer isolated run containing 116 contiguous one-second matching windows at steadily advancing source offsets. The native state trace showed one engage and no stop transition during the fight. A separate retreat test observed a single stop transition after 138.46 seconds, only after actual retreat and disappearance of the healthbar. A new isolated profile then retried the encounter on the integrated normalized v2 package, where the custom state remained active for more than 30 seconds and matched advancing audio offsets through 29.3 seconds despite game effects. This demonstrates the observed self-cancellation, retreat and representative retry are corrected. Death, other field bosses and broader interactions with exploration music still require the matrix in [validation and troubleshooting](validation.md). Audio captures and save files remain local and are not distributed.
