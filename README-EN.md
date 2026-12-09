<h1 align="center">
  <img src="src/app/static/logo.svg" alt="beam2ac" width="420">
</h1>

<p align="center">
  <b>Converts cars from Automation – The Car Company Tycoon Game, exported to BeamNG.drive, into Assetto Corsa cars: physics (engine, transmission, suspension, tyres, aerodynamics), meshes and KN5, on Windows and Linux.</b>
</p>

<p align="center">
  <a href="https://github.com/alexceend/beam2ac/releases/latest"><img src="https://img.shields.io/github/v/release/alexceend/beam2ac?label=latest&color=cba6f7&labelColor=1e1e2e" alt="Latest release"></a>
  <a href="https://github.com/alexceend/beam2ac/releases"><img src="https://img.shields.io/github/downloads/alexceend/beam2ac/total?label=all%20downloads&color=94e2d5&labelColor=1e1e2e" alt="Downloads"></a>
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11-0078d6?logo=windows&logoColor=white&labelColor=1e1e2e" alt="Plataforma: Windows 10/11">
  <img src="https://img.shields.io/badge/platform-Linux%20x64%20%7C%20arm64-e95420?logo=linux&logoColor=white&labelColor=1e1e2e" alt="Plataforma: Linux x64 y arm64">
  <a href="https://github.com/alexceend/beam2ac/commits/main"><img src="https://img.shields.io/github/last-commit/alexceend/beam2ac/main?label=last%20commit&color=89b4fa&labelColor=1e1e2e" alt="Last commit"></a>
  <a href="https://github.com/alexceend/beam2ac/issues"><img src="https://img.shields.io/github/issues/alexceend/beam2ac?label=open%20issues&color=f38ba8&labelColor=1e1e2e" alt="Open issues"></a>
</p>

<p align="center">
  <a href="https://github.com/alexceend/beam2ac/releases/latest"><img src="https://img.shields.io/badge/%E2%AC%87_Download-latest_for_Windows-cba6f7?style=for-the-badge&labelColor=1e1e2e" alt="Download for Windows"></a>
  <a href="https://github.com/alexceend/beam2ac/releases/latest"><img src="https://img.shields.io/badge/%E2%AC%87_Download-latest_for_Linux_(x64_%2F_arm64)-e95420?style=for-the-badge&labelColor=1e1e2e" alt="Download for Linux"></a>
</p>

<p align="center">
  <b><a href="https://github.com/alexceend/beam2ac/releases">Releases</a></b> ·
  <a href="CREDITS.md">Credits</a> ·
  <a href="SECURITY-EN.md">Security</a> ·
  <a href="LICENSE">License</a> ·
  <a href="README.md">Español</a> ·
  <a href="https://github.com/alexceend/beam2ac/issues">Issues</a>
</p>





[https://github.com/user-attachments/assets/5d7b3d7c-d98c-449c-bdc3-00195b1335c7](https://github.com/user-attachments/assets/7d1f775f-7436-498e-9c60-1c7a6fa814a8)

<a href="https://youtu.be/FUA1Nw6GdQ4">Watch on YouTube</a>

> [!IMPORTANT]
> **No game files are included.** You need your own copies of Automation, BeamNG.drive and Assetto Corsa;
> the program only reads files you already have. See [Legal use](#legal-use).

> [!NOTE]
> **Author's note**
> I think this note matters before explaining the project, so I'm putting it at the top of the README :)
>
> Hi, I'm Alex. I'm not sure I should consider myself the AUTHOR of the project since, to a large extent, this was made possible by AI tools. My work has mostly been design and reverse engineering, to find out how each engine (BeamNG and Kunos) represents physics so they can be related and transformed with beam2ac. My knowledge of physics and mechanics is basic, so the TRANSFORMATION of physics and files should not be credited to me.
> However, I haven't been alone in this project. I'm hugely grateful to friends with mechanical knowledge, and to Salva for helping me spot bugs and things to refine.
>
> That said, if you're interested in more of my projects you can visit [my GitHub](https://github.com/alexceend), and if anyone wants to support them, here is my Ko-fi link.
> Thanks a lot for reading this long ramble!
>
> [![Ko-fi](https://img.shields.io/badge/Ko--fi-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white)](https://ko-fi.com/alexceend)

## Features

### From the Automation car to the Assetto Corsa car
Reads the Automation export (BeamNG folder or `.zip`, without extracting it), resolves the car's full configuration and
generates the AC files. Covers the variants of the Automation exporter versions (38022, 40340, 200409).

### Measured physics, not invented
Mass, centre of gravity and suspension points are **measured from the car's geometry**. Engine, gearbox, differential,
tyres, brakes and aerodynamics are translated with rules from a catalog, each with its provenance. Anything that can't be
resolved stays as an explicit block, never as a silent 0.

### Meshes and KN5
Reads the car's meshes, applies the transformations, duplicates the wheels, names the objects as AC expects
(`WHEEL_LF`, `SUSP_LF`…) and writes the `.kn5` in Python, with no external programs.

### Sound
Generates the engine sound bank (`sfx/<id>.bank`) from the car's own samples, also in Python. If you already have a
bank, you can point to it instead.

### Desktop application
Multiple projects, cached stages, decisions you confirm, export with confirmation, results and a schematic 3D view.
The server is local (`127.0.0.1`).

### Immutable projects and exports
Each stage stores its result by fingerprint and each export goes into a new folder, sealed with a `manifest.json`.
A package is never overwritten and nothing is installed into Assetto Corsa unless you ask.

## Quick start

### What you need on your machine
Set them in the **Settings** tab of the application (or with `BEAM2AC_*` variables):

| Setting | Purpose | Variable |
|---|---|---|
| Assetto Corsa folder | driver pose and checks (read-only) | `BEAM2AC_AC_ROOT` |
| BeamNG.drive / mods folder | read Automation exports (zip) and the measurement benches | `BEAM2AC_BEAMNG_ROOT`, `BEAM2AC_BEAMNG_MODS` |

### Windows
1. Download `beam2ac-windows-x64.zip` from [Releases](https://github.com/alexceend/beam2ac/releases/latest).
2. Unzip the **whole** folder somewhere you have write permission. There is no installer.
3. Open `beam2ac.exe`.
4. In **Settings** enter the Assetto Corsa and BeamNG paths (on startup a notice reminds you; tick "Don't show again" to hide it: `SHOW_POPUP_ON_OPEN=0` is saved in `beam2ac_config.txt`, next to the executable).
5. Create a project from the Automation `.zip` and run it.

Requires the *Microsoft Edge WebView2 Runtime*, which is already included in Windows 11 and up-to-date Windows 10.

### Linux (x64 and arm64)
```
tar xzf beam2ac-linux-x64.tar.gz     # or beam2ac-linux-arm64.tar.gz
./beam2ac/beam2ac
```
It starts the local server and opens your browser at `http://127.0.0.1:8766/`. If it doesn't open by itself, go to that
address manually. It needs no GTK, Qt or other dependencies. Assetto Corsa is normally used on Windows or with Proton:
set the paths in Settings.

### From source
```
pip install -r requirements-dev.txt
python -m src.app desktop            # application (--open opens the browser)
python -m src.project new|run|export|status|builds
```
The native Windows window uses a separate environment (`requirements-ui.txt`, pywebview). Tests: `python tools/run_tests.py habitual`.

## Updating
Download the new version and unzip it into another folder or over the previous one. Your projects and settings live outside
the program folder (see [Where your projects and settings are stored](#where-your-projects-and-settings-are-stored)), so they are not lost.

## Common problems
- **Windows: the window doesn't open.** The WebView2 Runtime is missing; install it from Microsoft.
- **Windows: SmartScreen warning.** The executable is not signed.
- **Linux: the browser doesn't open.** Open `http://127.0.0.1:8766/` manually.
- **The export comes out "blocked".** A decision from you or a piece of data the car doesn't provide is missing; the report
  (`export_report.md`) says which.

## Where your projects and settings are stored
| | Windows | Linux |
|---|---|---|
| Projects and exports | `%LOCALAPPDATA%\beam2ac` | `~/beam2ac` |
| Settings | `%APPDATA%\beam2ac` | `~/.config/beam2ac` |

`BEAM2AC_DATA_DIR` changes the data folder. The program folder is read-only.

## What is not in this repository
Sample folders (`sample_*`, `samples_beamng/`), `output/`, `builds/`, the Kunos reference material
(`docs/references/`), research notes and measurements of third-party cars. Some tests read those files and are skipped or
fail without them. **No third-party programs are included** (Assetto Corsa, BeamNG.drive): the user provides them. The only
exception is a template sound bank, silent and without samples (`src/audio/data/`; see CREDITS.md). `.gitignore` is an
allowlist: nothing from third parties is versioned.

## Security and privacy
- The application server listens **only on `127.0.0.1`** and rejects POST requests from other origins (`src/app/post_guard.py`).
- There is no telemetry, analytics or third-party resources in the interface (three.js is bundled, no CDN).
- The application makes no network connections.
- Everything is read from the user's files and written to the data folder; never to the AC or BeamNG installations.
- Vulnerabilities: see [SECURITY-EN.md](SECURITY-EN.md).

## Reporting problems
Open an [issue](https://github.com/alexceend/beam2ac/issues) stating your operating system, the beam2ac version and, if
you can, the export's `export_report.md`. **Do not upload game files or third-party cars.**

## Legal use
You need your own copies of Automation, BeamNG.drive and Assetto Corsa. A car exported with driver or hands
(`--local-driver`) contains material derived from Kunos and must not be distributed; the default mode does not include it.
This repository includes no models, sounds or data from those games.

## Credits and license
The code and the rule catalog (`catalog/`) are under [GPL-3.0](LICENSE) (copyleft free software: you may use, modify and redistribute them, and modified versions you distribute must remain under GPLv3 with their source code).

**Scope of version 1.0:** it does not cover electric engines or the G3b tyre validation against BeamNG, and "Create new version" in the rules panel (`tools/rules_panel`) is experimental. A converted car is not tested in the game unless its report says so. Third-party components (three.js, the Catppuccin palette) and their licenses are in **[CREDITS.md](CREDITS.md)**. Automation, BeamNG.drive and Assetto Corsa are trademarks and
works of their respective owners; this project is not affiliated with them.
