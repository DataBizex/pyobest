# Pyobest 0.1.0 – Release notes

## What is included

- Nine levels that teach Python from `print()` to list methods, each with lesson cards,
  a prediction, Fill / Fix / Write challenges, hints and an "In real Python" step.
- Step-by-step replays of your code, an exact variables panel and plain-English errors.
- Mastery tracking, XP, settings, keyboard shortcuts and an opt-in playtest log.
- A Windows app (one folder, about 150 MB) and an Inno Setup installer script.

## System requirements

- Windows 10 or Windows 11, 64-bit
- About 200 MB of free disk space
- No Python installation needed

## Installing

Run `Pyobest-0.1.0-setup.exe`. It installs for your user only and does not need
administrator rights. Progress and settings are stored in `%LOCALAPPDATA%\Pyobest`;
uninstalling asks before deleting them (the default is to keep them).

## Known issues

- **SmartScreen warning.** The app and installer are not code-signed, so Windows may
  show "Windows protected your PC". Click **More info**, then **Run anyway**.
- The installer must be compiled with Inno Setup 6
  (`iscc /DAppVersion=0.1.0 installer\pyobest.iss`); it was not compiled on the build
  machine because Inno Setup was not installed there.
- Learner code runs in isolated execution for learning exercises. Network and file
  access are blocked inside Python, not by the operating system.
- Practice Lab is not available yet.
- The first run of a challenge can take about half a second while the worker starts.

## Reporting a problem

Open an issue at https://github.com/DataBizex/pyobest/issues. Please include what you
did, what you expected, and if possible the app log from
`%LOCALAPPDATA%\Pyobest\logs\pyobest.log` (Settings > Open data folder). The log never
contains your code.
