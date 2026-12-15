#!/usr/bin/env python3
"""List every e2fsprogs test (one directory per test under tests/) as a TSV.

Run:   python -I e2fsprogs_tests.py [--src-root DIR] [--e2fsprogs-tag v1.47.4]
                                    [--linux-tag v7.3] --out .corpus-work/ext4/lists/invariant/e2fsprogs-tests.tsv
Needs: Python 3 and, only when <root>/e2fsprogs/<tag> is not a directory, git
       plus any git checkout of e2fsprogs under <root>/e2fsprogs/*.
--src-root defaults to $CORPUS_SRC, else ~/.cache/corpus-src. --linux-tag is
accepted for interface symmetry and unused (this list reads e2fsprogs only).

A test is a directory under tests/ whose name matches [a-z]_* (the rule in
tests/Makefile.in: TESTS=$(wildcard $(srcdir)/[a-z]_*)). Other directories are
helpers and are reported on stderr. Columns: item, group (prefix before the
first '_'), value (comma-joined entries of the directory; subdirectories end in
'/'), ref (e2fsprogs:tests/<dir>/<file>:1, preferring name, then script),
how (text-only), notes (content of the name file, newlines written as \\n).
Exits non-zero on a missing tree, a failed git call, or a self-check mismatch.
"""
import argparse, os, re, subprocess, sys, time

TEST_RE = re.compile(r'^[a-z]_.+')


def die(msg):
    print("error: " + msg, file=sys.stderr)
    sys.exit(2)


class Source:
    def __init__(self, root, tag):
        d = os.path.join(root, "e2fsprogs", tag)
        self.git = None
        self.tag = tag
        if os.path.isdir(d):
            self.dir = d
            return
        self.dir = None
        base = os.path.join(root, "e2fsprogs")
        if os.path.isdir(base):
            for n in sorted(os.listdir(base)):
                if os.path.exists(os.path.join(base, n, ".git")):
                    self.git = os.path.join(base, n)
                    break
        if not self.git:
            die("no tree at %s and no git checkout under %s" % (d, base))

    def _git(self, *a):
        r = subprocess.run(["git", "-C", self.git] + list(a), capture_output=True, timeout=60)
        if r.returncode != 0:
            die("git %s failed: %s" % (" ".join(a), r.stderr.decode("utf-8", "replace").strip()))
        return r.stdout

    def listing(self):
        """dict: test-dir -> sorted list of entries (subdirs end with '/'). Only dirs directly under tests/."""
        out = {}
        if self.dir:
            t = os.path.join(self.dir, "tests")
            if not os.path.isdir(t):
                die("missing directory " + t)
            for d in sorted(os.listdir(t)):
                p = os.path.join(t, d)
                if os.path.isdir(p):
                    out[d] = sorted(e + ("/" if os.path.isdir(os.path.join(p, e)) else "")
                                    for e in os.listdir(p))
        else:
            raw = self._git("ls-tree", "-r", "-t", "--name-only", "-z", self.tag, "--", "tests").decode("utf-8", "replace")
            paths = [x for x in raw.split("\0") if x]
            if not paths:
                die("tag %s has no tests/ directory" % self.tag)
            dirs = {}
            for p in paths:
                parts = p.split("/")
                if len(parts) == 2:
                    # a file directly in tests/ or a directory entry; dirs identified below
                    dirs.setdefault(parts[1], None)
                elif len(parts) >= 3:
                    dirs.setdefault(parts[1], [])
                    if dirs[parts[1]] is None:
                        dirs[parts[1]] = []
                    if len(parts) == 3:
                        dirs[parts[1]].append(parts[2])
                    else:
                        dirs[parts[1]].append(parts[2] + "/")
            for d, v in dirs.items():
                if v is not None:
                    out[d] = sorted(set(v))
        return out

    def read(self, rel):
        if self.dir:
            with open(os.path.join(self.dir, rel), "rb") as f:
                return f.read()
        return self._git("show", "%s:%s" % (self.tag, rel))


HEADER = "item\tgroup\tvalue\tkey\tref\thow\tnotes\n"


def keyed_rows(rows, fail):
    """(item, group, value, ref, how, notes) rows -> rows with the key column `item|group|value` after value.
    Calls fail() on a tab/newline in item, group or value, and on a key that is not unique within the list."""
    out, seen, dups = [], set(), []
    for r in rows:
        r = tuple(r)
        if any(c in x for x in r[:3] for c in "\t\n\r"):
            fail("tab or newline in item/group/value: %r" % (r[:3],))
        key = "%s|%s|%s" % r[:3]
        if key in seen:
            dups.append(key)
        seen.add(key)
        out.append(r[:3] + (key,) + r[3:])
    if dups:
        fail("%d duplicate key(s), first: %s" % (len(dups), "; ".join(dups[:5])))
    return out


def apply_at_tag(a, fail):
    for spec in a.at_tag:
        name, _, tag = spec.partition("=")
        if name == "linux" and tag:
            a.linux_tag = tag
        elif name == "e2fsprogs" and tag:
            a.e2fsprogs_tag = tag
        else:
            fail("--at-tag wants linux=TAG or e2fsprogs=TAG, got %r" % spec)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--linux-tag", default="v7.3")
    ap.add_argument("--e2fsprogs-tag", default="v1.47.4")
    ap.add_argument("--out", default=".corpus-work/ext4/lists/invariant/e2fsprogs-tests.tsv")
    ap.add_argument("--at-tag", action="append", default=[], metavar="NAME=TAG",
                    help="pin a source tag: linux=TAG or e2fsprogs=TAG (repeatable; overrides --linux-tag/--e2fsprogs-tag)")
    a = ap.parse_args()
    apply_at_tag(a, die)
    t0 = time.time()
    src = Source(a.src_root, a.e2fsprogs_tag)
    lst = src.listing()
    tests = {d: e for d, e in lst.items() if TEST_RE.match(d)}
    helpers = {d: e for d, e in lst.items() if d not in tests}
    if not tests:
        die("no test directories found")
    rows = []
    for d, ents in tests.items():
        files = [e for e in ents]
        pref = d.split("_", 1)[0] + "_"
        note = ""
        if "name" in ents:
            txt = src.read("tests/%s/name" % d).decode("utf-8", "replace")
            note = txt.rstrip("\n").replace("\\", "\\\\").replace("\t", "\\t").replace("\r", "").replace("\n", "\\n")
        anchor = "name" if "name" in ents else ("script" if "script" in ents else (files[0] if files else ""))
        if not anchor:
            die("test directory %s is empty" % d)
        ref = "e2fsprogs:tests/%s/%s:1" % (d, anchor)
        rows.append((d, pref, ",".join(files), ref, "text-only", note))
        if time.time() - t0 > 600:
            die("total time limit of 600 s exceeded")
    rows.sort(key=lambda r: (r[1], r[0]))
    rows = keyed_rows(rows, die)

    # self-check, counted a second way: name-or-script directories, plus tests with neither
    # (they are tests by the Makefile rule), must equal the rows.
    with_marker = sum(1 for d, e in tests.items() if "name" in e or "script" in e)
    neither = sorted(d for d, e in tests.items() if "name" not in e and "script" not in e)
    if with_marker + len(neither) != len(rows) or len(rows) != len(tests):
        die("self-check mismatch: %d name/script + %d neither != %d rows" % (with_marker, len(neither), len(rows)))
    # no name/script file may sit in a helper directory
    for d, e in helpers.items():
        if "name" in e or "script" in e:
            die("helper directory %s holds a name or script file" % d)

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(HEADER)
        for r in rows:
            f.write("\t".join(r) + "\n")
    print("rows=%d name_or_script=%d neither=%d helpers=%s" % (len(rows), with_marker, len(neither), ",".join(sorted(helpers))), file=sys.stderr)
    print("neither: " + ",".join(neither), file=sys.stderr)
    print("self-check: ok", file=sys.stderr)


if __name__ == "__main__":
    main()
