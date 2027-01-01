# Agent guidance

## Purpose and boundaries

Maintain the original source-only Elden Vins custom music build system. All music, game data, dependencies, generated reports, and packages must remain outside the checkout. Never attempt external music acquisition. See docs/contributing.md for the publication allowlist.

Source files are under src/python and src/dotnet; the compatibility profile is profiles/vins-1.9.1. The Python entry point is src/python/build.py.

## Commands

- Pure Python regressions: python -m unittest discover -s tests -v
- Synthetic C# field regression: python src/python/build.py --workspace <external workspace> self-test-field
- CLI discovery: python src/python/build.py --help
- Full isolated build: follow docs/setup.md and docs/build.md with authorized local assets, the correct versions, and an external workspace.

Do not use Python -O: compatibility assertions are intentional safety checks. Keep .NET binaries and intermediate directories ignored. Do not copy third-party tooling into the source tree.

## Changes and verification

Before changing a route, inspect the effective local map, exact actor/callsite, state tree and phase semantics. Reproduce failures before attempting fixes. Verify write/readback, then actual native behavior; a successful compile or brief file-open event is not sustained playback.

Always use an isolated offline profile and separate test save. Do not launch an existing normal save or switch the user's profile without the owner's informed authorization. Keep previous known working packages unchanged. Use the smallest effective change and update documentation with real evidence and limitations.

All JS added in the future must use @notmike101/eslint-config-js and @notmike101/eslint-config-jsdoc and pass ESLint with --max-warnings 0. Declare explicit JSDoc types rather than generic object.

## Git and releases

Never commit or distribute copyrighted recordings, proprietary game content, third-party binaries, private local manifests, secrets, or local test captures. Use the default agent bot identity for agent commits and the required owner co-author trailer. Bot PRs must explicitly request notmike101 as reviewer. Ask before posting @codex review under the owner's personal account. Use draft PRs only while work is incomplete; promote once ready for review. Tag each version, including unsuccessful previews, with honest validation status and source-only contents.
