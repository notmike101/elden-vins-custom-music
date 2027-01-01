# Field boss playback and engagement

This update addresses the self-cancelling custom music route in the initial preview. For native field healthbar events, the cloned event retained a condition that asked whether the original **Field Battle BGM Active** state was set. Starting the custom BGM clears the original condition, so the same event treats its own music start as disengagement and stops it. The short initial audio match is not a successful sustained fight.

## Fix and boundaries

The builder still clones the matching local common event templates and changes their custom BGM calls. It replaces exactly three native field-BGM conditions per clone with distance checks against the exact actor parameter. The initial engagement check uses 120 game units and retention uses 160; the wider retention range reduces boundary cycling. The native AI-combat, healthbar, death, gameplay reset, and retry instructions remain unchanged. The same instruction indices, condition groups, layer and unrelated parameter mappings are preserved; the actor-binding byte offsets are adjusted deliberately for the replacement condition. If the template shape changes or the expected condition count is wrong, the builder aborts.

A second problem appeared after the first fix: a custom field boss could end combat successfully but leave ordinary outdoor music silent until a later location or session reset. The generated healthbar clone sent native music parameter `-2` on exit, which requests deliberate silence; generated AI-only music events also sent `-2` after the proper `-1` release. A stationary same-location native A/B test demonstrated that `-2` suppressed outdoor playback throughout the observation window, while `-1` releases the custom boss route and immediately restores exploration without movement or bank changes. A proposed bank-route fallback did not pass native testing and is not included.

The final event fix changes only the two generated field-clone stops from `-2` to `-1`, and removes only the redundant deliberate-silence instruction from generated AI-only event exits. It preserves their ordinary reset, waits and restart, and never changes deliberate silence in native or arena/major boss events. Exact clone identity, parameter, instruction count and binding/shape are checked.

A developer must not assume this changes all engine-level routes: independent AI-only encounters retain their existing music-only event logic except for the corrected exit sequence, and named bosses use separate state/phase logic. Retain the original package to roll back; do not test with a personal save.

## Build or upgrade

For a fresh build, `src/python/build.py package` applies the fix automatically during field clone construction. For an older locally generated full package, retain the original external workspace with its baseline and full plan. After installing the pinned dependency compatibility edits described in [setup](setup.md), run:

~~~powershell
python src/python/build.py --workspace $work self-test-field
python src/python/build.py --workspace $work field-fix
~~~

The first command checks synthetic three-condition feedback, actor binding, radii, native reset operands, removal of the redundant AI exit instruction, untouched unrelated instructions and stale-shape refusal. The second reads the existing locally generated EMEVD files and writes a separate `field-fixed-events` directory. It never changes the old package. The command independently re-reads each output and compares the full structural fingerprint. For this profile it generated 204 feedback-condition replacements and 136 reset operands in 68 field clones, and removed 48 deliberate-silence instructions from 48 generated AI-only events across 100 unique maps.

Use the new `--field-events` argument to [build_candidate.py](../src/python/build_candidate.py) when composing the normalized/optional exploration upgrade into a separate candidate. No EMEVD files or proprietary data are distributed by this repository.

## Evidence and acceptance

An isolated native regression reproduced the original bug: the expected custom Tree Sentinel audio lasted about 1.046 seconds. With the field condition fix, a first native capture sustained the expected custom audio for 20 seconds, followed by a longer isolated run containing 116 contiguous one-second matching windows at steadily advancing source offsets. The native state trace showed one engage and no stop transition during the fight. Before the final reset fix, a separate retreat test observed a single deliberate-silence transition after 138.46 seconds, only after actual retreat and disappearance of the healthbar. That verified disengagement timing but did not verify exploration resumption. A new isolated profile then retried the encounter on the integrated normalized v2 package, where the custom state remained active for more than 30 seconds and matched advancing audio offsets through 29.3 seconds despite game effects. This demonstrates the observed self-cancellation and representative retry are corrected. The separate same-location A/B reset test demonstrated resumed diagnostic exploration playback with the unchanged bank after native `-1`, but not after `-2`. Native death, other field bosses and broader interactions with exploration music still require the matrix in [validation and troubleshooting](validation.md). Audio captures and save files remain local and are not distributed.
