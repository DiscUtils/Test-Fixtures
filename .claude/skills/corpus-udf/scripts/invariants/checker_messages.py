#!/usr/bin/env python3
"""UDF invariant list: checker-messages (udfinfo, the checker of record, message list).
Every fprintf(stderr, ...) site in udftools udfinfo/*.c and libudffs/*.c: item = message text (format as written, "%s: " prefix
dropped), group = file, value = line, how = severity; nearest enclosing condition (trimmed); exit/return behaviour.
udfinfo only reads (no repair): notes say repairs=no.
Run: python -I checker_messages.py --out OUT.tsv [--src-root DIR] [--udftools-tag 2.3]
Needs: Python 3.8+. Exit: 0 ok, 2 missing input, 4 self-check mismatch.
Self-check: rows vs a plain count of the substring 'fprintf(stderr' (and 'fprintf (stderr') per file.
"""
import argparse, os, re, sys
from collections import Counter

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
ap.add_argument("--udftools-tag", default="2.3")
a = ap.parse_args()
root = os.path.join(a.src_root, "udftools", a.udftools_tag)
files = []
for d in ("udfinfo", "libudffs"):
    p = os.path.join(root, d)
    if not os.path.isdir(p):
        print("missing " + p, file=sys.stderr)
        sys.exit(2)
    files += [d + "/" + n for n in sorted(os.listdir(p)) if n.endswith(".c")]
CALL = re.compile(r'fprintf\s*\(\s*stderr\s*,')
CTRL = re.compile(r'^\s*(?:\}\s*)?(?:else\s+if|if|while|for|switch|case|default|else)\b')
STR = re.compile(r'"((?:[^"\\]|\\.)*)"')


def indent(s):
    return len(s) - len(s.lstrip("\t ")) if s.strip() else 999


rows, seen, fail = [], set(), False
for f in files:
    lines = open(os.path.join(root, f), encoding="utf-8", errors="replace").read().split("\n")
    n_plain = sum(l.count("fprintf(stderr") + l.count("fprintf (stderr") for l in lines)
    n = 0
    for i, l in enumerate(lines):
        for m in CALL.finditer(l):
            n += 1
            stmt = l[m.end():]
            j = i
            while ";" not in stmt and j + 1 < len(lines):
                j += 1
                stmt += " " + lines[j].strip()
            fm = re.match(r'\s*((?:"(?:[^"\\]|\\.)*"\s*)+)', stmt)
            msg = "".join(STR.findall(fm.group(1))) if fm else ""
            item = re.sub(r'^%s: ', '', msg).replace("\\n", " ").strip()
            sv = re.match(r'(Warning|Error|Note):', item)
            sev = sv.group(1).lower() if sv else "other"
            ind = indent(l)
            cond = ""
            for k in range(i - 1, max(i - 12, -1), -1):
                if CTRL.match(lines[k]) and indent(lines[k]) < ind:
                    cond = lines[k].strip()
                    break
            tail = " ".join(x.strip() for x in lines[j + 1:j + 4]).split("fprintf")[0]
            if re.search(r'\bexit\s*\(', tail):
                beh = "then exit"
            elif re.search(r'\breturn\b', tail):
                beh = "then return"
            else:
                beh = "continues"
            key = f"{item}|{f}|{i + 1}"
            if key in seen:
                continue
            seen.add(key)
            rows.append((item, f, str(i + 1), key, f"udftools:{f}:{i + 1} fprintf",
                         f"{sev}; cond: {cond or '(none)'}; {beh}", "repairs=no (udfinfo is read-only)"))
    if n != n_plain:
        print(f"self-check mismatch {f}: {n} vs {n_plain}", file=sys.stderr)
        fail = True
if fail:
    sys.exit(4)
with open(a.out, "w", encoding="utf-8", newline="\n") as o:
    o.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
    for r in rows:
        o.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
c = Counter(r[1] for r in rows)
print(f"rows={len(rows)} " + " ".join(f"{k}={v}" for k, v in c.items()) + " selfcheck=ok")
