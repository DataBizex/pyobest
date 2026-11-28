"""Escape tests for isolated execution of learning exercises.

Each layer is tested on its own, so a hole in one layer can not hide behind another:

1. Language level, through the real worker (``run_code``): import allow-list, safety
   scan, restricted builtins and safe module views.
2. The audit-hook guard, installed in a fresh Python process (never in this one,
   because an audit hook can not be removed).
3. The Windows Job Object, applied to a plain Python process that is not restricted
   in any other way.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import textwrap
import time

import pytest

from pyobest.engine.sandbox import RunRequest, run_code
from pyobest.engine.sandbox.runner import _JobObject

windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Job Objects are Windows only")


def run(code: str) -> object:
    return run_code(RunRequest(code=code))


# ----- 1. language level, through the real worker --------------------------------------
def test_worker_runs_with_the_guard_installed():
    result = run("x = 1\n")
    assert result.ok and result.guarded


@pytest.mark.parametrize(
    "code",
    [
        "import socket\n",
        "import urllib.request\n",
        "import http.client\n",
        "import subprocess\n",
        "import os\n",
        "import ctypes\n",
        "from multiprocessing import Process\n",
    ],
)
def test_network_process_and_os_modules_are_refused(code):
    result = run(code)
    assert result.error is not None and result.error.kind == "safety", code


@pytest.mark.parametrize(
    "code",
    [
        # Known routes from an allowed module to the rest of Python.
        "import statistics\nos = statistics.sys.modules['os']\n",
        "import json\nf = json.codecs.open('escape.txt', 'w')\n",
        "from statistics import sys\n",
        "import string\ng = string.Formatter().get_field('0', [1], {})\n",
        "from string import Formatter\n",
        "import random\nr = random.Random\nm = r.seed\nx = m.__globals__\n",
    ],
)
def test_allowed_modules_do_not_lead_outside(code, tmp_path):
    result = run(code)
    assert not result.ok, code
    assert not (tmp_path / "escape.txt").exists()


def test_learner_can_not_write_files_through_any_route(tmp_path):
    target = tmp_path / "written.txt"
    # open() is the virtual lab: the "file" lands in the run's lab files, never on disk.
    result = run(f"with open({str(target)!r}, 'w') as f:\n    f.write('x')\n")
    assert result.ok and str(target).replace("\\", "/") in result.files
    assert not run(f"import json\njson.codecs.open({str(target)!r}, 'w')\n").ok
    assert not target.exists()


def test_learner_can_not_read_real_files(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("private", encoding="utf-8")
    result = run(f"text = open({str(secret)!r}).read()\n")
    assert result.error is not None and result.error.type == "FileNotFoundError"


# ----- 2. the audit-hook guard, in a fresh process --------------------------------------
GUARD_SCRIPT = textwrap.dedent(
    """
    import json, os, socket, subprocess, sys
    from pyobest.engine.sandbox import guard

    port, outside_file, outside_dir = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    guard.install()
    results = {}

    def attempt(name, fn):
        try:
            fn()
            results[name] = "allowed"
        except guard.GuardError:
            results[name] = "blocked"
        except Exception as exc:
            results[name] = "error: " + type(exc).__name__

    attempt("tcp_connect", lambda: socket.create_connection(("127.0.0.1", port), timeout=2))
    attempt("dns_lookup", lambda: socket.getaddrinfo("example.com", 80))
    attempt("subprocess", lambda: subprocess.run(["cmd", "/c", "exit 0"]))
    attempt("os_system", lambda: os.system("exit 0"))
    attempt("write_file", lambda: open(os.path.join(outside_dir, "x.txt"), "w"))
    attempt("read_user_file", lambda: open(outside_file).read())
    attempt("list_user_folder", lambda: os.listdir(outside_dir))
    attempt("delete_file", lambda: os.remove(outside_file))
    attempt("ctypes", lambda: __import__("ctypes").CDLL("kernel32"))
    attempt("stdlib_import_still_works", lambda: __import__("fractions"))
    print(json.dumps(results))
    """
)


def test_guard_blocks_network_processes_and_files_in_a_fresh_process(tmp_path):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    server.settimeout(0.5)
    port = server.getsockname()[1]
    outside = tmp_path / "private.txt"
    outside.write_text("secret", encoding="utf-8")
    script = tmp_path / "guard_probe.py"
    script.write_text(GUARD_SCRIPT, encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    out = subprocess.run(
        [sys.executable, str(script), str(port), str(outside), str(tmp_path)],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )
    assert out.returncode == 0, out.stderr
    results = json.loads(out.stdout.strip().splitlines()[-1])
    for name in (
        "tcp_connect",
        "dns_lookup",
        "subprocess",
        "os_system",
        "write_file",
        "read_user_file",
        "list_user_folder",
        "delete_file",
        "ctypes",
    ):
        assert results[name] == "blocked", (name, results)
    assert results["stdlib_import_still_works"] == "allowed"
    # Nothing reached the listening socket, and the user's file is untouched.
    with pytest.raises(socket.timeout):
        server.accept()
    server.close()
    assert outside.read_text(encoding="utf-8") == "secret"
    assert not (tmp_path / "x.txt").exists()


# ----- 3. the Windows Job Object on an unrestricted process -------------------------------
# In a venv on Windows, sys.executable is a small launcher that starts the real
# interpreter as its own child. multiprocessing starts the base interpreter directly
# (so the worker's Job Object covers the process that runs learner code); the tests
# do the same, otherwise the job would only cover the launcher.
BASE_PYTHON = getattr(sys, "_base_executable", sys.executable)


def _start(code: str) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [BASE_PYTHON, "-u", "-c", textwrap.dedent(code)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


@windows_only
def test_job_object_blocks_child_processes():
    proc = _start(
        """
        import subprocess, time
        time.sleep(1.0)  # the parent puts this process in the job first
        try:
            subprocess.run(["cmd", "/c", "exit 0"], check=False)
            print("CHILD_STARTED")
        except OSError as exc:
            print("CHILD_BLOCKED", exc.winerror)
        """
    )
    job = _JobObject(proc.pid, memory_mb=512, cpu_seconds=30)
    assert job.handle is not None, "pywin32 Job Object could not be created"
    try:
        out, _ = proc.communicate(timeout=30)
    finally:
        job.close()
    assert "CHILD_BLOCKED" in out  # winerror 1816: not enough quota
    assert "CHILD_STARTED" not in out


@windows_only
def test_job_object_caps_memory():
    proc = _start(
        """
        import time
        time.sleep(1.0)
        try:
            block = bytearray(400 * 1024 * 1024)
            print("ALLOCATED", len(block))
        except MemoryError:
            print("MEMORY_CAPPED")
        """
    )
    job = _JobObject(proc.pid, memory_mb=128, cpu_seconds=30)
    assert job.handle is not None
    try:
        out, _ = proc.communicate(timeout=30)
    finally:
        job.close()
    assert "MEMORY_CAPPED" in out
    assert "ALLOCATED" not in out


@windows_only
def test_job_object_caps_cpu_time():
    proc = _start(
        """
        import time
        time.sleep(1.0)
        end = time.time() + 30
        while time.time() < end:
            pass
        print("RAN_TO_THE_END")
        """
    )
    job = _JobObject(proc.pid, memory_mb=512, cpu_seconds=1.0)
    assert job.handle is not None
    start = time.monotonic()
    try:
        out, _ = proc.communicate(timeout=30)
    finally:
        job.close()
    assert "RAN_TO_THE_END" not in out
    assert proc.returncode != 0
    assert time.monotonic() - start < 15


def test_learner_time_and_memory_limits_end_to_end():
    loop = run("while True:\n    pass\n")
    assert loop.timed_out and loop.duration_ms < 6000
    hog = run("data = [0] * (200 * 1024 * 1024)\n")
    assert not hog.ok
    assert hog.memory_exceeded or (hog.error is not None and "Memory" in hog.error.type)


def test_guard_allows_reading_only_the_frozen_executable(tmp_path, monkeypatch):
    """In the frozen build, modules are read from inside Pyobest.exe after the guard is on.

    Exactly that file may be read; its folder, other files in it and writing stay blocked.
    The guard object is called directly here, never installed in the test process.
    """
    from pyobest.engine.sandbox import guard as guard_module
    from pyobest.engine.sandbox.guard import Guard, GuardError

    app = tmp_path / "Pyobest"
    internal = app / "_internal"
    exe = app / "Pyobest.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    files = guard_module.default_read_files()
    assert files == [os.path.normcase(str(exe))]

    g = Guard([str(internal)], files)
    g("open", (str(exe), "rb", 0))  # PyInstaller reading a module: allowed
    g("open", (str(internal / "base_library.zip"), "rb", 0))
    for event, args in (
        ("open", (str(exe), "wb", 0)),
        ("open", (str(exe), None, os.O_RDWR)),
        ("open", (str(app / "notes.txt"), "r", 0)),
        ("os.listdir", (str(app),)),
    ):
        with pytest.raises(GuardError):
            g(event, args)


def test_guard_allows_no_extra_files_from_source():
    from pyobest.engine.sandbox.guard import default_read_files

    assert not getattr(sys, "frozen", False)
    assert default_read_files() == []
