"""Screenshots of the main screens for the README.

Normally the images go to a temporary folder (the test still checks every screen
renders). To refresh docs/screenshots/, run with the real Windows platform:

    set PYOBEST_SCREENSHOTS=1
    set QT_QPA_PLATFORM=windows
    .venv\\Scripts\\python -m pytest tests/test_screenshots.py
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from pyobest.data.progress import ProgressStore
from pyobest.data.settings import mark_onboarding_done
from pyobest.ui.main_window import MainWindow
from pyobest.ui.screens.workspace import TAB_ERRORS

DOCS = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
RUN_TIMEOUT = 20_000


@pytest.fixture
def out_dir(tmp_path):
    if os.environ.get("PYOBEST_SCREENSHOTS") == "1":
        DOCS.mkdir(parents=True, exist_ok=True)
        return DOCS
    return tmp_path


def settle(qtbot, ms: int = 400) -> None:
    qtbot.wait(ms)
    QApplication.processEvents()


def snap(qtbot, window, folder: Path, name: str) -> Path:
    settle(qtbot)
    path = folder / f"{name}.png"
    assert window.grab().save(str(path)), path
    assert path.stat().st_size > 10_000, f"{name} looks empty"
    return path


def run_solution(qtbot, screen, index: int) -> None:
    screen.session.challenge_index = index
    screen.show_challenge()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    screen.workspace.editor.set_code(screen.current_challenge.solutions[0])
    screen.run_current()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    assert screen.last_grade.passed
    screen.workspace.replay.jump_to_end()


def stop_at(screen, wanted) -> None:
    """Replay from the start to the first step where the call-stack scene shows ``wanted``
    (or to the end if it never does), with the return token already in place."""
    replay = screen.workspace.replay
    scene = screen.workspace.frames
    scene.animate = False
    replay.pause()
    replay.index = 0
    replay._show_instant()
    while not wanted(scene) and replay.step_forward():
        replay.pause()
    scene.animate = True


def test_capture_main_screens(qtbot, tmp_path, out_dir):
    store = ProgressStore(tmp_path / "progress.db")
    mark_onboarding_done(store)
    store.set_nickname("Ada")
    w = MainWindow(store)
    qtbot.addWidget(w)
    w.resize(1360, 860)
    w.show()
    taken = []

    w.navigate("home")
    taken.append(snap(qtbot, w, out_dir, "01_home"))

    screen = w.open_level("L01")
    screen.session.challenge_index = 0
    screen.show_challenge()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    taken.append(snap(qtbot, w, out_dir, "02_level1"))

    screen = w.open_level("L02")
    run_solution(qtbot, screen, 1)  # Glitch's swap trap, fixed
    taken.append(snap(qtbot, w, out_dir, "03_level2_after_run"))

    screen = w.open_level("L09")
    run_solution(qtbot, screen, 0)
    settle(qtbot, 1500)  # let the last crate animation finish
    screen.workspace.replay.jump_to_end()
    taken.append(snap(qtbot, w, out_dir, "04_level9_after_run"))
    screen.shutdown()
    w.close_level()

    screen = w.open_level("L04")
    run_solution(qtbot, screen, 1)  # Glitch's missing letter, fixed
    taken.append(snap(qtbot, w, out_dir, "07_level4_after_run"))

    screen = w.open_level("L05")
    run_solution(qtbot, screen, 2)  # defeat the Type Glitch
    screen.workspace.tabs.setCurrentWidget(screen.workspace.output)
    taken.append(snap(qtbot, w, out_dir, "08_level5_after_run"))

    screen = w.open_level("L06")
    run_solution(qtbot, screen, 1)  # Glitch's rewired gate, fixed
    taken.append(snap(qtbot, w, out_dir, "09_level6_after_run"))
    screen.shutdown()
    w.close_level()

    # Zone 1 boss on the belt, then the Zone 2 scenes (Cargo Grid, Locker Wall).
    for level_id, index, name in (
        ("L10", 2, "10_level10_belt_boss"),
        ("L11", 2, "11_level11_cargo_grid"),
        ("L12", 1, "12_level12_sealed_boxes"),
        ("L13", 2, "13_level13_locker_wall"),
        ("L14", 1, "14_level14_locker_scan"),
        ("L15", 2, "15_level15_boss_lockers"),
    ):
        screen = w.open_level(level_id)
        run_solution(qtbot, screen, index)
        settle(qtbot, 1200)
        screen.workspace.replay.jump_to_end()
        taken.append(snap(qtbot, w, out_dir, name))
        screen.shutdown()
        w.close_level()

    # Zone 3: the call-stack scene in the middle of a run (at the end every call has
    # returned), then Zone 4's Lab console on Glitch's error two calls deep.
    for level_id, index, name, wanted in (
        ("L16", 2, "16_level16_machine_forge", lambda f: f.returned is not None),
        ("L18", 2, "17_level18_private_rooms", lambda f: len(f.cards) == 2 and f.marked),
        ("L19", 2, "18_level19_quick_tools", lambda f: False),
        ("L20", 2, "19_level20_boss_forge", lambda f: False),
    ):
        screen = w.open_level(level_id)
        for earlier in range(index + 1):  # in order, as a learner plays them
            run_solution(qtbot, screen, earlier)
        settle(qtbot, 600)
        stop_at(screen, wanted)
        taken.append(snap(qtbot, w, out_dir, name))
        screen.shutdown()
        w.close_level()

    screen = w.open_level("L21")
    screen.session.challenge_index = 1
    screen.show_challenge()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    screen.workspace.editor.set_code(screen.current_challenge.starter)
    screen.run_current()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    settle(qtbot, 600)
    screen.workspace.replay.jump_to_end()
    screen.workspace.tabs.setCurrentIndex(TAB_ERRORS)
    taken.append(snap(qtbot, w, out_dir, "20_level21_read_the_red"))
    screen.shutdown()
    w.close_level()

    # Zones 4 and 5: lab scenes, the object scene, the Test Bench and the finale.
    for level_id, index, name in (
        ("L22", 2, "21_level22_safety_net"),
        ("L23", 2, "22_level23_lab_shelves"),
        ("L24", 2, "23_level24_toolbox"),
        ("L25", 2, "24_level25_boss_messy_data"),
        ("L26", 2, "25_level26_blueprint_hall"),
        ("L28", 2, "26_level28_robot_teams"),
        ("L30", 2, "28_level30_final_boss"),
    ):
        screen = w.open_level(level_id)
        for earlier in range(index + 1):
            run_solution(qtbot, screen, earlier)
        settle(qtbot, 600)
        screen.workspace.replay.jump_to_end()
        taken.append(snap(qtbot, w, out_dir, name))
        screen.shutdown()
        w.close_level()

    # The Test Bench with a failing assertion in the Errors tab.
    screen = w.open_level("L29")
    screen.session.challenge_index = 0
    screen.show_challenge()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    screen.workspace.editor.set_code(screen.current_challenge.wrong_attempts[1].code)
    screen.run_current()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    settle(qtbot, 600)
    screen.workspace.replay.jump_to_end()
    screen.workspace.tabs.setCurrentIndex(TAB_ERRORS)
    taken.append(snap(qtbot, w, out_dir, "27_level29_test_bench"))
    screen.shutdown()
    w.close_level()

    # An optional lesson and a project (unlocked by completing its level).
    screen = w.open_level("X1")
    run_solution(qtbot, screen, 1)
    settle(qtbot, 600)
    screen.workspace.replay.jump_to_end()
    taken.append(snap(qtbot, w, out_dir, "29_optional_robot_families"))
    screen.shutdown()
    w.close_level()
    store.record_level("L20", True, False, 100)
    w.refresh_marks()
    screen = w.open_level("P1")
    run_solution(qtbot, screen, 0)
    run_solution(qtbot, screen, 1)
    settle(qtbot, 600)
    screen.workspace.replay.jump_to_end()
    taken.append(snap(qtbot, w, out_dir, "30_project_sensor_log"))
    screen.shutdown()
    w.close_level()

    w.show_completion()
    taken.append(snap(qtbot, w, out_dir, "31_completion"))
    w.close_completion()

    w.navigate("learn")
    w.learn.scroll.verticalScrollBar().setValue(w.learn.scroll.verticalScrollBar().maximum())
    taken.append(snap(qtbot, w, out_dir, "32_learn_extras"))
    w.learn.scroll.verticalScrollBar().setValue(0)

    store.record_level("L01", True, False, 100)
    store.record_level("L02", True, False, 100)
    store.record_level("L09", False, False, 40)
    w.navigate("progress")
    taken.append(snap(qtbot, w, out_dir, "05_progress"))

    w.navigate("settings")
    taken.append(snap(qtbot, w, out_dir, "06_settings"))

    assert sorted(p.name for p in taken) == [
        "01_home.png",
        "02_level1.png",
        "03_level2_after_run.png",
        "04_level9_after_run.png",
        "05_progress.png",
        "06_settings.png",
        "07_level4_after_run.png",
        "08_level5_after_run.png",
        "09_level6_after_run.png",
        "10_level10_belt_boss.png",
        "11_level11_cargo_grid.png",
        "12_level12_sealed_boxes.png",
        "13_level13_locker_wall.png",
        "14_level14_locker_scan.png",
        "15_level15_boss_lockers.png",
        "16_level16_machine_forge.png",
        "17_level18_private_rooms.png",
        "18_level19_quick_tools.png",
        "19_level20_boss_forge.png",
        "20_level21_read_the_red.png",
        "21_level22_safety_net.png",
        "22_level23_lab_shelves.png",
        "23_level24_toolbox.png",
        "24_level25_boss_messy_data.png",
        "25_level26_blueprint_hall.png",
        "26_level28_robot_teams.png",
        "27_level29_test_bench.png",
        "28_level30_final_boss.png",
        "29_optional_robot_families.png",
        "30_project_sensor_log.png",
        "31_completion.png",
        "32_learn_extras.png",
    ]
