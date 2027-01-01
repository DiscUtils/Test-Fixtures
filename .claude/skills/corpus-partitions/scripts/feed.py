#!/usr/bin/env python3
"""Run a program with a text on its standard input: sfdisk and pdisk take their commands there, and the build log then has them in the command.

Usage: feed.py TEXT -- PROGRAM [ARG ...]
Exit: the program's own; 1 when it printed one of pdisk's complaints, which exits 0 all the same. Python 3.9+, standard library."""
import re
import subprocess
import sys

COMPLAINT = re.compile(r"Bad block number|No such command|does not fit|can't|Can't|error", re.I)


def main():
    if len(sys.argv) < 4 or sys.argv[2] != "--":
        print(__doc__, file=sys.stderr)
        return 2
    r = subprocess.run(sys.argv[3:], input=sys.argv[1].encode("utf-8"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = r.stdout.decode("utf-8", "replace")
    said = [x.strip() for x in text.splitlines() if x.strip()]
    pdisk = sys.argv[3].endswith("pdisk")
    bad = [x for x in said if COMPLAINT.search(x)] if pdisk or r.returncode else []
    print("\n".join(bad or said[-1:]))
    return r.returncode or (1 if bad else 0)


if __name__ == "__main__":
    sys.exit(main())
