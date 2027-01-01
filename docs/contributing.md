# Contributing and repository hygiene

This public repository may contain original mod code, game compatibility identifiers, synthetic test fixtures, short factual observations and documentation. It must not contain any user's actual soundtrack or proprietary game content.

Do not commit:

- Audio recordings, soundtrack assignments, local music inventory, source hashes of private recordings, or search/download scripts.
- Extracted/modified game binaries, bank JSON dumps, WEM/BNK, EMEVD, regulation, full map data, archives or game text dumps.
- Third-party executables, DLLs, embedded keys or dependency copies.
- Game saves, traces, screenshots of personal gameplay, private paths, cookies, tokens, credentials or machine-specific configuration.

Build and test in an external workspace. Check git diff --cached and git ls-files before every commit. Use an explicit allowlist and inspect any new file. Exclusions in .gitignore are defense in depth, not a license or privacy guarantee.

Test code using synthetic data, and keep real local game validation reports out of Git. Document reproducible steps and summarize factual results without embedding protected or private material. A static check is not proof of gameplay behavior.

Use topical commits and attributable bot identity where applicable; include the repository owner's co-author trailer for agent-authored changes in accordance with their workflow. For bot-opened PRs, request the owner's review. Do not request automated review from someone else's account without its user's explicit approval. Tag each attempted release with a unique semantic preview version; a tag must not imply a passed validation gate or include private build outputs.
