"""Does the comparison find a wrong answer? Two trials with planted faults over finished runs of proof.ps1. Runs in WSL, no machine needed.

  test-compare.py RUN...        each folder of runs with <name>-ro.view.jsonl, its job and log, and the readers' .json files beside it

1. For every field of the server's view: one value is changed, once per volume that has it, and compare.py check has to report it.
   The table says which sources found it: a field that only "records" (our own reader) finds is confirmed by no outside program.
2. For every volume: single bytes of a copy of the image are changed where they matter, all readers but ntfs3 read the copy, and
   the check against the untouched view has to fail.
Exit code 1 if a fault went unseen.
"""
import copy, glob, json, os, re, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(here, "..", "host")]
import rawntfs
LAB = os.environ.get("LAB") or next(iter(sorted(glob.glob("/home/*/ntfs-lab"))), os.path.expanduser("~/ntfs-lab"))
CHECK = [sys.executable, os.path.join(here, "compare.py")]; PYFS = [os.path.join(LAB, "pyenv", "bin", "python"), CHECK[1]]


# said by the running driver, or by nobody but Windows: a fault there is not found, and no answer rests on it
UNCOVERED = {"volume: volume." + k for k in ("format", "space", "ntfs:file_system_name", "ntfs:log_version", "ntfs:longest_name", "ntfs:physical_sector_size", "ntfs:reserved_clusters", "ntfs:volume_features")} | {
    "ntfs:%s (root)" % k for k in ("allocated", "compression", "runs")} | {"ntfs:%s of a folder" % k for k in ("allocated", "compression", "runs")}


def check(view, base, others):
    j = ["--job", base + ".job", base + ".log"] + (["--also", base + ".also.json"] if os.path.exists(base + ".also.json") else [])
    r = subprocess.run(CHECK + ["check", view, *j, "--ignore", os.path.join(here, "known-differences.tsv"), "--all", *others], capture_output=True, text=True, errors="replace")
    if r.returncode not in (0, 1) or r.stderr: sys.exit(r.stderr)
    return r.returncode, r.stdout


def who(out, path):
    """The sources that report something of this very object; one that stopped on the image has not found the fault."""
    return {l.split()[1] for l in out.splitlines() if l.startswith("DIFF") and " unread: " not in l and (" volume " in l if path is None else not path or ascii(path) in l or repr(path) in l)}


def other(x, key):
    """A value that is wrong, of the same kind."""
    if isinstance(x, bool): return not x
    if isinstance(x, int): return x + 1
    if isinstance(x, list): return x[:-1] if x else [[0, 1, 1]] if key == "runs" or key == "ntfs:runs" else [[0, 1]] if key == "holes" else ["hidden"]
    if isinstance(x, str) and re.match(r"\d{4}-\d\d-\d\dT", x): return x[:-2] + ("1" if x[-2] != "1" else "2") + "Z"
    if isinstance(x, str) and x: return x[:-1] + ("0" if x[-1] != "0" else "1")
    return None


def places(e):
    """(name of the field, path of keys) of everything in a line that has a value"""
    def walk(x, keys):
        for k, y in x.items():
            if isinstance(y, dict):
                if y: yield from walk(y, keys + [k])
            elif y is not None and k not in ("category", "errors", "sddl", "fixture", "path", "name_raw"): yield keys + [k]
    for k in walk(e, []): yield re.sub(r"^(ntfs:streams|xattrs)\.(.*)\.(content\.)?(\w+)$", r"\1.*.\3\4", ".".join(k)), k


def main(runs):
    found, unseen = {}, 0; tmp = tempfile.mkdtemp(prefix="ntfs-test-compare."); w = os.path.join(tmp, "view.jsonl")
    for view in sorted(v for r in runs for v in glob.glob(os.path.join(r, "p-*-ro.view.jsonl"))):
        base = view[:-len("-ro.view.jsonl")]; others = sorted(glob.glob(base + "-ro.*.json")); lines = [json.loads(l) for l in open(view, encoding="utf-8")]
        if not others: continue
        def trial(name, change, path):
            nonlocal unseen
            l = copy.deepcopy(lines); change(l); open(w, "w", encoding="utf-8").write("\n".join(json.dumps(x) for x in l)); _, out = check(w, base, others); t = found.setdefault(name, {})
            for s in who(out, path) or {"NOBODY"}: t[s] = t.get(s, 0) + 1
        clean = check(view, base, others)
        if clean[0]: sys.exit("%s differs without a fault:\n%s" % (base, clean[1]))
        done = set()
        for i, e in reversed(list(enumerate(lines))):       # the last lines first: the root is the odd one
            for name, keys in places(e):
                name = ("volume: " if not i else "") + name + (" (root)" if e.get("path") == "/" else " of a folder" if name in ("ntfs:allocated", "ntfs:compression", "ntfs:runs") and e.get("type") == "dir" else "")
                if name in done or e.get("path", "").startswith("/System Volume"): continue
                def change(l):
                    x = l[i]
                    for k in keys[:-1]: x = x[k]
                    x[keys[-1]] = other(x[keys[-1]], keys[-1])
                done.add(name); trial(name, change, "" if "path_raw" in name else e.get("path"))
        last = len(lines) - 1
        trial("a file missing", lambda l: l.pop(last), lines[last]["path"]); trial("a file too many", lambda l: l.append(dict(l[last], path="/not there")), "/not there")
        s = next((i for i, e in enumerate(lines) if e.get("ntfs:streams")), None)
        if s:
            trial("a stream missing", lambda l: l[s]["ntfs:streams"].popitem(), lines[s]["path"]); trial("a stream too many", lambda l: l[s]["ntfs:streams"].update({"nobody": {"size": 0, "allocated": 0, "content": None, "runs": None}}), lines[s]["path"])
        # 2: the image
        v = rawntfs.Volume(base + ".img"); img = open(base + ".img", "rb").read(); hits = []
        n = max((n for n in v.files if n > 26 and v.paths.get(n) and not v.paths[n][0].startswith(("$", "System")) and not v.recs[n].folder), default=None)
        rec = v.mft_runs[0][1] * v.cluster + n * v.record if n * v.record < v.mft_runs[0][0] * v.cluster else None
        if rec:
            def at(t, o):
                a = v.recs[n].first + rec
                while int.from_bytes(img[a:a + 4], "little") != t: a += int.from_bytes(img[a + 4:a + 8], "little")
                return a + 24 + o if img[a + 8] == 0 else None
            hits += [(w, at(*o), "/" + v.paths[n][0]) for w, o in (("time in the record", (0x10, 8)), ("flag in the record", (0x10, 32)), ("security id", (0x10, 52)), ("letter of the name in the record", (0x30, 66)))]
        big = next(((a, m) for m in v.files if m > 26 and v.paths.get(m) and not v.paths[m][0].startswith(("$", "System")) for a in v.attrs(m, 0x80, "") if a.nonresident and a.runs and a.runs[0][1]), None)
        if big: hits.append(("byte of content", big[0].runs[0][1] * v.cluster + 700, "/" + v.paths[big[1]][0]))
        for what, o, path in hits:
            if o is None or what == "flag in the record" and img[o] & 1: continue
            b = bytearray(img); b[o] ^= 1; f = os.path.join(tmp, "v.img"); open(f, "wb").write(b); out = []
            for r, py in (("records", CHECK), ("sleuthkit", CHECK), ("libfsntfs", PYFS)):
                q = os.path.join(tmp, r + ".json"); p = subprocess.run(py + ["outside", r, f, view, q], capture_output=True, text=True)
                if p.returncode: json.dump({"reader": r, "failed": "stopped"}, open(q, "w"))
                out.append(q)
            _, text = check(view, base, out); t = found.setdefault("IMAGE: " + what, {})
            for s in who(text, path) or {"NOBODY"}: t[s] = t.get(s, 0) + 1
    order = ["job", "sleuthkit", "libfsntfs", "ntfs3", "records", "NOBODY"]; print("%-46s %s" % ("fault", " ".join("%9s" % s for s in order)))
    for name, t in sorted(found.items()): unseen += t.get("NOBODY", 0) * (name not in UNCOVERED); print("%-46s %s" % (name[:46], " ".join("%9s" % (t.get(s) or ".") for s in order)))
    subprocess.run(["rm", "-rf", tmp]); print("faults that nobody saw, outside what is known to be uncovered:", unseen); return bool(unseen)


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
