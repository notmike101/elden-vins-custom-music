# Validation and troubleshooting

A successful build is necessary, not sufficient. Validate the native game behavior on an isolated profile and test save; the operating user's ordinary save is never a test fixture.

## Build-time checks

- Local audio source and output SHA256 hashes match the conversion manifest.
- WEM is independently decoded at 48 kHz stereo with exact sample count; whole-file loudness and true peak meet the target.
- Static gain and media byte sizes are checked against the independently packed/read-back bank.
- Optional exploration structure has distinct rotation sources, validated collision-free IDs and preserved combat routes.
- Major-state planning identifies ambiguous/missing phases rather than silently reusing an unrelated cue.
- Per-encounter actor/callsite observations agree with the local map data and exact expected instructions.
- All unrelated regulation binder files remain byte-identical.
- New/old regulation rows and patched event instructions survive re-read.
- The re-decoded Wwise decision tree contains every new state and preserves pre-existing routes.
- Media file identities and expected route IDs match the final package; the package contains no private scratch reports.

Synthetic unit tests cover the input inventory boundary and normal workspace behavior. A build run using real authorized files is still needed to validate the external toolchain and compatibility profile.

## Native test matrix

Use an isolated offline game profile and test save. Do not use a personal save for automated tests; do not enter public multiplayer.

| Case | Acceptance criterion |
|---|---|
| Startup/title menu | Correct custom track starts and remains audible; no bank load errors |
| Major boss first phase | Correct track, continuous playback through an extended fight |
| Multi-phase boss | Distinct expected phase switch; sustained next phase |
| Standard field boss | Correct track continues throughout at least 90 seconds of engagement or until normal fight end |
| AI engagement route | Correct track starts only when the target actually engages, clears on leaving the encounter |
| Death or retreat | Fight music stops appropriately; native release restores eligible outdoor music without movement or reload |
| Retry/re-enter | Same assigned cue starts correctly again |
| Exploration | With optional rotation enabled, noncombat track selection/advance works, combat preempts it and exploration resumes |
| Mix/loudness | Measured integrated loudness and true peak are consistent and transitions sound balanced |

Earlier prototype evidence showed the menu and representative boss/field source file opening and audio actually matching the expected local file, including a retry. It did not establish sustained playback of every field fight. User testing subsequently identified a field-music early-stop regression. Do not equate an open-file trace, short correlation match or correct state hash to an entirely working soundtrack.

## Common problems

**All custom audio is silent:** check the actual ME3 overlay priority, source IDs and dependency order in the Wwise HIRC graph. Re-decoding alone does not prove native playback.

**Track starts then stops in a field fight:** the initial preview contained a self-cancelling native Field Battle BGM Active condition. See [the field feedback correction and upgrade](field-bosses.md). Preserve private diagnostic evidence, identify the exact stop/reset path, and check both native healthbar and AI routes if a problem persists. Do not disable unrelated game events blindly.

**Exploration stays silent after custom field combat:** confirm that the generated field/AI exit uses the native release instruction, not deliberate silence; see [field boss diagnostics](field-bosses.md). Do not replace the Wwise bank with guessed wildcard routes.

**Wrong encounter plays:** confirm the actor, effective event map, exact state and route. Duplicate enemy names are insufficient. A mod version change can alter the callsite.

**A package won't start:** validate the user-supplied unlock DLL's compatible version, package order, local game path and isolated save configuration. Do not change the user's unmodded profile as a workaround.

**New version of Elden Ring or Vins:** regenerate a baseline for the exact installation, run all builders and native checks, and document the new compatibility profile rather than reusing potentially stale offsets.

## Broader runtime sweep

The current compatible route profile has 236 encounter groups and 281 phase states covering 274 unique custom boss media sources, plus the separately handled menu source. The planned isolated sweep distinguishes state/asset routing from native matched playback; it does not replace real fight, phase, death, retreat or retry tests. Report exact verified coverage and failures rather than treating a structural route count as proof that every fight works.
