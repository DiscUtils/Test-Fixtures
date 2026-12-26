#!/usr/bin/env python3
"""reader_checks.py - list of the XFS reference reader's own checks (invariant list "reader-checks") as a TSV.

Run:    python -I reader_checks.py --out OUT.tsv [--src-root DIR] [--linux-tag v7.3] [--at-tag TAG | linux=TAG]
Needs:  Python 3.8+, stdlib only. Tree at <src-root>/linux/<tag>/fs/xfs (default src-root $CORPUS_SRC or ~/.cache/corpus-src).
Output: TSV item group value key ref how notes; key=item|group|value (unique; a repeat on one line gets ".2"...).
        group = source file path (scrub files are under fs/xfs/scrub/), item = enclosing function (or "#define NAME",
        or "<file scope>"), value = line. how = "<statement text before the site> => <site text>" (trimmed to 300 chars).
        notes = class: verifier-addr | corrupt-macro | efscorrupted | efsbadcrc | verifier-report | scrub-flag | sick-mark |
        helper (a validation function: name has verify/valid/_check, how = its signature).
Method: comments and string contents blanked (line numbers kept), preprocessor lines split off (macro bodies scanned as
        items named after the macro), brace depth tracked to find function bodies; site tokens found by regex.
Self-check: pass 2 counts site tokens line by line on the raw comment-stripped lines; must equal pass 1 site rows.
Exit:   0 ok; 1 on missing tree, duplicate keys or self-check mismatch.
"""
import argparse, os, re, sys

SITE = [
    ("verifier-addr", r"\breturn\s+__this_address\b"),
    ("corrupt-macro", r"\bXFS_IS_CORRUPT\s*\("),
    ("corrupt-macro", r"\bXFS_CORRUPTION_ERROR\s*\("),
    ("corrupt-macro", r"\bXFS_ERROR_REPORT\s*\("),
    ("corrupt-macro", r"\bXFS_WANT_CORRUPTED_\w+\s*\("),
    ("corrupt-macro", r"\bxfs_corruption_error\s*\("),
    ("efscorrupted", r"-EFSCORRUPTED\b"),
    ("efsbadcrc", r"-EFSBADCRC\b"),
    ("verifier-report", r"\b(?:xfs_verifier_error|xfs_buf_verifier_error|xfs_inode_verifier_error)\s*\("),
    ("scrub-flag", r"\bxchk_\w*set_(?:x?corrupt|preen|incomplete)\w*\s*\("),
    ("scrub-flag", r"\bXFS_SCRUB_OFLAG_CORRUPT\b"),
    ("sick-mark", r"\bxfs_\w*mark_sick\s*\("),
]
SITE_RE = [(c, re.compile(p)) for c, p in SITE]
HELPER = re.compile(r"verify|valid|_check(?:_|$)|^check_")


def strip(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join("\n" if ch == "\n" else " " for ch in text[i:j]))
            i = j
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            j = min(j, n)
            out.append(c + "_" * max(0, j - i - 1) + (c if j < n and text[j] == c else ""))
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def split_pp(text):
    lines = text.split("\n")
    macros = []
    res = []
    i = 0
    off = 0
    offs = []
    for l in lines:
        offs.append(off)
        off += len(l) + 1
    while i < len(lines):
        l = lines[i]
        if l.lstrip().startswith("#"):
            j = i
            buf = [l]
            while lines[j].rstrip().endswith("\\") and j + 1 < len(lines):
                j += 1
                buf.append(lines[j])
            m = re.match(r"\s*#\s*define\s+(\w+)", l)
            if m:
                macros.append((m.group(1), offs[i], "\n".join(buf)))
            for k in range(i, j + 1):
                res.append(" " * len(lines[k]))
            i = j + 1
        else:
            res.append(l)
            i += 1
    return "\n".join(res), macros


def lineno(text, off):
    return text.count("\n", 0, off) + 1


def balanced(text, i):
    d = 0
    for j in range(i, len(text)):
        if text[j] == "(":
            d += 1
        elif text[j] == ")":
            d -= 1
            if d == 0:
                return j + 1
    return len(text)


def collapse(s):
    return re.sub(r"\s+", " ", s).strip()


FN = re.compile(r"^(?!(?:typedef|struct|union|enum)\b[^(]*$)([^=]*?)(\w+)\s*\(")


def functions(body):
    funcs = []
    depth = 0
    last = 0
    i = 0
    n = len(body)
    while i < n:
        c = body[i]
        if c == "{":
            if depth == 0:
                h = collapse(body[last:i])
                m = FN.match(h)
                j = i
                d = 0
                while j < n:
                    if body[j] == "{":
                        d += 1
                    elif body[j] == "}":
                        d -= 1
                        if d == 0:
                            break
                    j += 1
                if m:
                    funcs.append((m.group(2), last, i, j + 1, h))
                i = j + 1
                last = i
                continue
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == ";" and depth == 0:
            last = i + 1
        i += 1
    return funcs


def sites_in(text, base):
    for cls, rx in SITE_RE:
        for m in rx.finditer(text):
            s = m.start()
            e = m.end()
            if m.group(0).endswith("("):
                e = balanced(text, e - 1)
            yield base + s, cls, text[s:e]


def context(full, off):
    j = off
    while j > 0 and full[j - 1] not in ";{}":
        j -= 1
    return collapse(full[j:off])


def trim(s):
    return s if len(s) <= 300 else "..." + s[-297:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--linux-tag", default="v7.3")
    ap.add_argument("--at-tag", default=None)
    a = ap.parse_args()
    tag = a.linux_tag
    if a.at_tag:
        tag = a.at_tag.split("=")[-1]
    root = os.path.join(a.src_root, "linux", tag)
    xfs = os.path.join(root, "fs", "xfs")
    if not os.path.isdir(xfs):
        print("missing tree", xfs, file=sys.stderr)
        return 1
    files = []
    for d, _, fs in os.walk(xfs):
        for f in fs:
            if f.endswith((".c", ".h")):
                files.append(os.path.join(d, f))
    files.sort()
    rows = []
    seen = {}
    nsites = 0
    pass2 = 0
    suffix = "" if tag == "v7.3" else "@" + tag
    for p in files:
        rel = os.path.relpath(p, root).replace("\\", "/")
        raw = open(p, encoding="utf-8", errors="replace").read()
        text = strip(raw)
        for ln in text.split("\n"):
            for cls, rx in SITE_RE:
                pass2 += len(rx.findall(ln))
        body, macros = split_pp(text)
        funcs = functions(body)
        out = []
        spans = [(f[2], f[3], f[0]) for f in funcs]
        for off, cls, st in sites_in(body, 0):
            item = "<file scope>"
            for s, e, nm in spans:
                if s <= off < e:
                    item = nm
                    break
            out.append((item, lineno(body, off), cls, trim((context(body, off) + " => " + collapse(st)).lstrip(" =>"))))
            nsites += 1
        for nm, moff, mt in macros:
            for off, cls, st in sites_in(mt, 0):
                out.append(("#define " + nm, lineno(text, moff) + mt.count("\n", 0, off), cls,
                            trim(collapse(mt) + " => " + collapse(st))))
                nsites += 1
        for nm, hs, ob, ce, h in funcs:
            if HELPER.search(re.sub(r"^(?:xchk|xrep)_", "", nm)):
                out.append((nm, lineno(body, ob), "helper", trim(h)))
        for item, ln, cls, how in out:
            k = f"{item}|{rel}|{ln}"
            if k in seen:
                seen[k] += 1
                val = f"{ln}.{seen[k]}"
            else:
                seen[k] = 1
                val = str(ln)
            rows.append((item, rel, val, f"{item}|{rel}|{val}", f"linux:{rel}:{ln} {item}{suffix}",
                         how.replace("\t", " "), cls))
    helpers = sum(1 for r in rows if r[6] == "helper")
    if nsites != pass2:
        print(f"SELF-CHECK FAILED pass1 {nsites} pass2 {pass2}", file=sys.stderr)
        return 1
    if len({r[3] for r in rows}) != len(rows):
        print("duplicate keys", file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in rows:
            f.write("\t".join(r) + "\n")
    print(f"rows {len(rows)} sites {nsites} helpers {helpers} groups {len({r[1] for r in rows})} selfcheck ok ({nsites}={pass2})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
