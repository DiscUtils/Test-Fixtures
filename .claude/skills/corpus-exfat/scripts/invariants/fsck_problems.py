#!/usr/bin/env python3
"""exFAT checker problems: every ER_* code of exfatprogs fsck, every repair or corruption message of fsck.c (and the
lib/ messages fsck raises on stored bytes), and one row per folder of exfatprogs tests/.

Run: python -I fsck_problems.py --out <fsck-problems.tsv> [--src-root DIR] [-v]
Needs: Python 3, cscan.py beside this file, the pinned sources. Text scan.
-y column: fsck -y repairs every problem asked for unless its flags hold ERF_DEFAULT_NO; fsck_err and exfat_err only
report. Self-check: codes in repair.h equal the problems[] table; every ER_* passed at a call is in a row."""
import argparse, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cscan import *

TAG = "1.4.5"
HIT = r"\b(exfat_err|exfat_repair_ask|exfat_repair_rename_ask|repair_file_ask|fsck_err)\s*\("
# lib/ functions on fsck's path that read stored bytes
LIB = {"lib/libexfat.c": r"exfat_utf16_dec|exfat_read_volume_label|exfat_root_clus_count",
       "lib/exfat_fs.c": r"exfat_alloc_exfat", "lib/exfat_dir.c": r"exfat_alloc_cluster"}
# messages about memory, I/O, options or the host, not stored bytes
DROP = (r"failed to allocate|Cannot allocate|failed to (read|write|sync|open)|read failed|write failed|cannot be combined|"
        r"set VolumeDirty|option requires|I/O error|Failed to sync|LOST\+FOUND|failed to fill new|input string is too long|"
        r"root is NULL")


def one_call(s):
    """The call at the start of s, up to its own closing parenthesis (string contents ignored)."""
    depth = 0
    for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]', s):
        if m.group() == "(":
            depth += 1
        elif m.group() == ")":
            depth -= 1
            if not depth:
                return s[:m.end()]
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=str(Path.home() / ".cache/corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    root = Path(a.src_root)
    h = read(root, "exfatprogs", TAG, "fsck/repair.h")
    codes = {m.group(1): (m.group(2), i + 1) for i, l in enumerate(h) if (m := re.match(r"#define\s+(ER_\w+)\s+(0x\w+)", l))}
    rc = read(root, "exfatprogs", TAG, "fsck/repair.c")
    probs = {m.group(1): (m.group(2), m.group(3), i + 1) for i, l in enumerate(rc)
             if (m := re.search(r"\{(ER_\w+),\s*([\w ]+?),\s*(ERP_\w+),", l))}
    if set(codes) != set(probs):
        die(f"self-check: repair.h vs problems[]: {sorted(set(codes) ^ set(probs))}")

    def yes(c):
        flags, kind, _ = probs[c]
        if "ERF_DEFAULT_NO" in flags:
            return "-y: no (ERF_DEFAULT_NO)"
        return "-y: yes (automatic rename, number 2)" if kind == "ERP_RENAME" else f"-y: yes ({kind})"

    rows, msgs, dropped, num = [], {}, [], {}
    for path in ["fsck/fsck.c", "fsck/repair.c", *LIB]:
        L = read(root, "exfatprogs", TAG, path)
        fn = functions(L)
        for i, l in enumerate(L):
            if i not in fn or not re.search(HIT, l):
                continue
            name = fn[i]
            if path in LIB and not re.fullmatch(LIB[path], name):
                continue
            s = statement(L, i)[0]
            call = one_call(s[re.search(HIT, s).start():])
            used = re.findall(r"\bER_\w+", call)
            msg = strings(call)
            if "handle_" in name or name == "check_name_dentry_set":
                msg = msg or "(message passed in variable)"
            # a rename call's message is its last argument
            if not msg or (path == "fsck/repair.c" and (not used and re.search(r"unknown problem code|filename contain|select 1 or 2|decode filename|already exists", msg))) or (name != "exfat_root_dir_check" and re.search(DROP, msg)):
                dropped.append(f"{path}:{i+1} {name} {s[:100]}")
                continue
            c = controller(L, i, fn)
            cond = statement(L, c)[0] if c is not None else "-"
            if re.match(r"\s*(\}\s*else\s+)?if\b", l) and re.search(HIT, l.split("if", 1)[1]) and c is None:
                cond = s
            num[name] = num.get(name, 0) + 1
            code = used[0] if used else ""
            for u in used:
                msgs.setdefault(u, []).append(msg)
            act = f"{code}; {yes(code)}" if code else "no repair (report only)"
            if name == "exfat_repair_rename_ask":
                act = "code passed by the caller (ER_DE_DOT_NAME, ER_DE_DUPLICATED_NAME, ER_DE_INVALID_NAME); -y: yes (automatic rename)"
            if name == "read_boot_region":
                act = "no repair here; with verbose, the Main region then goes to ER_BS_BOOT_REGION (restore from backup)"
            item, group = f"{name}#{num[name]}", f"exfatprogs messages:{path}"
            rows.append((item, group, msg, f"exfatprogs:{path}:{i+1}", "text", f"{act}; if: {cond}"))
    head = []
    for c, (val, line) in codes.items():
        text = " / ".join(dict.fromkeys(msgs.get(c, [])))
        head.append((c, "exfatprogs problem codes", val, f"exfatprogs:fsck/repair.h:{line}", "define",
                     f"{yes(c)}; " + (f"raised with: {text}" if text else "no call site raises it")))
    t = root / "exfatprogs" / TAG / "tests"
    script = (t / "test_fsck.sh").read_text("utf-8").split("\n")
    line = next((i + 1 for i, l in enumerate(script) if l.startswith("for TESTCASE")), 0)
    if not line:
        die("tests/test_fsck.sh: test loop not found")
    tests = [(d.name, "exfatprogs tests", "", f"exfatprogs:tests/test_fsck.sh:{line}", "text",
              "files: " + " ".join(sorted(f.name for f in d.iterdir()))) for d in sorted(t.iterdir()) if d.is_dir()]
    out_rows = []
    for item, group, value, ref, how, notes in head + rows + tests:
        value = value.replace("\t", " ").replace("|", "/")
        notes = " ".join(notes.split())[:300]
        out_rows.append("\t".join((item, group, value, f"{item}|{group}|{value}", ref, how, notes)))
    if len({r.split("\t")[3] for r in out_rows}) != len(out_rows):
        die("duplicate key")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("item\tgroup\tvalue\tkey\tref\thow\tnotes\n" + "\n".join(out_rows) + "\n", "utf-8", newline="\n")
    # second count: every ER_ name used in fsck.c calls
    body = "\n".join(read(root, "exfatprogs", TAG, "fsck/fsck.c"))
    missing = set(re.findall(r"\bER_\w+", body)) - set(msgs)
    if missing:
        die(f"self-check: codes used in fsck.c without a message row: {sorted(missing)}")
    if a.v:
        print("\n".join(dropped))
    print(f"rows {len(out_rows)}: codes {len(head)}, messages {len(rows)}, tests {len(tests)}; calls dropped {len(dropped)}")


if __name__ == "__main__":
    main()
