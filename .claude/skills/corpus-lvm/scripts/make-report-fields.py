#!/usr/bin/env python3
"""Write etc/report-fields.tsv: the fields of lvs, vgs and pvs with lvm2's own description and the source line, from the pinned
lvm2 source. phase2.py's REGISTRY takes the meaning and the source of the view keys from it.

Usage: make-report-fields.py LVM2_SOURCE_FOLDER      (in WSL: /opt/corpus/src/lvm2-2.03.44)
Columns: field, type (STR, NUM, SIZ, BIN, ...), description, source. Python 3.9+, standard library only."""
import re
import sys
from pathlib import Path

FIELD = re.compile(r'^FIELD\((\w+), \w+, (\w+), "[^"]*", \w+, \d+, \w+, (\w+), "((?:[^"\\]|\\.)*)"')


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    rows = ["field\ttype\tdescription\tsource\n"]
    for n, line in enumerate((Path(sys.argv[1]) / "lib/report/columns.h").read_text(encoding="utf-8").splitlines(), 1):
        m = FIELD.match(line)
        if m:
            rows.append(f"{m[3]}\t{m[2]}\t{m[4]}\tlib/report/columns.h:{n}\n")
    with open(Path(__file__).resolve().parent / "etc" / "report-fields.tsv", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(rows)
    print(f"report-fields.tsv: {len(rows) - 1} fields")
    return 0


if __name__ == "__main__":
    sys.exit(main())
