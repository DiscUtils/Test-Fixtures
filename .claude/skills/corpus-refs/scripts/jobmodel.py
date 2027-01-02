"""What a job file (SKILL.md, "The job language") leaves on the volume: names, contents, streams, snapshots, attributes, links.

  jobmodel.py JOB SEED            prints the expected listing, a JSON object per name, for a look
  model = Model(job, seed)        model.names {path: Obj}; Content.sha(holes) hashes the bytes outside the holes, sha() all of them
The steps are those of machine/tool/Job.cs; a step that changes no name or byte is known by name, and an unknown one is an error.
"""
import hashlib, json, re, sys
from pathlib import Path
REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "tools" / "corpus" / "common"))
import content as gen
NOTHING = {"wait", "sync", "flush", "opens", "refsutil", "close", "hot-done"}


def words(s):
    r, b, q, any_, i = [], [], False, False, 0
    while i < len(s):
        c = s[i]
        if c == "\\" and s[i + 1:i + 2] == "u" and i + 5 < len(s): b.append(chr(int(s[i + 2:i + 6], 16))); i += 5; any_ = True
        elif c == "\\" and s[i + 1:i + 2] in ("\\", '"') and i + 1 < len(s): i += 1; b.append(s[i]); any_ = True
        elif c == '"': q = not q; any_ = True
        elif c in " \t" and not q:
            if any_: r.append("".join(b))
            b, any_ = [], False
        else: b.append(c); any_ = True
        i += 1
    if any_: r.append("".join(b))
    # two units written apart are one character, half a pair stays half
    return [w.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "surrogatepass") if not re.search("[\ud800-\udfff]", w) else joined(w) for w in r]


def joined(w):
    return re.sub("([\ud800-\udbff])([\udc00-\udfff])", lambda m: chr(0x10000 + (ord(m[1]) - 0xD800 << 10) + ord(m[2]) - 0xDC00), w)


def num(s):
    return num(s[:-1]) << {"K": 10, "M": 20, "G": 30}[s[-1]] if s[-1] in "KMG" else int(s, 0)


def hexes(s):
    a, _, n = s.partition("*")
    return bytes.fromhex(a) * num(n) if n else bytes.fromhex(a)


def path(p):
    s = p.rfind("*")
    if s > 0 and p[s + 1:].isdigit(): d = p.rfind("/", 0, s) + 1; p = p[:d] + p[d:s] * int(p[s + 1:])
    return p


class Content:
    """segments (start, end, source): a source is bytes of the generator (stream, identity, offset in it minus start) or plain bytes; the rest is zero"""
    late = False                                  # behind the last checkpoint of a job that ends with the power cut
    def __init__(self, seed): self.seed, self.size, self.seg, self.loose = seed, 0, [], []
    def copy(self): c = Content(self.seed); c.size, c.seg, c.loose = self.size, list(self.seg), list(self.loose); return c
    def cut(self, a, b):
        out = []
        for s, e, src in self.seg:
            if s < a: out.append((s, min(e, a), src))
            if e > b: t = max(s, b); out.append((t, e, self.shift(src, t - s)))
        self.seg = out
    @staticmethod
    def shift(src, d): return src[d:] if isinstance(src, bytes) else (src[0], src[1], src[2] + d)
    def put(self, at, n, src):
        if n and Content.late: self.loose.append((at, at + n))
        if n: self.cut(at, at + n); self.seg = sorted(self.seg + [(at, at + n, src)], key=lambda x: x[0]); self.size = max(self.size, at + n)
    def resize(self, n): self.cut(n, 1 << 62); self.size = n
    def part(self, a, b): c = self.copy(); c.cut(0, a); c.cut(b, 1 << 62); return [(s - a, e - a, x) for s, e, x in c.seg]
    def chunks(self, holes=()):
        """the bytes outside the holes [offset, length], in order"""
        cuts = sorted([(0, 0)] + [(a, a + n) for a, n in holes] + [(self.size, self.size)]); todo = [(x[1], y[0]) for x, y in zip(cuts, cuts[1:]) if y[0] > x[1]]
        for a, b in todo:
            pos = a
            for s, e, src in self.seg + [(1 << 62, 1 << 62, b"")]:
                if e <= pos: continue
                while pos < min(s, b): n = min(1 << 22, min(s, b) - pos); yield bytes(n); pos += n
                while pos < min(e, b):
                    n = min(1 << 20, min(e, b) - pos); yield src[pos - s:pos - s + n] if isinstance(src, bytes) else gen.stream(self.seed, src[1], src[2] + pos - s, n, src[0]); pos += n
                if pos >= b: break
    def sha(self, holes=()):
        h = hashlib.sha256()
        for c in self.chunks(holes): h.update(c)
        return h.hexdigest()
    def zero_in(self, holes): return not any(s < a + n and e > a for a, n in holes for s, e, _ in self.seg)


class Obj:
    def __init__(self, kind, seed): self.kind, self.data, self.streams, self.snapshots, self.eas = kind, Content(seed), {}, {}, {}; self.times = self.sddl = self.target = self.tag = self.print = None; self.casesens = False; self.unknown = set(); self.attr = None


class Model:
    def __init__(self, job, seed, upto=None, text=None, cut=False):
        """upto: only the steps of the lines up to that number. cut: the job ends with the power cut: bytes written behind "---" and not flushed never reached the disk, and their clusters hold zeros"""
        self.seed, self.names, self.label, self.loose = seed, {"/": Obj("dir", seed)}, None, []
        for n, line in enumerate((text if text is not None else Path(job).read_text(encoding="utf-8")).splitlines(), 1):
            if upto and n > upto: break
            if line.strip() == "---": Content.late = cut
            if not line.strip() or line.strip() == "---" or line.lstrip().startswith("#"): continue
            w = words(line); w = w[1:] if w[0] == "may" else w
            try: self.step(*w)
            except Exception as e: raise SystemExit(f"{job}:{n}: {type(e).__name__} {e}: {line}")
        Content.late = False
        for o in self.names.values():
            for c in (o.data, *o.streams.values()): [c.cut(a, b) for a, b in c.loose]
    def make(self, p, kind="file"):
        p = path(p)
        if p not in self.names:
            if p.rpartition("/")[0] and p.rpartition("/")[0] not in self.names: raise ValueError("no folder " + p.rpartition("/")[0])
            self.names[p] = Obj(kind, self.seed)
        return self.names[p]
    def cont(self, p):
        d, _, f = p.rpartition("/"); f, c, s = f.partition(":"); o = self.make(d + "/" + f)
        return o.streams.setdefault(s, Content(self.seed)) if c else o.data
    def step(self, op, *a):
        if op == "flush": self.cont(a[0]).loose.clear()
        if op == "sync": [c.loose.clear() for o in self.names.values() for c in (o.data, *o.streams.values())]
        if op in NOTHING: return
        if op == "mkdir":                # with the folders above it, as the program makes them
            parts = path(a[0]).split("/"); [self.make("/".join(parts[:i]), "dir") for i in range(2, len(parts) + 1)]
        elif op in ("put", "put1"): at, n = num(a[1]), num(a[2]); self.cont(a[0]).put(at, n, (1 if op == "put1" else 2, a[3] if len(a) > 3 else a[0], num(a[4]) if len(a) > 4 else at))
        elif op == "zeros": c = self.cont(a[0]); c.size = max(c.size, (num(a[1]) + (1 << 24) - 1) >> 24 << 24)
        elif op == "text": b = a[1].encode(); self.cont(a[0]).put(0, len(b), b)
        elif op == "many": [self.cont(f"{a[0]}/{a[2]}{i}{a[3] if len(a) > 3 else ''}").put(0, len(str(i)), str(i).encode()) for i in range(1, num(a[1]) + 1)]
        elif op == "streams": [self.cont(f"{a[0]}:{a[2]}{i}").put(0, num(a[3]), (2, f"{a[0]}:{a[2]}{i}", 0)) for i in range(1, num(a[1]) + 1)]
        elif op == "folders": [self.make(f"{a[0]}/{a[2]}{i}", "dir") for i in range(1, num(a[1]) + 1)]
        elif op == "unmany": [self.names.pop(f"{a[0]}/{a[1]}{i}{a[2]}") for i in range(num(a[3]), num(a[4]) + 1, num(a[5]))]
        elif op == "delete": assert not any(k.startswith(path(a[0]) + "/") for k in self.names); self.names.pop(path(a[0]))
        elif op == "move":
            p, q = path(a[0]), path(a[1])
            for k in [k for k in self.names if k == p or k.startswith(p + "/")]: self.names[q + k[len(p):]] = self.names.pop(k)
        elif op == "link": self.names[path(a[0])] = self.names[path(a[1])]
        elif op == "links": [self.names.__setitem__(f"{a[0]}/{a[2]}{i}{a[4] if len(a) > 4 else ''}", self.names[f"{a[3]}/{a[2]}{i}{a[4] if len(a) > 4 else ''}"]) for i in range(1, num(a[1]) + 1)]
        elif op == "attr": self.names[path(a[0])].attr = num(a[1])
        elif op == "size": self.cont(a[0]).resize(num(a[1]))
        elif op in ("sparse", "alloc"): self.cont(a[0])
        elif op == "zero": c = self.cont(a[0]); c.cut(num(a[1]), num(a[2])); c.size = max(c.size, 0)
        elif op == "clone": f, t, n = map(num, a[2:5]); s = self.cont(a[0]).part(f, f + n); c = self.cont(a[1]); c.cut(t, t + n); [c.put(t + x, y - x, src) for x, y, src in s]; c.size = max(c.size, t + n)
        elif op == "weave":
            for f in a[:2]: self.cont(f).put(0, num(a[2]) * num(a[3]), (2, f, 0))
        elif op == "comb": [self.cont(a[0]).put(i * num(a[3]), num(a[2]), (2, a[0], i * num(a[3]))) for i in range(num(a[1]))]
        elif op == "snapshot": o = self.names[path(a[0])]; o.snapshots[a[1]] = o.data.copy()
        elif op == "integrity": self.make(a[0]).integrity = a[1] == "on"
        elif op == "ea": self.make(a[0]).eas[a[1].upper()] = (hexes(a[2]), len(a) > 3)
        elif op == "times": self.names[path(a[0])].times = [num(x) for x in a[1:5]]
        elif op == "sddl": self.names[path(a[0])].sddl = a[1]
        elif op == "symlink": self.make(a[0], "symlink"); o = self.names[path(a[0])]; o.target, o.folder = a[1], len(a) > 2; o.tag = 0xA000000C
        elif op == "junction": o = self.make(a[0], "dir"); o.target, o.tag = a[1], 0xA0000003
        elif op == "reparse": o = self.make(a[0]); o.tag, o.tagdata = int(a[1], 16), (a[2].lower(), a[3].lower())
        elif op == "casesens": self.names[path(a[0])].casesens = a[1:] != ("off",)
        elif op == "format": self.names = {"/": Obj("dir", self.seed)}; self.label = next((x[3:] for x in a if x.startswith("/V:")), None)
        elif op == "label": self.label = path(a[0])
        elif op == "churn":
            o = self.names[path(a[0])]; o.unknown.add("eas"); self.loose.append(path(a[0]))
        elif op in ("hot", "compress"): p = a[0] if op == "hot" else a[2]; o = self.make(p); o.data.resize(16 << 20); o.unknown.add("data")
        else: raise ValueError("no such step")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace"); m = Model(sys.argv[1], sys.argv[2]); print("label", m.label)
    for p, o in sorted(m.names.items()): print(json.dumps({"path": p, "type": o.kind, "size": o.data.size if o.kind == "file" else None, "streams": {k: c.size for k, c in o.streams.items()}, "snapshots": {k: c.size for k, c in o.snapshots.items()}, "eas": {k: len(v[0]) for k, v in o.eas.items()}, "target": o.target}, ensure_ascii=True))
