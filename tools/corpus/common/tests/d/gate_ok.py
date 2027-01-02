"""Stand-in gate for run_test.py: every line of the output is JSON and no record is named BAD. Exit 1 otherwise."""
import json
import sys

for line in open(sys.argv[1], encoding="utf-8"):
    if line.strip() and json.loads(line).get("scenario") == "BAD":
        sys.exit(1)
