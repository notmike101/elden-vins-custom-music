# Setup and dependencies

The current profile targets Elden Ring 1.17.2 + DLC and Elden Vins 1.9.1. Version mismatches should fail loudly rather than silently patch the wrong event. Build on Windows; test the resulting package offline on Windows or Proton/Steam Deck. A vanilla-only or other overhaul profile needs its own verified route catalog and compatibility tests.

## Install tools separately

The project does not redistribute any executables, third-party source, data tables, game files, recordings, or decoder resources. Review each upstream license, use its documented build/install instructions, and keep dependencies in your external workspace. The following versions were used or inspected in the original prototype:

| Tool | Version / source | Purpose |
|---|---|---|
| Python | 3.12 or newer | Build planners and WEM conversion |
| .NET SDK | 10.x | C# game inspection and patching |
| [SoulsFormatsNEXT](https://github.com/soulsmods/SoulsFormatsNEXT) | commit b46b0cf7b5a252b422afd8c6f87f53b9f466bf60; GPL-3.0 | Read/write locally supplied regulation and EMEVD/MSB |
| [Nuxe](https://github.com/JKAnderson/Nuxe) | 1.2.1; GPL-3.0 | Extract your own game locally and check WEM ID path collisions |
| [Yonder](https://github.com/ndahn/yonder) | commit de4b56ea28a679c83fe71dbf33fe484723726def; GPL-3.0-or-later | State-name table, rewwise binary and state unlock extension |
| [rewwise](https://github.com/ndahn/rewwise) | Yonder-pinned bnk2json executable; Apache-2.0 source | Decode/re-encode native Wwise bank |
| [wem-encoder](https://github.com/kamus1/wem-encoder) | commit 0b1ad96eb55dd6aab27c922694a0f8f80d2c304f; MIT | Encode audio supplied by the operator |
| [vgmstream](https://github.com/vgmstream/vgmstream) | r2168; upstream license notices | Independent WEM decoder and verification |
| [FFmpeg](https://ffmpeg.org/) | locally installed; relevant build license | Decode local recordings to stereo 48 kHz PCM |
| [Smithbox](https://github.com/vawser/Smithbox) | local ER parameter schema; GPL-3.0 source | PARAMDEF metadata |
| [DarkScript3](https://github.com/thefifthmatt/DarkScript3) | upstream map names; see its license | Map/location label dictionary |
| [Mod Engine 3](https://github.com/garyttierney/me3) | 0.14.0 | Load a local package in its own offline profile |

Use the original pinned Yonder unlock DLL only with the matching local Elden Ring executable. The inspected release-compatible DLL matched Yonder Git blob d35c96c5bea21a83bc469e43325305ea3c082004, and its upstream source file matched 380d3b8880821d10324745189fcecb90e363518c. These are source-control object IDs, not file SHA256 values or assurances for an unverified different release. Review the upstream source and verify executable compatibility before installing it.

## Workspace layout

Create the workspace outside this repository. Put the following upstream tools/files there. The builder does not install them:

~~~text
<workspace>/
  tools/
    SoulsFormatsNEXT/SoulsFormats/SoulsFormats.csproj
    nuxe/Nuxe 1.2.1/res/BinderKeys/EldenRing_PC/Hash/sd.txt
    nuxe/Nuxe 1.2.1/res/BinderKeys/EldenRing_PC/Hash/sd_dlc02.txt
    yonder-source/external/rewwise/bnk2json.exe
    yonder-source/resources/gamedata/er/gamesyncs.json
    yonder-unlock-source/unlock_wwise_states_er.dll
    wem-encoder/wav2wem.py
    wem-encoder/build/encode.exe
    vgmstream/vgmstream-cli.exe
    WwiseValueToStrConvertParamFormat.xml
    er-common.MapName.txt
~~~

Keep the complete upstream tool distributions beside their executables; some need runtime dependencies or resource files. Obtain the XML from Smithbox's ER parameter definition at src/Smithbox.Data/Assets/PARAM/ER/Defs/WwiseValueToStrConvertParamFormat.xml and map labels from DarkScript3/Resources/er-common.MapName.txt. Neither file is included in this repo. Use an appropriate revision if the latest metadata changed.

The pinned SoulsFormatsNEXT revision requires two small compatibility adjustments for the tested local game: allow the alternate KRAK DCX header value and treat the older Oodle logging export as optional. After cloning that exact revision into the external workspace, run `python src/python/compat_soulsformats.py --workspace $work`. It validates the revision and both source shapes before writing and is repeatable. The upstream checkout and its build output remain local; nothing is bundled here.

FFmpeg must be on PATH, or set FFMPEG to its full executable path. Verify it responds to ffmpeg -version. The WEM encoder must already be built (the converter refuses to rely on its automatic build). The .NET build uses the external source project; restore its declared NuGet dependencies normally. No music acquisition is performed.

## Local game inputs

Use Nuxe's documented local extraction procedure for your own game installation. Do not fetch game archives or files from third-party file hosts. Keep the original game safely separate; unpack into a separate copy/location where practical. The following inputs are required:

~~~text
Game/
  regulation.bin
  oo2core_6_win64.dll
  sd/cs_smain.bnk
  event/*.emevd.dcx
  map/MapStudio/*.msb.dcx
  msg/engus/item*.msgbnd.dcx
Vins/
  regulation.bin
  event/*.emevd.dcx
  map/MapStudio/*.msb.dcx   # if supplied by the mod
  msg/item_dlc02.msgbnd.dcx
~~~

Use the actual matching mod package, not an old residual extracted folder or a mixed update. Keep all unpacked files, license-bearing upstream dependencies and any generated files in the external workspace or a separate location. Do not add them to this checkout even temporarily.

The tool copies only needed input categories and decodes the bank into private scratch. It does not change your game installation, launch a game, or touch saves.
