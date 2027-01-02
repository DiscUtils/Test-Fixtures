"""A memory limit for this python process, so that one with a mistake ends with a message and does not use up the memory of all of WSL,
which ends every program in it. `import memlimit` sets it; fixturelib does, so every tool that imports that has it.

The limit is $CORPUS_MEMORY_GB (default 6; 0: none) of address space. The programs that the process starts (QEMU, mkfs, a checker) do not
get it: they have the limit that the process itself was started with. A forked copy keeps it. No limit on Windows. Not run by itself.
"""
import os
import subprocess
import sys
import threading

try:
    import resource
except ImportError:   # Windows
    resource = None

DEFAULT_GB = 6
_lock, _starting = threading.Lock(), 0
_limits = None   # (soft while python runs, soft for the programs it starts, hard)


def _soft(value):
    resource.setrlimit(resource.RLIMIT_AS, (value, _limits[2]))


class _Popen(subprocess.Popen):
    """Starts the program with the old limit: this process has that too while it does, and a program inherits what it finds."""

    def __init__(self, *args, **kwargs):
        global _starting
        with _lock:
            _starting += 1
            _soft(_limits[1])
        try:
            super().__init__(*args, **kwargs)
        finally:
            with _lock:
                _starting -= 1
                if not _starting:
                    _soft(_limits[0])


def _said(hook):
    def said(*args):
        try:
            hook(*args)
        finally:   # Ubuntu's own hook can fail
            kind = args[0].exc_type if len(args) == 1 else args[0]
            if issubclass(kind, MemoryError):
                print(f"error: out of memory: this process may use {_limits[0] / 2 ** 30:g} GB. It holds too much at once (a whole image, or "
                      "the results of all of them?); CORPUS_MEMORY_GB=N gives it more.", file=sys.stderr, flush=True)
    return said


def limit():
    """Set the limit once. An existing lower one stays."""
    global _limits
    try:
        gb = float(os.environ.get("CORPUS_MEMORY_GB") or DEFAULT_GB)
    except ValueError:
        sys.exit(f"error: CORPUS_MEMORY_GB is no number: {os.environ['CORPUS_MEMORY_GB']!r}")
    if resource is None or _limits or gb <= 0:
        return
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    want = int(gb * 2 ** 30)
    if any(x != resource.RLIM_INFINITY and x <= want for x in (soft, hard)):
        return
    _limits = (want, soft, hard)
    _soft(want)
    subprocess.Popen = _Popen
    sys.excepthook, threading.excepthook = _said(sys.excepthook), _said(threading.excepthook)


limit()
