#!/usr/bin/env python3
"""Run the test suite with modules the dev machine has but CI does not.

Three environments gate this project and two are leaner than a dev box:

    xvfb-run -a python -m pytest -q                              # full
    xvfb-run -a python tools/lean_test_run.py evdev              # CI
    xvfb-run -a python tools/lean_test_run.py evdev,ioctl_opt    # AppImage venv

Expect skips, never failures, in the lean two. `ioctl_opt` is what actually
produces them: blocking `evdev` alone changes nothing, because
scc_cc.drivers.evdevdrv guards that import behind HAVE_EVDEV and the tests
monkeypatch it. "0 skipped" there is not a broken harness.

Run from the repo root.
"""
import os
import sys

# Running "python /path/to/leanrun.py" puts the SCRIPT's directory on sys.path,
# not the cwd -- so an installed scc_cc in site-packages shadows the working
# tree and the run silently tests the wrong code. Put the repo first.
sys.path.insert(0, os.getcwd())

import pytest

BLOCKED = set(sys.argv[1].split(","))

for mod in [m for m in sys.modules if m.split(".")[0] in BLOCKED]:
    del sys.modules[mod]

class Blocker:
    """Make BLOCKED modules unimportable, the way an absent module is.

    This raises ModuleNotFoundError and never a bare ImportError. pytest tells
    them apart: it skips on the former but re-raises the latter from a finder,
    since a bare ImportError signals a *broken* module rather than a missing
    one. An earlier version of this harness raised ImportError and reported
    phantom collection errors in modules that are fine.
    """

    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in BLOCKED:
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
        return None

sys.meta_path.insert(0, Blocker())
sys.exit(pytest.main(["-q", *sys.argv[2:]]))
