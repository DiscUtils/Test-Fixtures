#!/usr/bin/env python3
"""Find siblings of a fix: text a fix removed from one record that other records still carry.

For every record that changed since REV, each string field is word-diffed against its old text. Every removed or replaced
span (with one word of context on each side) is searched in all records as they are now. A hit is a record that
still says what a fix took out of another one: check it for the same error.

    python sibling-scan.py catalog/vhdx --since 4fabbe9 [--max-hits 25] [--min-chars 12] [--out FILE] [--verbose]

The hits go to --out (default .corpus-work/<fs>/siblings.txt), or to stdout with --verbose; the default output is one line on stderr.
Exit 0 always; the output is a list to check, not a verdict.
"""
import argparse, difflib, json, os, re, subprocess, sys
from collections import defaultdict

FILES = ("cases.jsonl", "writer-recipes.jsonl")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def load(text):
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except ValueError:
            continue
        rid = r.get("id")
        if rid:
            out[rid] = r
    return out


def leaves(v, path=""):
    if isinstance(v, str):
        yield path, v
    elif isinstance(v, dict):
        for k, x in v.items():
            yield from leaves(x, f"{path}.{k}" if path else k)
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from leaves(x, f"{path}[{i}]")


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def removed_spans(old, new, min_chars):
    a, b = old.split(), new.split()
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag in ("replace", "delete"):
            span = " ".join(a[max(0, i1 - 1):min(len(a), i2 + 1)])
            # Only spans that carry something concrete (an option, a path, a number, a field name), not plain prose.
            # Record IDs alone (a removed link) are not a fault to look for.
            bare = re.sub(r"\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+\b", "", span)
            if len(span) >= min_chars and re.search(r"[-_.\\/<>=:0-9\"']", bare):
                yield span


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("catalog", help="catalog directory, e.g. catalog/vhdx")
    ap.add_argument("--since", required=True, help="git revision before the fixes")
    ap.add_argument("--max-hits", type=int, default=25, help="skip spans found in more records than this (boilerplate)")
    ap.add_argument("--min-chars", type=int, default=12)
    ap.add_argument("--out", help="hits file (default .corpus-work/<fs>/siblings.txt)")
    ap.add_argument("--verbose", action="store_true", help="print the hits to stdout instead")
    a = ap.parse_args()

    root = subprocess.run(["git", "-C", a.catalog, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                          check=True, creationflags=NO_WINDOW).stdout.strip()
    rel = subprocess.run(["git", "-C", a.catalog, "rev-parse", "--show-prefix"], capture_output=True, text=True,
                         check=True, creationflags=NO_WINDOW).stdout.strip().rstrip("/")
    old, now = {}, {}
    for f in FILES:
        p = os.path.join(a.catalog, f)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as fh:
                now.update(load(fh.read()))
        g = subprocess.run(["git", "-C", root, "show", f"{a.since}:{rel}/{f}"], capture_output=True, text=True,
                           encoding="utf-8", creationflags=NO_WINDOW)
        if g.returncode == 0:
            old.update(load(g.stdout))

    texts = {i: [(p, norm(s)) for p, s in leaves(r)] for i, r in now.items()}

    spans = defaultdict(set)  # span -> records whose fix removed it
    for rid, r in now.items():
        o = old.get(rid)
        if not o or o == r:
            continue
        newleaves = dict(leaves(r))
        for path, s in leaves(o):
            n = newleaves.get(path)
            if n is not None and n != s:
                for span in removed_spans(s, n, a.min_chars):
                    spans[norm(span)].add(rid)

    found, out = 0, []
    for span, fixed in sorted(spans.items()):
        hits = [(i, p) for i, ls in texts.items() for p, t in ls if span in t and i not in fixed]
        ids = sorted({i for i, _ in hits})
        if not ids or len(ids) > a.max_hits:
            continue
        found += 1
        out.append(f"removed from {', '.join(sorted(fixed))}: \"{span}\"")
        for i in ids:
            out.append(f"  still in {i}: {', '.join(sorted({p for j, p in hits if j == i}))}")
    where = ""
    if out and a.verbose:
        print("\n".join(out))
    elif out:
        dest = a.out or os.path.join(root, ".corpus-work", os.path.basename(os.path.abspath(a.catalog)), "siblings.txt")
        os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
        with open(dest, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(out) + "\n")
        where = f"; hits in {dest}"
    print(f"{len(spans)} removed spans from {sum(1 for i in now if i in old and old[i] != now[i])} changed records; "
          f"{found} still present elsewhere{where}", file=sys.stderr)


if __name__ == "__main__":
    main()
