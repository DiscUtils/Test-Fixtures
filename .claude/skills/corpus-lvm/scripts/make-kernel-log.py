#!/usr/bin/env python3
"""Write kernel-log.tsv: every message the device-mapper targets of LVM2's segment types and md can print, with its level, from the
pinned kernel source. phase2.py makes KERNEL_PROBLEMS from it: a line of these drivers is a problem unless its message is an
information (level info or debug) or is on phase2.py's list of notices a sound volume brings (SOUND).

Usage: make-kernel-log.py LINUX_SOURCE_FOLDER      (in WSL: /opt/corpus/src/linux-7.3)
Columns: level (info, warn, err), message (the format string as in the source), source (file:line). Python 3.9+, standard library.
"""
import re
import sys
from pathlib import Path

FILES = ["dm.c", "dm-table.c", "dm-ioctl.c", "dm-linear.c", "dm-stripe.c", "dm-target.c", "dm-zero.c", "dm-io.c", "dm-kcopyd.c",
         "dm-bufio.c", "dm-exception-store.c", "dm-snap.c", "dm-snap-persistent.c", "dm-snap-transient.c", "dm-log.c", "dm-raid1.c",
         "dm-region-hash.c", "dm-raid.c", "dm-thin.c", "dm-thin-metadata.c", "dm-bio-prison-v1.c", "dm-bio-prison-v2.c",
         "dm-cache-target.c", "dm-cache-metadata.c", "dm-cache-policy.c", "dm-cache-policy-smq.c", "dm-cache-background-tracker.c",
         "dm-writecache.c", "dm-integrity.c", "md.c", "md-bitmap.c", "md-llbitmap.c", "md-autodetect.c", "raid0.c", "raid1.c",
         "raid1-10.c", "raid5.c", "raid5-cache.c", "raid5-ppl.c", "raid10.c"]
CALL = re.compile(r"\b(DM(?:INFO|WARN|ERR|CRIT|EMERG|DEBUG|NOTICE)(?:_LIMIT)?|pr_(?:info|notice|debug|warn|err|crit|alert|emerg|cont)"
                  r"(?:_ratelimited|_once|_limited)?|vdo_log_(?:info|debug|notice|warning|error|fatal)(?:_strerror|_ratelimit)?|"
                  r"writecache_error|dm_integrity_io_error|metadata_operation_failed)\s*\(")
STRING = re.compile(r'"((?:[^"\\]|\\.)*)"')


def level(name):
    n = name.lower()
    return "info" if re.search(r"info|debug|notice|cont", n) else "warn" if "warn" in n else "err"


def message(text, at):
    """The format string of the call whose '(' is at `at`: its first run of string literals (PRIu64 and the like as %u)."""
    depth, i, out, seen = 0, at, [], False
    while i < len(text) and i < at + 1500:
        c = text[i]
        if c == '"':
            m = STRING.match(text, i)
            out.append(m.group(1))
            seen, i = True, m.end()
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if not depth:
                break
        elif c == "," and depth == 1 and seen:
            break
        i += 1
    return "".join(out).replace("\\n", "").replace("\\t", "\t").replace('\\"', '"').strip()


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    md = Path(sys.argv[1]) / "drivers" / "md"
    files = [md / f for f in FILES] + sorted((md / "persistent-data").glob("*.c")) + sorted((md / "dm-vdo").rglob("*.c"))
    rows = {}
    for f in files:
        text = f.read_text(errors="replace")
        for m in CALL.finditer(text):
            if text[text.rfind("\n", 0, m.start()) + 1:m.start()].lstrip().startswith(("#define", "*", "//")):
                continue
            msg = message(text, m.end() - 1)
            if msg:
                rows.setdefault((level(m.group(1)), msg.replace("\t", " ")),
                                f"{f.relative_to(sys.argv[1]).as_posix()}:{text.count(chr(10), 0, m.start()) + 1}")
    out = Path(__file__).resolve().parent / "etc" / "kernel-log.tsv"
    out.write_text("level\tmessage\tsource\n" + "".join(f"{lv}\t{msg}\t{src}\n" for (lv, msg), src in sorted(rows.items())),
                   encoding="utf-8", newline="\n")
    print(f"kernel-log.tsv: {len(rows)} messages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
