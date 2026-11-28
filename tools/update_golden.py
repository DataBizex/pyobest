"""Regenerate the expected event files in tests/golden/ from the reference programs.

Run only after checking that a change to the event format is intended.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pyobest.engine.sandbox import RunRequest, run_code  # noqa: E402

GOLDEN = ROOT / "tests" / "golden"


def main() -> int:
    for program in sorted(GOLDEN.glob("*.py")):
        result = run_code(RunRequest(code=program.read_text(encoding="utf-8")))
        data = {"schema_version": result.schema_version, "events": result.events}
        target = program.with_suffix(".json")
        # LF on every platform, so regenerating on Windows does not touch unchanged files.
        target.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {target.name} ({len(result.events)} events)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
