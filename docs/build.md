# Build, verify, load

## 1. Prepare the external workspace

Install tool dependencies and locally unpack game files as described in [setup](setup.md). The next command takes the directory containing your own unpacked Game files and a matching Elden Vins package:

~~~powershell
$work = "C:\mod-work\elden-music"
python src/python/build.py --workspace $work prepare --game "C:\local-inputs\Game" --vins "C:\local-inputs\Vins"
~~~

Preparation creates workspace/deck-baseline. The historical directory name is retained because the initial build was tested on Steam Deck; it does not require SSH or network access. Inputs are copied, not edited. The Wwise bank is decoded with the external bnk2json executable. Baseline creation refuses an existing destination.

## 2. Convert recordings and resolve routes

Follow [soundtrack preparation](soundtrack.md), then:

~~~powershell
python src/python/build.py --workspace $work plan
~~~

The C# inspector reads game and Vins regulation rows, NPC names, effective event files and enemy map metadata; the Python planner resolves call chains, validates locations/actor IDs and assigns encounter state routes. Reports and extracted game data remain in the external workspace. A successful plan must include 283 distinct boss cues without incompatible phase assignments, plus the separately handled main menu.

Map paths, instruction indices, local event IDs and native states are compatibility-specific. Failing assertions are safety checks: investigate their source, do not disable them. A different game/Vins build may require a new profile.

## 3. Package

~~~powershell
python src/python/build.py --workspace $work package
python src/python/build.py --workspace $work verify
~~~

The builder normalizes local audio during conversion, compensates static track gains during packaging, prepares the major/menu bank, patches the effective Vins regulation and events, extends the bank with per-encounter routes, applies the field-boss feedback correction and carries out known phase changes and writes a file-hash verification report. It refuses pre-existing candidate directories.

The private output directory is:

~~~text
<workspace>/custom-full-candidate/package/
  unlock_wwise_states_er.dll
  regulation.bin
  event/
    *.emevd.dcx
  sd/
    cs_smain.bnk
    wem/
      95/
        *.wem
~~~

The installed DLL is the operator's upstream dependency. Game files are derived solely from local inputs. Nothing is uploaded by this process. The generated package, intermediate readbacks and file-hash report are not source artifacts and must never be committed.

## 4. Optional exploration rotation

Follow [exploration](exploration.md) to create the private playlist files and append only the generated bank and exploration WEMs to a new candidate. This step is opt-in and must follow any boss event or bank correction. Keep the original package for rollback.

## 5. Load with Mod Engine 3

Use Mod Engine 3's current documentation for profile creation and directory syntax. Create a new, separate Elden Ring profile, set offline mode, and choose a new test save file. Retain all existing Vins package and native DLL settings. Add the newly generated local soundtrack package **after** Vins so its carefully patched effective regulation and event files win the intended overlay priority. Load the locally supplied compatible Wwise state unlock DLL once; do not add a duplicate if you already have it configured.

Do not load Elden Metal or another soundtrack overlay simultaneously; competing Wwise bank replacements do not merge. Do not replace your game files or normal save. Back up the exact test profile and check the real launch command, effective overlay order and save name before starting.

The tooling does not create or edit your ME3 profile, disable security software, install mods, or touch Steam saves.

## 6. Validate before normal use

Follow [validation and troubleshooting](validation.md). The field-boss feedback correction has passed representative native playback; this preview is not a claim of exhaustive validation. See [field boss diagnostics](field-bosses.md). Keep the last known working local profile and package for rollback. Never switch an in-progress campaign or your normal save to an unverified package.
