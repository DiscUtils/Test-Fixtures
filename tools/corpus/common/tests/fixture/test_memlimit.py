#!/usr/bin/env python3
"""Tests for memlimit.py: the python process that needs too much ends with a message, its programs have no limit from it.
Run: python tools/corpus/common/tests/fixture/test_memlimit.py   (exit 1 on a failed expectation; on Windows, which has no such limit,
only that it does no harm)"""
import os
import subprocess
import sys
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
PHASE2 = COMMON.parent / "phase2"
checks = failures = 0


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}" + (f": {detail}" if detail != "" else ""))


def run(code, first="import memlimit", **env):
    env = {**{k: v for k, v in os.environ.items() if k != "CORPUS_MEMORY_GB"}, **env}
    return subprocess.run([sys.executable, "-c", f"import sys, subprocess; sys.path[:0] = [{str(COMMON)!r}, {str(PHASE2)!r}]\n{first}\n{code}"],
                          capture_output=True, text=True, env=env)


r = run("print('fine')", "import fixturelib, envlib")
check("the tools start", r.stdout.strip() == "fine", r.stderr)
if os.name == "nt":
    print("test_memlimit: Windows has no such limit: the rest is skipped")
else:
    SOFT = "import resource; print(resource.getrlimit(resource.RLIMIT_AS)[0] >> 20)"
    CHILD = "subprocess.run(['bash', '-c', 'ulimit -Sv; ulimit -Hv'])"
    for first in ("import memlimit", "import fixturelib", "import envlib"):
        r = run(SOFT, first)
        check(f"6 GB after {first}", r.stdout.strip() == "6144", r.stdout + r.stderr)
    check("another limit", run(SOFT, CORPUS_MEMORY_GB="0.5").stdout.strip() == "512")
    before = run(SOFT, "").stdout
    check("0 sets none", run(SOFT, CORPUS_MEMORY_GB="0").stdout == before)
    r = run(SOFT, CORPUS_MEMORY_GB="six")
    check("no number is said", r.returncode == 1 and "CORPUS_MEMORY_GB is no number" in r.stderr, r.stderr)
    r = run("x = bytearray(1 << 30)", CORPUS_MEMORY_GB="0.5")
    check("too much ends with a message", r.returncode == 1 and "may use 0.5 GB" in r.stderr and "MemoryError" in r.stderr, r.stderr)
    r = run("import threading\nt = threading.Thread(target=lambda: bytearray(1 << 30)); t.start(); t.join(); print('on')", CORPUS_MEMORY_GB="0.5")
    check("also in a thread", "may use 0.5 GB" in r.stderr and r.stdout.strip() == "on", r.stderr)
    r = run("raise ValueError('other')")
    check("another error stays as it is", "other" in r.stderr and "out of memory" not in r.stderr, r.stderr)
    check("a program has the limit from before", run(CHILD).stdout == run(CHILD, "").stdout, run(CHILD).stdout)
    r = run(f"{CHILD}\n{SOFT}")
    check("the process has its own again after that", r.stdout.split()[-1] == "6144", r.stdout)
    r = run(f"try: subprocess.run(['/no/such/program'])\nexcept FileNotFoundError: pass\n{SOFT}")
    check("also when the program did not start", r.stdout.strip() == "6144", r.stdout + r.stderr)
    r = run("from concurrent.futures import ThreadPoolExecutor as T\n"
            "out = list(T(8).map(lambda i: subprocess.run(['bash', '-c', 'ulimit -Sv'], capture_output=True, text=True).stdout, range(200)))\n"
            f"print(len(set(out)), out[0].strip())\n{SOFT}")
    check("from many threads at once", r.stdout.split() == ["1", run(CHILD, "").stdout.split()[0], "6144"], r.stdout + r.stderr)
    r = subprocess.run(["bash", "-c", f"ulimit -Sv 1000000; exec {sys.executable} -c \"import sys; sys.path.insert(0, '{COMMON}'); import memlimit; {SOFT}\""],
                       capture_output=True, text=True)
    check("a lower one stays", r.stdout.strip() == str(1000000 >> 10), r.stdout + r.stderr)

print(f"{checks} checks, {failures} failure(s)")
sys.exit(1 if failures else 0)
