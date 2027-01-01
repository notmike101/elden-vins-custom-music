# Architecture and compatibility profile

The design uses the game's native Wwise playback rather than an external music player. The game selects named BGM states; the package modifies the relevant Wwise state tree, data and locally supplied WEM recordings. Original ambient/SFX/gameplay data are not intentionally replaced by the boss soundtrack.

## Source layout

~~~text
src/python/
  build.py                       CLI orchestration; isolated workspace
  workspace.py                   Workspace guard and profile path
  convert_local_audio.py         Local-only media and manifest generation
  inspect-vanilla-bank.py        Resolve original Wwise arguments/routes
  resolve-event-callgraph.py     Resolve direct/common event calls
  match-resolved-routes.py       Match encounter names, map and actor candidates
  plan-major-states.py           Existing named major boss routes and phases
  plan-location-verified.py      Quarantine ambiguous map/actor matches
  plan-custom-*.py               Version-specific incremental routing profiles
  build-starter-pack.py          Patch existing major and menu bank graph
  build-custom-common-bank.py    Add per-encounter state/phase graphs
  reorder-full-bank.py           Diagnostic recovery of child-first HIRC order
src/dotnet/game-inspect/          Local binary metadata reader
src/dotnet/game-patch/            Regulation and event patcher + readback verification
profiles/vins-1.9.1/             Public compatibility cue keys and actor IDs
tests/                           Synthetic, source-only regression tests
~~~

The legacy prototype scripts retain their intermediate JSON layouts. The public CLI keeps them in an external workspace and limits all media handling to local user-supplied files.

## Routing

1. Collect effective Vins EMEVD calls against the matching base-game map and regulation metadata.
2. Resolve actual encounter map/entity identity, not just display name. Some actors share names or move across adjacent tiles.
3. Reuse existing major boss states where separate native phases already exist.
4. Allocate new per-encounter state names and regulation rows where native routes are shared. Attach custom branches under the native enemy-state wildcard path without replacing existing unrelated routes.
5. Drive routes through three kinds of event linkage: exact native BGM call arguments, cloned field-healthbar transitions, and music-only AI engagement events where a verified per-encounter BGM call is absent.
6. For phase transitions, prefer real game-native signals. Use documented HP thresholds only for cases without an exact phase signal. Some gameplay phases do not expose a distinct engine music state.

The native event patcher verifies expected instruction opcode, template ID, actor, argument offset and value before changing them. It preserves parameter indexing and checks serialized events after a write/read. It adds music-only state calls; it is not intended to alter AI, health, flags, or normal game progression.

## Wwise details

Each custom route consists of phase switch, sequence container, segment and track; its media source IDs point to streamed local WEM files. Segment duration is derived from the decoded sample count at the actual sample rate. The encoder confirms no sample-count mismatch. Custom object IDs and WEM source IDs are collision checked.

Wwise HIRC object order matters. In the full prototype, appending new parent objects after the master produced silence, even when every file and route was serialized correctly. The corrected builder inserts new track/segment/container/switch objects in child-first order ahead of the master and verifies the decision tree after re-decoding. This is a useful reminder that structural validation alone is not playback proof.

## Version scope

Field healthbar timing is under active investigation because entering a field fight triggered the correct initial cue but playback stopped prematurely. The currently published implementation is development preview. AI engagement and native healthbar routes must both be tested through sustained combat, retreat, death and re-entry before claiming that the issue is fixed.

Exploration rotation and integrated loudness matching are separate changes: preserve the original non-combat switch precedence and confirm that combat immediately takes precedence, exploration resumes correctly, and transitions are audibly balanced. Keep original region routing until that behavior is tested.
