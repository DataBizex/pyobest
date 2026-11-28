# Changelog

## 0.1.0 – 2026-11-28

First release.

- Nine levels from `print()` to sorting lists: Hello, Pixel; Memory Vault; Number Forge;
  Text Tools; Decision Gate; Loop Line; Stack the Belt; Cargo Train; Crate Smasher.
- Real Python in a built-in editor, with step-by-step replays on the Memory Vault and
  conveyor-belt stages and an exact variables panel.
- Fill, Fix and Write challenges per level, four free hint steps, plain-English feedback
  that quotes the learner's real values.
- Mastery per level (Not yet, Developing, Demonstrated, Retained), XP and progress
  saved locally in SQLite.
- First-launch welcome, Settings (sound, reduced motion, replay speed, text size, reset
  progress), keyboard shortcuts with a help list (F1).
- Isolated execution for learning exercises: separate worker process, time, memory and
  output limits, import allow-list, Windows Job Object and an audit-hook guard.
- Opt-in local playtest log with export; application log for crashes.
- Windows build with PyInstaller, `--self-test` and `--smoke-test` checks, and an Inno
  Setup per-user installer script.
