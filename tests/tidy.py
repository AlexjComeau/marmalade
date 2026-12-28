"""Every temporary folder the tests make goes in one folder for the run, and that folder is removed when the run
ends, so test runs never pile up in the system's temporary folder. Each test module imports this first.

A run that was killed before it could tidy up leaves its folder behind; the next run removes any such folder
over a day old.
"""
import atexit
import os
import shutil
import tempfile
import time

_BASE = tempfile.gettempdir()
for _old in os.listdir(_BASE):
    _path = os.path.join(_BASE, _old)
    try:
        if _old.startswith("marmalade-tests-") and time.time() - os.path.getmtime(_path) > 86400:
            shutil.rmtree(_path, ignore_errors=True)
    except OSError:         # another test process removed it between the listing and the look
        pass

ROOT = tempfile.mkdtemp(prefix="marmalade-tests-")
tempfile.tempdir = os.environ["TMPDIR"] = ROOT        # subprocesses the tests start use it too
atexit.register(shutil.rmtree, ROOT, True)

# A first look is offered on a coding agent when one is installed, so what `next`, `status` and `doctor` print would
# depend on the machine running the tests. Tests see none unless they say otherwise.
from marmalade import build as _build  # noqa: E402

_build._agents_here = lambda: []

# `doctor` also looks at the PATH and the agent folders in the home folder, so its notes would depend on the machine.
os.environ["MARMALADE_NO_AGENT_CHECKS"] = "1"
