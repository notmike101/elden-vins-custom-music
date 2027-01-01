"""Local-only build entrypoint. Never installs or launches the game."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from convert_local_audio import convert, inventory_template, sha256
from workspace import PROFILE, REPO, workspace

SCRIPTS = Path(__file__).resolve().parent
PLAN_SCRIPTS = [
    "inspect-vanilla-bank.py", "resolve-event-callgraph.py", "match-resolved-routes.py",
    "plan-major-states.py", "plan-location-verified.py", "plan-custom-common.py",
    "plan-custom-expanded.py", "plan-custom-evergaol.py", "plan-custom-vins.py",
    "plan-custom-field.py", "plan-custom-night.py", "plan-custom-full.py",
]

def run(*args):
    subprocess.run([str(x) for x in args], check=True)

def dotnet(which, root, *args):
    project = REPO / "src/dotnet" / which / (which + ".csproj")
    dependency = root / "tools/SoulsFormatsNEXT"
    run("dotnet", "run", "--project", project, "-c", "Release", f"-p:SoulsFormatsRoot={dependency}", "--", root, *args)

def prepare(root, game, vins):
    game, vins = Path(game).resolve(strict=True), Path(vins).resolve(strict=True)
    baseline = root / "deck-baseline"
    if baseline.exists():
        raise FileExistsError("Choose a fresh workspace; baseline exists.")
    if any(root == source or root in source.parents or source in root.parents for source in (game, vins)):
        raise ValueError("Game and Vins inputs must be outside the build workspace.")
    file_pairs = [
        (game / "regulation.bin", baseline / "game/regulation.bin"),
        (game / "oo2core_6_win64.dll", baseline / "game/oo2core_6_win64.dll"),
        (game / "sd/cs_smain.bnk", baseline / "vanilla-bank/sd-cs_smain.bnk"),
        (vins / "regulation.bin", baseline / "vins/regulation.bin"),
    ]
    dir_specs = [
        (game / "event", baseline / "vanilla-event", "*.emevd.dcx", True),
        (game / "map/MapStudio", baseline / "maps", "*.msb.dcx", True),
        (game / "msg/engus", baseline / "game/msg/engus", "item*.msgbnd.dcx", True),
        (vins / "event", baseline / "vins/event", "*.emevd.dcx", True),
        (vins / "map/MapStudio", baseline / "vins-maps", "*.msb.dcx", False),
        (vins / "msg", baseline / "vins/msg", "item*.msgbnd.dcx", True),
    ]
    for source, target in file_pairs:
        if not source.is_file():
            raise FileNotFoundError(source)
    for source, target, pattern, required in dir_specs:
        if required and not any(source.glob(pattern)):
            raise FileNotFoundError(f"No {pattern} in {source}")
    for source, target in file_pairs:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    for source, target, pattern, required in dir_specs:
        target.mkdir(parents=True, exist_ok=True)
        for entry in source.glob(pattern):
            if entry.is_file():
                shutil.copyfile(entry, target / entry.name)
    bank = baseline / "vanilla-bank/sd-cs_smain.bnk"
    run(root / "tools/yonder-source/external/rewwise/bnk2json.exe", bank)
    if not (bank.with_suffix("") / "soundbank.json").is_file():
        raise RuntimeError("Bank decoder did not produce expected JSON.")
    print("Prepared read-only copies of unpacked local game/Vins inputs.")

def plan(root):
    dotnet("game-inspect", root)
    dotnet("game-inspect", root, "--dump-msb")
    dotnet("game-inspect", root, "--entity-refs", PROFILE / "ai-actors.txt")
    for script in PLAN_SCRIPTS:
        run(sys.executable, SCRIPTS / script)
    major = json.loads((root / "deck-baseline/major-state-plan.json").read_text())
    custom = json.loads((root / "deck-baseline/custom-full-plan.json").read_text())
    if major["errors"]:
        raise ValueError("Major state planning reported errors; inspect the local report.")
    count = sum(len(x["cues"]) for x in major["plan"] + custom["plan"])
    if count != 283:
        raise ValueError(f"Expected 283 boss cues, got {count}.")
    print("Profile resolved 283 boss cues against local effective game data.")

def package(root):
    candidate = root / "custom-full-candidate"
    if candidate.exists() or (root / "starter-pack").exists() or (root / "phase-fixed-events").exists():
        raise FileExistsError("Use a fresh build workspace to avoid overwriting prior outputs.")
    run(sys.executable, SCRIPTS / "build-starter-pack.py")
    dotnet("game-patch", root, candidate.name, "custom-full-plan.json")
    run(sys.executable, SCRIPTS / "build-custom-common-bank.py", candidate.name, "custom-full-plan.json")
    dotnet("game-patch", root, "--phase-fix")
    for event in (root / "phase-fixed-events").glob("*.emevd.dcx"):
        shutil.copyfile(event, candidate / "package/event" / event.name)
    verify(root)

def verify(root):
    candidate = root / "custom-full-candidate"
    package = candidate / "package"
    initial = json.loads((root / "starter-pack/starter-manifest.json").read_text())
    extended = json.loads((candidate / "custom-route-manifest.json").read_text())
    expected = {}
    for route in initial["routes"]:
        old = expected.setdefault(route["source_id"], route["sha256"])
        if old != route["sha256"]:
            raise ValueError("Conflicting output source IDs")
    for route in extended["routes"]:
        for track in route["tracks"]:
            old = expected.setdefault(track["source"], track["sha256"])
            if old != track["sha256"]:
                raise ValueError("Conflicting output source IDs")
    media_files = list((package / "sd/wem").rglob("*.wem"))
    actual = {int(path.stem): sha256(path) for path in media_files}
    if len(actual) != len(media_files):
        raise ValueError("Duplicate numeric source IDs in package")
    if actual != expected:
        raise ValueError("Media package hashes do not match generated mapping.")
    if initial["cues"] + extended["cues"] != 284:
        raise ValueError("Incomplete cue routing.")
    for required in ("regulation.bin", "sd/cs_smain.bnk", "unlock_wwise_states_er.dll"):
        if not (package / required).is_file():
            raise FileNotFoundError(required)
    allowed = {".wem", ".bnk", ".dcx", ".bin", ".dll"}
    files = []
    for path in sorted(package.rglob("*")):
        if path.is_file():
            if path.suffix.lower() not in allowed:
                raise ValueError(f"Unexpected packaged file: {path.name}")
            files.append({"path": path.relative_to(package).as_posix(), "sha256": sha256(path), "bytes": path.stat().st_size})
    report = {"cue_count": 284, "media_count": len(actual), "files": files}
    (candidate / "package-verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Verified 284 cues, {len(actual)} output WEM IDs, {len(files)} locally generated package files.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    inventory = sub.add_parser("inventory")
    inventory.add_argument("output")
    stage = sub.add_parser("prepare")
    stage.add_argument("--game", required=True)
    stage.add_argument("--vins", required=True)
    encode = sub.add_parser("convert")
    encode.add_argument("--inventory", required=True)
    encode.add_argument("--music-root", required=True)
    encode.add_argument("--target", type=float, default=-16.0)
    encode.add_argument("--workers", type=int, default=6)
    sub.add_parser("plan")
    sub.add_parser("package")
    sub.add_parser("verify")
    sub.add_parser("field-fix", help="Upgrade old field/AI event clones into a separate overlay; requires preserved baseline and old package")
    sub.add_parser("self-test-field", help="Run synthetic field feedback and native reset regression")
    args = parser.parse_args()
    root = workspace(args.workspace)
    os.environ["ELDEN_MUSIC_WORKSPACE"] = str(root)
    if args.command == "inventory":
        output = Path(args.output).resolve()
        if root not in output.parents:
            raise ValueError("Inventory belongs in the private workspace.")
        inventory_template(output)
    elif args.command == "prepare":
        prepare(root, args.game, args.vins)
    elif args.command == "convert":
        convert(args.inventory, args.music_root, args.target, args.workers)
    elif args.command == "plan":
        plan(root)
    elif args.command == "package":
        package(root)
    elif args.command == "verify":
        verify(root)
    elif args.command in ("field-fix", "self-test-field"):
        dotnet("game-patch", root, "--" + args.command)

if __name__ == "__main__":
    main()
