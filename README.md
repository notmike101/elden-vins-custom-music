# Elden Vins Custom Music

Build your own local soundtrack package for **Elden Vins**, an Elden Ring + Shadow of the Erdtree mod, including separate boss phases, repeat encounters and the title screen. The toolkit generates custom Wwise routes, event patches and streamed WEM files from your own recordings.

**No music, proprietary game assets, prebuilt game modifications, or third-party binaries are distributed here.** Supply your own authorized local audio and game/mod installation. The generated package is private to its builder.

## Current status

Development preview. The initial implementation routes 283 boss/encounter cues and one title-menu cue for Elden Ring 1.17.2 with Elden Vins 1.9.1 and Mod Engine 3 0.14.0. It has been tested on Steam Deck in isolated offline profiles. The title menu and representative boss/field-boss playback were verified in the initial prototype. The initial preview had a field-boss early-stop regression; this update replaces the circular field-BGM check and has demonstrated 116 seconds of continuous, advancing playback during a representative Tree Sentinel fight. Retreat timing and retry passed in isolated testing; a second native reset fix restores exploration after field combat in a stationary A/B test. The broader encounter matrix remains under validation. Loudness normalization and a rotating open-world exploration playlist are implemented; isolated native playback has demonstrated a complete synthetic exploration cycle. Broader native behavior is still being validated. This repository is the source-only foundation, not a claim that every encounter has been playtested.

| Feature | Status |
|---|---|
| Main bosses and supported phases | Routed; representative native tests |
| Dungeon/evergaol/Vins-specific encounters | Route generation and patch readback implemented |
| Open-world field bosses | [Feedback-loop fix](docs/field-bosses.md); representative sustained playback demonstrated |
| Title menu | Native playback demonstrated |
| Local audio conversion and independent WEM decode | Implemented |
| Loudness matching | Source normalization, decoded verification and static bank gain compensation |
| Ambient exploration rotation | Opt-in builder, structural validation and native synthetic cycling, boss interruption and stationary postcombat resume demonstrated; broader checks pending |
| Standalone release / vanilla-only profile | Not yet supported |

This is not a multiplayer/online mod. It should run offline, with its own save profile. Never replace your unmodded game installation or your normal save.

## Getting started

1. Read [setup and dependency versions](docs/setup.md). Prepare an external build workspace and your own unpacked game plus matching local Vins package.
2. Generate a blank cue inventory, fill in paths to recordings already present on your machine, and follow [soundtrack preparation](docs/soundtrack.md).
3. Generate local routes, build the overlay and verify it using [building and installation](docs/build.md).
4. Optionally build an [exploration rotation](docs/exploration.md) using additional authorized local recordings.
5. Use [validation and troubleshooting](docs/validation.md) before trying a new package in your normal mod profile.

All commands below are run from the repository on Windows. The workspace must be outside this checkout.

~~~powershell
$work = "C:\mod-work\elden-music"
python src/python/build.py --workspace $work inventory "$work\inventory.csv"
# Fill the CSV, install the listed tools, and prepare your own extracted files.
python src/python/build.py --workspace $work prepare --game "C:\local-inputs\Game" --vins "C:\local-inputs\Vins"
python src/python/build.py --workspace $work convert --inventory "$work\inventory.csv" --music-root "C:\local-music"
python src/python/build.py --workspace $work plan
python src/python/build.py --workspace $work package
python src/python/build.py --workspace $work verify
~~~

The example uses placeholder paths. No command downloads any songs or game data. The package goes only to the external workspace.

## How it works

The build reads locally extracted Wwise and game-event data, resolves the effective Vins callsites, creates additional state routes and assigns uniquely identified streamed WEM files. Existing unrelated regulation data and event structure are checked on write/readback. Routing depends on exact game/mod layout. See [architecture](docs/architecture.md) and the [cue profile](profiles/vins-1.9.1/cues.csv).

## Development

Python 3.12+ (do not use optimized mode), .NET 10 and external tools are required for a real build. Pure Python tests do not require the game or external media.

~~~powershell
python -m unittest discover -s tests -v
~~~

See [contributing and privacy](docs/contributing.md) and [AGENTS.md](AGENTS.md).

Licensed original source under GPL-3.0. Dependencies carry their own licenses. See [third-party tooling](docs/setup.md). Elden Ring and third-party music are not licensed by this repository; respective ownership and rights remain with their holders. This project is not affiliated with FromSoftware, Bandai Namco, or the authors of Elden Vins or Mod Engine 3.
