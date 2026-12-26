"""Shared helpers for the UDF recipe anchor extractors (tool_options.py, mount_options.py, ioctls.py).
Not run directly. Needs Python 3.8+. Source tree: <src-root>/<name>/<tag>; a file missing in a tree that is a git checkout
(<src-root>/<name>/.git) is read with `git show <tag>:<path>`; otherwise missing input is an error (exit 2)."""
import argparse, os, re, subprocess, sys

HEADER = "item\tgroup\tvalue\tkey\tref\thow\tnotes"
DEFAULT_TAGS = {"linux": "v7.3", "udftools": "2.3", "src": "netbsd-10-branch-867ccd5d", "cdrkit": "1.1.11"}


class Fail(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def tagkey(t):
    m = re.match(r"v?(\d+)\.(\d+)(?:\.(\d+))?", t)
    return tuple(int(x or 0) for x in m.groups()) if m else None


def parse_args(desc, argv=None):
    ap = argparse.ArgumentParser(description=desc)
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag", default="", help="NAME=TAG[,NAME=TAG] e.g. linux=v5.2")
    a = ap.parse_args(argv)
    tags = dict(DEFAULT_TAGS)
    for kv in filter(None, a.at_tag.split(",")):
        k, _, v = kv.partition("=")
        if not v:
            raise Fail(1, "bad --at-tag " + kv)
        tags[k] = v
    return a, tags


class Src:
    def __init__(self, root, tags):
        self.root, self.tags = root, tags

    def read(self, name, path, required_from=None):
        """Return (text, note); (None, 'not present at TAG') when the tag is older than required_from; Fail(2) otherwise."""
        tag = self.tags[name]
        d = os.path.join(self.root, name, tag)
        if not os.path.isdir(d):
            g = os.path.join(self.root, name)
            if os.path.isdir(os.path.join(g, ".git")):
                try:
                    return subprocess.check_output(["git", "-C", g, "show", f"{tag}:{path}"], text=True, errors="replace"), "read via git show"
                except Exception:
                    pass
            raise Fail(2, f"source tree {d} not cached")
        p = os.path.join(d, path)
        if os.path.isfile(p):
            with open(p, encoding="utf-8", errors="replace", newline="") as f:
                return f.read().replace("\r\n", "\n"), ""
        rf, tk = (required_from or {}).get(name), tagkey(tag)
        if rf and tk and tk < rf:
            return None, f"not present at {tag}"
        raise Fail(2, f"missing input {name}:{path} at {tag}")


class Rows:
    def __init__(self):
        self.rows, self.keys = [], {}

    def add(self, item, group, value, ref, how, notes=""):
        key = f"{item}|{group}|{value}"
        if key in self.keys:
            r = self.rows[self.keys[key]]
            r[6] = (r[6] + "; " if r[6] else "") + "also " + ref
            sys.stderr.write("DUPLICATE KEY merged: " + key + "\n")
            return
        self.keys[key] = len(self.rows)
        self.rows.append([item, group, value, key, ref, how, notes.replace("\t", " ").replace("\n", " ")])

    def absent(self, item, group, note):
        self.add(item, group, "not-present", "", "absent", note)

    def write(self, out):
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(HEADER + "\n")
            for r in self.rows:
                f.write("\t".join(r) + "\n")


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def strip_comments(t):
    return re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), t, flags=re.S)


def run(main, desc):
    try:
        a, tags = parse_args(desc)
        rows, msg = main(a, Src(a.src_root, tags), tags)
        rows.write(a.out)
        print(msg)
        return 0
    except Fail as e:
        print("ERROR:", e, file=sys.stderr)
        return e.code
