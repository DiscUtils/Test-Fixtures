"""What a job must leave on its volume: reads a job file (and the log of its run) and gives every file with its content.

Also compares the listing that job.exe wrote with that expectation. Language of the job: ../README.md.

  jobmodel.py expect JOB [LOG]             the expected files, one line each
  jobmodel.py listing JOB LOG LISTING      exit code 1 if the writer's own listing differs from the job
"""
import hashlib, re, struct, sys

QUIET = {"settings", "query", "list", "close", "cut", "idle", "flush"}


def split(line):
    out, i, n = [], 0, len(line)
    while i < n:
        if line[i] in " \t":
            i += 1
        elif line[i] == "#":
            break
        elif line[i] == '"':
            i += 1; w = ""
            while i < n and line[i] != '"':
                if line[i] == "\\" and i + 1 < n and line[i + 1] in '"\\':
                    i += 1
                w += line[i]; i += 1
            i += 1; out.append(w)
        else:
            j = i
            while j < n and line[j] not in " \t":
                j += 1
            out.append(line[i:j]); i = j + 1
    return out


def number(s):
    m = re.fullmatch(r"(0x[0-9a-fA-F]+|\d+)([KM]?)", s)
    return int(m[1], 0) << {"": 0, "K": 10, "M": 20}[m[2]]


def name(s):
    return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), s)


def rand(x, size):
    out = bytearray()
    while len(out) < size:
        x ^= x << 13 & 0xFFFFFFFF; x ^= x >> 17; x ^= x << 5 & 0xFFFFFFFF
        out += struct.pack("<I", x)
    return bytes(out[:size])


def text(start, size):
    first = start >> 4
    s = b"".join(b"line %08x..\n" % (k & 0xFFFFFFFF) for k in range(first, (start + size + 15) // 16 + 1))
    return s[start - first * 16:][:size]


def generate(a):
    k = a[0]
    if k == "str": return a[1].encode("utf-8")
    if k == "rand": return rand(number(a[1]), number(a[2]))
    if k == "text": return text(0, number(a[1]))
    if k == "fill": return bytes([int(a[1], 16)]) * number(a[2])
    if k == "mix":
        x, size, unit, out, pos = number(a[1]), number(a[2]), number(a[3]), bytearray(), 0
        while pos < size:
            u = pos // unit & 3
            if u == 1:
                part = rand(x, unit)
                for _ in range(unit // 4):
                    x ^= x << 13 & 0xFFFFFFFF; x ^= x >> 17; x ^= x << 5 & 0xFFFFFFFF
            else:
                part = text(pos, unit) if u == 0 else bytes(unit) if u == 2 else text(pos, unit // 2) + bytes(unit - unit // 2)
            out += part; pos += unit
        return bytes(out[:size])
    raise ValueError(a)


class Node:
    def __init__(self, folder=False):
        self.folder, self.streams, self.links, self.know = folder, {}, 1, {}
        if not folder: self.streams[""] = b""


class Model:
    def __init__(self):
        self.files, self.skipped, self.checks = {}, [], []

    def file(self, path):
        p, _, stream = path.partition(":")
        return self.files.setdefault(p, Node()), stream

    def run(self, job, log=None):
        results = {}
        if log:
            for m in re.finditer(r" END (\d+) error=(\d+) exit=(\d+)", log):
                results[int(m[1])] = (int(m[2]), int(m[3]))
        n, notes = 0, []
        for line in job.replace("\r", "").split("\n"):
            if line.startswith("#:"):
                notes.append(line[2:].strip()); continue
            a = split(line)
            if not a or a[0] in ("job", "signature", "base"): continue
            n += 1
            while a and (a[0] == "may" or a[0].startswith("limit=")): a.pop(0)
            if log and results.get(n, (1, 0)) != (0, 0):
                self.skipped.append((n, line)); notes = []; continue
            self.checks += notes; notes = []
            self.step(a)

    def step(self, a):
        v, f = a[0], self.files
        if v in QUIET: return
        if v == "tool":
            if a[2].startswith("format"): f.clear()
            return
        p = name(a[1])
        if v == "mkdir": f[p] = Node(True)
        elif v in ("file", "posix", "append"):
            node, s = self.file(p); node.streams[s] = (node.streams.get(s, b"") if v == "append" else b"") + generate(a[2:])
        elif v == "many":
            for i in range(number(a[2])): self.file("%s/%s%04d%s" % (p, name(a[3]), i, name(a[4])))[0].streams[""] = b"%04d" % i
        elif v == "streams":
            for i in range(number(a[2])): f[p].streams["%s%03d" % (name(a[3]), i)] = rand(i + 1, number(a[4]))
        elif v == "weave":
            for k, q in enumerate((p, name(a[2]))): self.file(q)[0].streams[""] = rand(1000 + k, number(a[3]) * number(a[4]))
        elif v == "link":
            f[p] = f[name(a[2])]; f[p].links += 1
        elif v == "delete":
            if ":" in p: q, _, s = p.partition(":"); del f[q].streams[s]
            else: f.pop(p).links -= 1
        elif v == "rename":
            q = name(a[2])
            for k in [k for k in f if k == p or k.startswith(p + "/")]: f[q + k[len(p):]] = f.pop(k)
        elif v == "size":
            node, s = self.file(p); z = number(a[2]); node.streams[s] = node.streams[s][:z].ljust(z, b"\0")
        elif v == "hole":
            node, s = self.file(p); o, l = number(a[2]), number(a[3]); d = bytearray(node.streams[s]); l = min(l, len(d) - o); d[o:o + l] = bytes(l); node.streams[s] = bytes(d)
        elif v == "attr": f[p].know["attributes"] = number(a[2]) & 7
        elif v == "times": f[p].know["times"] = [number(x) for x in a[2:5]]
        elif v == "ea": f[p].know["ea"] = (a[2], a[3])
        elif v == "compress":          # the file attribute follows the unnamed stream only
            if ":" not in p: f[p].know["compressed"] = True
        elif v == "sparse": f[p.partition(":")[0]].know["sparse"] = True
        elif v == "junction": f[p].know["reparse"] = 0xA0000003; f[p].know["target"] = a[2]
        elif v == "objid": f[p].know["objid"] = a[2]
        elif v == "owner": f[p].know["owner"] = a[2:4]
        elif v == "acl": f[p].know["aces"] = None if a[2] == "null" else 0 if a[2] == "empty" else number(a[3]) if a[2] == "many" else len(a) - 2
        else: raise ValueError("unknown step " + v)


def sid(b, o):
    n = b[o + 1]
    return "S-1-%d" % int.from_bytes(b[o + 2:o + 8], "big") + "".join("-%d" % x for x in struct.unpack_from("<%dI" % n, b, o + 8))


def read_listing(text):
    out, bad, ended = {}, [], False
    for line in text.replace("\r", "").split("\n"):
        c = line.split("\t")
        if line == "END": ended = True; continue
        if len(c) < 3: continue
        if c[0] == "!": bad.append(line); continue
        e = out.setdefault(name(c[1]), {"streams": {}})
        if c[0] == "I": e["index"] = {"short": name(c[2]), "attributes": int(c[3], 16), "size": int(c[4]), "times": [int(x, 16) for x in c[5:8]], "tag": int(c[8], 16)}
        if c[0] == "R": e["record"] = {"attributes": int(c[2], 16), "size": int(c[3]), "times": [int(x, 16) for x in c[4:7]], "links": int(c[7]), "id": int(c[8], 16)}
        if c[0] == "S": e["streams"][re.sub(r"^:|:\$DATA$", "", name(c[2]))] = (int(c[3]), c[4])
        if c[0] in "EXOP": e[{"E": "ea", "X": "reparse", "O": "objid", "P": "sd"}[c[0]]] = bytes.fromhex(c[2])
    return out, bad, ended


def compare_listing(model, text):
    """Differences between the job and the listing, files that the job did not make included."""
    got, diff, ended = read_listing(text)
    diff = ["the lister: " + b for b in diff]
    if not ended: diff.append("the listing has no end")
    got.pop(".", None)
    for p in sorted(set(got) - set(model.files)):
        if not p.split("/")[0] == "System Volume Information": diff.append("not in the job: " + p)
    for p in sorted(set(model.files) - set(got)): diff.append("missing: " + p)
    for p in sorted(set(model.files) & set(got)):
        m, g, k = model.files[p], got[p], model.files[p].know
        r = g.get("record")
        if not r: diff.append(p + ": no record"); continue
        def want(what, a, b):
            if a != b: diff.append("%s: %s is %s, the job says %s" % (p, what, b, a))
        want("folder", m.folder, bool(r["attributes"] & 16))
        if not m.folder: want("link count", m.links, r["links"])
        want("streams", {s: (len(d), hashlib.sha256(d).hexdigest()) for s, d in m.streams.items()}, g["streams"])
        if "attributes" in k: want("attributes", k["attributes"], r["attributes"] & 7)
        if "times" in k: want("times", k["times"], r["times"])
        if "compressed" in k: want("compressed", True, bool(r["attributes"] & 0x800))
        if "sparse" in k: want("sparse", True, bool(r["attributes"] & 0x200))
        if "reparse" in k:
            want("reparse tag", k["reparse"], struct.unpack_from("<I", g.get("reparse", bytes(4)))[0])
            want("reparse target", True, ("\\??\\" + k["target"]).encode("utf-16-le") in g.get("reparse", b""))
        if "objid" in k: want("object id", k["objid"].lower()[:32], g.get("objid", b"").hex()[:32])
        if "ea" in k:
            e = g.get("ea", b""); nl, vl = (e[5], struct.unpack_from("<H", e, 6)[0]) if len(e) > 8 else (0, 0)
            want("extended attribute", (k["ea"][0].upper(), k["ea"][1].lower()), (e[8:8 + nl].decode("latin-1"), e[9 + nl:9 + nl + vl].hex()))
        sd = g.get("sd")
        if "owner" in k and sd: want("owner and group", k["owner"], [sid(sd, struct.unpack_from("<I", sd, o)[0]) for o in (4, 8)])
        if "aces" in k and sd:
            o = struct.unpack_from("<I", sd, 16)[0]; want("number of ACEs", k["aces"], struct.unpack_from("<H", sd, o + 4)[0] if o else None)
    return diff


def load(job_path, log=None, base=None):
    """base: a list of (job file, log text) that ran on the volume before."""
    m = Model()
    for p, l in base or []: m.run(open(p, encoding="utf-8").read(), l)
    m.checks, m.skipped = [], []
    m.run(open(job_path, encoding="utf-8").read(), log)
    return m


if __name__ == "__main__":
    rd = lambda p: open(p, encoding="latin-1", newline="").read()
    if sys.argv[1] == "expect":
        m = load(sys.argv[2], rd(sys.argv[3]) if len(sys.argv) > 3 else None)
        for p, n in sorted(m.files.items()):
            print("DIR " if n.folder else "FILE", ascii(p)[1:-1], n.links, {s: (len(d), hashlib.sha256(d).hexdigest()[:12]) for s, d in list(n.streams.items())[:4]}, n.know or "")
        for s in m.skipped: print("SKIPPED", *s)
    else:
        m = load(sys.argv[2], rd(sys.argv[3])); d = compare_listing(m, rd(sys.argv[4]))
        for s in m.skipped: print("skipped step", *s)
        print("\n".join(d) or "the listing agrees with the job: %d files and folders" % len(m.files)); sys.exit(bool(d))
