# Pyobest – Product Requirements

## Summary
Pyobest teaches Python to adults and university students. Learners write real
Python in a built-in editor. The code runs in an isolated worker process. The
engine records how variables change line by line and replays those changes as
animations on a game stage. A text variable panel (name, type, value, object ID)
is always the source of truth; animation only explains it.

Interface language is easy English. Sound effects only, no narration (an audio
service keeps a reserved, hidden narration channel for later).

## Characters
- **Pixel** – the player's robot.
- **Byte** – the teacher robot who gives hints.
- **Glitch** – the villain who plants bugs in code (used in Fix challenges).

## Level loop
Learn cards → Predict (multiple choice) → Observe replay → Fill → Fix → Write →
"In Real Python" view → result screen.

Help is never punished. Hints come in four steps (clue, where to look, partial code,
full solution). Viewing the full solution still completes the level but marks it
"solution viewed"; it never lowers mastery or removes a completion.

## First-release scope
All 30 core levels (see `curriculum.md`), playable end to end:
1 "Hello, Pixel", 2 "Memory Vault", 3 "Number Forge", 4 "Text Lab", 5 "BOSS: Type
Glitch", 6 "Logic Gates", 7 "Stack the Belt", 8 "Cargo Train", 9 "Crate Smasher",
10 "BOSS: Loop Overlord", 11 "Stack Master", 12 "Sealed Boxes", 13 "Locker Room",
14 "Locker Scan", 15 "BOSS: Memory Beast", 16 "First Machine", 17 "Machine Settings",
18 "Private Rooms", 19 "Quick Tools", 20 "BOSS: Forge Flood", 21 "Read the Red",
22 "Safety Net", 23 "Lab Notebook", 24 "Toolbox", 25 "BOSS: Messy Data", 26 "Blueprints",
27 "Robot Brains", 28 "Robot Teams", 29 "Test Bench" and 30 "FINAL BOSS: Glitch Prime".
The result screen links to the next level; after Level 30 it leads to a short completion
screen. The two optional lessons and the four practical projects are built too: optional
lessons never block progression, and each project unlocks after the level it builds on.
Each level shows a mastery state: Not yet, Developing, Demonstrated or Retained.
The graduation mission happens outside the game and is described on the completion
screen.

## Acceptance criteria
1. `python -m pyobest` opens a window titled "Pyobest" in the theme colors.
2. Learner code runs in a separate process; infinite loops stop after 3 s, output
   is capped at 10,000 characters, memory is watched (about 256 MB), dangerous
   builtins and imports are blocked, dunder attribute access is rejected.
3. The tracer produces a versioned event list (schema "1") with stable object IDs
   (`obj_1`, …) and labeled list mutations.
4. The evaluator reports two axes: goal passed and concept passed, with friendly text.
5. Errors are translated into easy English while the real Python message stays visible.
6. Every level solution passes and every planted wrong attempt fails with its expected
   feedback (automated test).
7. Level 9 can be played from lesson cards to the result screen; the UI never freezes
   while code runs; if animation fails the text panel still works.
8. Status colors are always paired with an icon or text.
