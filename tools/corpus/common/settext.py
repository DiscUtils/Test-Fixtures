"""What build-text.py and shows-text.py share: one set's records, manifests, build logs, views and dumps, the paths and sizes a text states,
and the rewriting of cases.jsonl. Standard library only; imported, not run."""
import glob
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402
import fixturelib as fl  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
UNIT = {"": 1, "k": 1 << 10, "m": 1 << 20, "g": 1 << 30, "t": 1 << 40}
# an absolute path in prose: not part of a longer token, not a machine folder, not a source file
PATH = re.compile(r"(?<![\w./$<>*}\])@:-])/(?!dev\b|mnt\b|proc\b|sys\b|tmp\b|run/m\b)[A-Za-z0-9_][\w.@+-]*(?:/[\w.@+-]+)*")
SOURCE_FILE = re.compile(r"\.(?:c|h|md|py|rs|go|cpp|hpp|S)$")
# a size of the image in prose: (pattern, group of the number and unit). Only what names the image, device or disk: a "volume" may be a logical one.
SIZES = (re.compile(r"(?P<tok>(?P<n>\d+) ?(?P<u>Ki|Mi|Gi|Ti)B)(?:[ ,]+(?:sparse|512-byte-sector|raw))? (?:image|device|disk)(?:s|\(s\))?(?![\w-])(?! group)"),
         re.compile(r"\b(?:devices|images|disks)\b[^.;]{0,40}? size of (?P<tok>(?P<n>\d+) ?(?P<u>Ki|Mi|Gi|Ti)B)\b"),
         re.compile(r"\b(?:image|device|disk)(?:s|\(s\))? (?:of|is) (?P<tok>(?P<n>\d+) ?(?P<u>Ki|Mi|Gi|Ti)B)\b"),
         re.compile(r"\b(?:mkfs|format)[^;.]{0,60}? on (?:a |one )?(?P<tok>(?P<n>\d+) ?(?P<u>Ki|Mi|Gi|Ti)B)\b(?! file system)"),
         re.compile(r"truncate -s (?P<tok>(?P<n>\d+)(?P<u>[KMGT]?))\b"))


def size_of(token):
    """Bytes of `16M`, `16 MiB`, `16777216`; None for what is no size."""
    m = re.fullmatch(r"(\d+) ?([KMGTkmgt]?)(?:i?B)?", str(token or "").strip())
    return int(m[1]) * UNIT[m[2].lower()] if m else None


def human(n):
    for u in ("t", "g", "m", "k"):
        if n and n % UNIT[u] == 0:
            return f"{n // UNIT[u]} {u.upper()}iB"
    return str(n)


def stated_sizes(text):
    """[(start, end, bytes, token)] of every image size the text states."""
    out = []
    for pat in SIZES:
        for m in pat.finditer(text or ""):
            b = size_of(m["n"] + m["u"][:1])
            if b:
                out.append((m.start("tok"), m.end("tok"), b, m["tok"]))
    return sorted(set(out))


def stated_paths(text):
    """The absolute paths a text names, in order, without a closing full stop; source files and `a:/path` citations are left out."""
    out = []
    for m in PATH.finditer(text or ""):
        p = m[0].rstrip(".")
        if len(p) > 1 and not SOURCE_FILE.search(p) and p not in out:
            out.append(p)
    return out


def replace_path(text, old, new):
    """The text with the path `old` as a whole token replaced by `new`."""
    return re.sub(r"(?<![\w./$<>*}\])@:-])" + re.escape(old) + r"(?![\w/@+-]|\.\w)", lambda m: new, text)


class Set:
    """One catalog and its fixtures, as a worktree holds them."""

    def __init__(self, fs, root=None):
        self.fs, self.root = fs, Path(root or REPO)
        self.folder, self.images = self.root / "catalog" / fs, self.root / "images" / fs
        if not (self.folder / "cases.jsonl").is_file():
            raise fl.Fatal(f"{self.folder / 'cases.jsonl'} is not there: give the worktree of the set with --root")
        self.records = casebook.cases(self.folder)
        self.manifests = {}
        for p in sorted(glob.glob(str(self.images / "*.manifest.json"))):
            m = fl.load_json(p)
            self.manifests[m.get("fixture") or Path(p).name[:-len(".manifest.json")]] = m
        self.where = {}
        for slug, m in self.manifests.items():
            for c in (m.get("expect") or {}).get("cases") or []:
                self.where.setdefault(c["id"], []).append(slug)
        self._builds, self._views, self._dumps = {}, {}, {}

    def entry(self, slug, case):
        return next((c for c in (self.manifests[slug].get("expect") or {}).get("cases") or [] if c["id"] == case), {})

    def build(self, slug):
        if slug not in self._builds:
            p = self.images / f"{slug}.build.json"
            self._builds[slug] = fl.load_json(p) if p.is_file() else None
        return self._builds[slug]

    def view(self, slug):
        """({path: line}, head) of the fixture's view; None where the worktree has none."""
        if slug not in self._views:
            p = self.images / f"{slug}.view.jsonl"
            if not fl.is_kept(p):
                self._views[slug] = None
            else:
                lines, head = {}, None
                text = b"".join(fl.kept_content(p)).decode("utf-8")
                for raw in text.split("\n"):
                    if raw.strip():
                        x = json.loads(raw)
                        if head is None:
                            head = x
                        elif x.get("path"):
                            lines[x["path"]] = x
                self._views[slug] = (lines, head or {})
        return self._views[slug]

    def dump(self, slug):
        """The dump's text, '' where there is none."""
        if slug not in self._dumps:
            p = self.images / f"{slug}.dump.txt"
            self._dumps[slug] = b"".join(fl.kept_content(p)).decode("utf-8", "replace") if fl.is_kept(p) else ""
        return self._dumps[slug]

    def log_text(self, slug):
        """(the run lines of the build log, one per line, its notes)."""
        b = self.build(slug) or {}
        runs = "\n".join(" ".join(str(a) for a in e.get("argv") or []) for e in b.get("log") or [] if e.get("kind") == "run")
        notes = " ".join(str(e.get("text", "")) for e in b.get("log") or [] if e.get("kind") != "run")
        return runs, notes

    def tools(self):
        """The names of the programs that make this format's images: the writers of sources.json, the tools of keys.tsv, what the plug-in
        names, and every format command of the set's build logs."""
        out = set()
        src = self.folder / "sources.json"
        for w in (fl.load_json(src).get("writers") or []) if src.is_file() else []:
            if re.fullmatch(r"[a-z][\w.+-]*", w.get("writer") or ""):
                out.add(w["writer"])
        keys = self.folder / "keys.tsv"
        if keys.is_file():
            for line in keys.read_text(encoding="utf-8").split("\n")[1:]:
                tool = line.split("\t")[1] if line.count("\t") >= 1 else ""
                if re.fullmatch(r"[a-z][\w.+-]*", tool):
                    out.add(tool)
        try:
            fmt = fl._formats().load(self.fs)
            out |= set(fmt.PLAIN_FLAGS) | {t for t in fmt.HOST_TOOLS if "." in t or "mk" in t}
        except fl._formats().Fatal:
            pass
        for slug in self.manifests:
            argv = fl.log_configuration(self.build(slug) or {}).get("format_argv") or []
            if argv:
                out.add(Path(str(argv[0])).name)
        return out - {"truncate", "dd", "env", "mount", "python3", "sh", "bash"}


def get(record, field):
    """The value at `build.0.how`, `expected.shows`, `scenario`."""
    v = record
    for k in field.split("."):
        v = v[int(k)] if isinstance(v, list) else v.get(k)
        if v is None:
            return None
    return v


def put(record, field, value):
    *head, last = field.split(".")
    v = record
    for k in head:
        v = v[int(k)] if isinstance(v, list) else v[k]
    if isinstance(v, list):
        v[int(last)] = value
    else:
        v[last] = value


def write_records(folder, changed):
    """Rewrite the lines of cases.jsonl whose records are in `changed` ({id: record}), every other line as it was. Returns how many."""
    p = Path(folder) / "cases.jsonl"
    lines, n = p.read_text(encoding="utf-8").split("\n"), 0
    for i, line in enumerate(lines):
        if line.strip():
            cid = json.loads(line)["id"]
            if cid in changed:
                new = json.dumps(changed[cid], ensure_ascii=False)
                if new != line:
                    lines[i], n = new, n + 1
    fl.atomic_write_text(p, "\n".join(lines))
    return n


def tsv_cell(v, width=300):
    return str(v)[:width].replace("\t", " ").replace("\n", " ")
