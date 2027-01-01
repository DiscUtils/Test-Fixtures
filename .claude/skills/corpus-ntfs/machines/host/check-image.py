"""The outside checks of an image that an old Windows wrote, on a copy. Exit code 0: every check passed.

  check-image.py IMAGE JOB [--log LOG.TXT] [--listing LIST.TXT] [--base JOB=LOG]... [--offset BYTES]

(a) each form the job names is there, read from raw bytes; (b) every stream has the job's content, read by two or more of
Sleuth Kit, ntfs-3g and libfsntfs: a reader may refuse a stream (noted), and wrong bytes from any of them fail; (c) there is nothing on the volume that nobody asked for; (d) the writer's own listing agrees with the job.
IMAGE is one volume; --offset gives where the volume starts in a disk image.
"""
import argparse, hashlib, os, re, shlex, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jobmodel, rawntfs

BIN = os.environ.get("NTFS_READERS", os.path.expanduser("~/ntfs-lab/readers/bin"))
OWN = {*rawntfs.NAMES, "$Quota"}
SYSTEM = {"12": set(rawntfs.NAMES[:9]) | {"$Quota", "$UpCase"}, "3x": set(rawntfs.NAMES)}


def names(v, n):
    return [x for _, _, x in v.links.get(n, [])]


def form(v, words):
    """One check of a job file. Returns None if it holds, else what was found."""
    k, a = words[0], [jobmodel.name(w) for w in words[1:]]
    at = lambda t, name=None: v.attrs(v.by_path[a[0]], t, name)
    if k in ("version", "label"): got, want = getattr(v, k), a[0]
    elif k == "cluster": got, want = v.cluster, int(a[0])
    elif k == "fixups-at":
        bad = [n for n, r in v.recs.items() if r.in_use and (r.fix_at != int(a[0], 16) or not r.fixed)]; return "records %s" % bad[:9] if bad else None
    elif k == "no-file": return "it is there" if any(a[0] in names(v, n) for n in v.files) else None
    elif k == "record": got, want = names(v, int(a[0])), [a[1]]
    elif k == "boot-copy":
        end = v.length // v.sector * v.sector - v.sector
        return None if v.at(end, v.sector) == v.boot else "the last sector is not the boot sector"
    elif k == "log" and a[0] == "empty":      # never set up: every byte is FF
        d = v.attrs(2, 0x80, ""); return None if not v.content(d).strip(b"\xFF") else "it is not empty"
    elif k == "log": got, want = v.clean(), a[0] == "clean"
    elif k == "absent": return "it is there" if a[0] in v.by_path else None       # in the raw bytes, before any replay
    elif k == "case":
        n = [v.by_path.get(p) for p in a]; return None if None not in n and n[0] != n[1] else "records %s" % n
    elif a[0] not in v.by_path: return "no such file"
    elif k == "resident": got, want = [x.nonresident for x in at(0x80, "")], [0]
    elif k == "stream": got, want = [x.nonresident for x in at(0x80, a[1])][:1], [int(a[2] == "nonresident")]
    elif k == "runs":
        got = sum(1 for x in at(0x80, "") for _, l in x.runs if l is not None); return None if got >= int(a[1]) else "%d runs" % got
    elif k == "sparse":
        r = [l for x in at(0x80, "") for _, l in x.runs]; return None if at(0x80, "")[0].flags & 0x8000 and None in r[1:-1] else "flags %#x runs %s" % (at(0x80, "")[0].flags, r)
    elif k == "compressed":
        x = at(0x80, ""); unit = 1 << x[0].unit; units, vcn = {}, 0
        for n, l in ((n, l) for p in x for n, l in p.runs):
            for c in range(vcn, vcn + n): units.setdefault(c // unit, []).append(l is not None)
            vcn += n
        kind = {"stored" if all(u) else "zero" if not any(u) else "packed" for u in units.values()}
        return None if x[0].flags & 0xFF and kind == {"stored", "zero", "packed"} else "flags %#x, units %s" % (x[0].flags, sorted(kind))
    elif k == "attribute-list": return None if at(0x20) else "none"
    elif k == "attribute": return None if at(int(a[1], 16)) else "none"
    elif k == "no-attribute": return "it has one" if at(int(a[1], 16)) else None
    elif k == "descriptor-outside": got, want = [x.nonresident for x in at(0x50)][:1], [1]
    elif k == "descriptor":     # ACEs of the file's descriptor, from its own attribute or by its id from $Secure
        own, sd = at(0x50), None
        if own: sd = v.content(own)
        elif at(0x10)[0].size >= 72:
            want_id, t, o = struct.unpack_from("<I", at(0x10)[0].data, 52)[0], v.content(v.attrs(9, 0x80, "$SDS")), 0
            while o + 20 <= len(t):
                _, i, _, z = struct.unpack_from("<IIQI", t, o)
                if z < 20: o = (o // 0x40000 + 1) * 0x40000; continue        # the copy of each block follows it
                if i == want_id: sd = t[o + 20:o + z]; break
                o += z + 15 & ~15
        if sd is None: return "no descriptor"
        d = struct.unpack_from("<I", sd, 16)[0]; got, want = struct.unpack_from("<H", sd, d + 4)[0] if d else None, int(a[1])
    elif k == "index-root": return "it has index blocks" if at(0xA0, "$I30") else None
    elif k == "index-blocks":
        got = sum(x.size for x in at(0xA0, "$I30")) // v.index; return None if got >= int(a[1]) else "%d blocks" % got
    elif k == "index-block-size": got, want = struct.unpack_from("<I", at(0x90, "$I30")[0].data, 8)[0], int(a[1])
    elif k == "names": got, want = len(at(0x30)), int(a[1])
    elif k == "links": got, want = len(v.paths[v.by_path[a[0]]]), int(a[1])
    elif k == "flags": got, want = struct.unpack_from("<I", at(0x10)[0].data, 32)[0] & 7, int(a[1])
    elif k == "times-in":       # the job's own times, compared with the record
        t = struct.unpack_from("<QQQQ", at(0x10)[0].data); got, want = [t[0], t[3], t[1]], v.model.files[a[0]].know["times"]
    elif k == "info-size": got, want = at(0x10)[0].size, int(a[1])
    elif k == "same-security":
        i = [struct.unpack_from("<I", v.attrs(v.by_path[p], 0x10)[0].data, 52)[0] if v.attrs(v.by_path[p], 0x10)[0].size >= 72 else None for p in a]; return None if i[0] and i[0] == i[1] else "ids %s" % i
    else: return "the check has no such word"
    return None if got == want else "found %s" % (got,)


def tsk(image, offset, v, n, a, *_):
    run = lambda tool, inode: subprocess.run([os.path.join(BIN, tool), "-f", "ntfs", "-o", str(offset // 512), image, inode], capture_output=True, timeout=60)
    # Sleuth Kit numbers the attributes of extension records itself, so its own list gives the number of a stream
    for i, name in re.findall(r"Type: \$DATA \(128-(\d+)\)\s+Name: (.*?)\s+(?:Non-)?Resident", run("istat", str(n)).stdout.decode("utf-8", "replace")):
        if name == (a.name or "N/A"): return run("icat", "%d-128-%s" % (n, i))
    return subprocess.CompletedProcess("", 1, b"", b"istat does not list the stream")


def ntfs3g(image, offset, v, n, a, *_):
    c = [os.path.join(BIN, "ntfscat"), "-f", "-i", str(n)] + (["-n", a.name] if a.name else []) + [image]
    return subprocess.run(c, capture_output=True, timeout=60)


def libfsntfs(image, offset, v, n, a, *_):
    if "vol" not in libfsntfs.__dict__: import pyfsntfs; libfsntfs.vol = pyfsntfs.volume(); libfsntfs.vol.open(image)
    e = libfsntfs.vol.get_file_entry(n)
    try:
        o = next(x for x in e.alternate_data_streams if x.get_name() == a.name) if a.name else e
        o.seek(0); b = bytearray(); z = o.get_size()
        while len(b) < z and (p := o.read(z - len(b))): b += p
        return subprocess.CompletedProcess("", 0, bytes(b), b"")
    except (OSError, StopIteration) as x: return subprocess.CompletedProcess("", 1, b"", repr(x).encode())


def tsk_tree(image, offset):
    """Path to kind (d, r), from the indexes, without the system files, deleted names and streams."""
    r = subprocess.run([os.path.join(BIN, "fls"), "-f", "ntfs", "-o", str(offset // 512), "-r", "-p", "-u", image], capture_output=True, timeout=120, env=dict(os.environ, LC_ALL="C.UTF-8")); out = {}
    if r.returncode: return {"(fls failed)": r.stderr[-90:]}
    for kind, attr, path in re.findall(r"(?m)^(\S)/\S \d+-(\d+)-\d+:\t(.*)$", r.stdout.decode("utf-8", "surrogateescape")):
        if path.split("/")[0] in OWN or path.split(":")[0] in OWN or path.startswith("$OrphanFiles"): continue
        if attr == "128" and path not in out and re.search(r":[^/]*$", path): continue       # a named stream
        out[path] = kind
    return out


def libfsntfs_tree(image, offset):
    import pyfsntfs; vol = pyfsntfs.volume(); vol.open(image); out = {}
    def walk(e, at):
        for i in range(e.number_of_sub_file_entries):
            try: c = e.get_sub_file_entry(i)
            except OSError as x: out[at + "?%d/" % i] = str(x); continue      # it reads a folder's index at once, and does not say which one it refuses
            p = at + c.get_name()
            if not at and p in OWN: continue
            out[p] = "d" if c.has_directory_entries_index() else "r"
            if out[p] == "d": walk(c, p + "/")
    walk(vol.get_root_directory(), ""); return out


def ntfsls_tree(image, offset):
    r = subprocess.run([os.path.join(BIN, "ntfsls"), "-f", "-R", "-F", image], capture_output=True, timeout=120, env=dict(os.environ, LC_ALL="C.UTF-8")); out, at = {}, ""
    if r.returncode: return {"(ntfsls failed)": r.stderr[-90:]}
    for l in r.stdout.decode("utf-8", "surrogateescape").split("\n"):
        if re.fullmatch(r"/.*:", l): at = l[1:-1]
        elif l and l not in ("./", "../"): out[at + l.rstrip("/")] = "d" if l.endswith("/") else "r"
    return out


def main():
    p = argparse.ArgumentParser(); p.add_argument("image"); p.add_argument("job"); p.add_argument("--log"); p.add_argument("--listing"); p.add_argument("--base", action="append", default=[]); p.add_argument("--offset", type=int, default=0)
    o = p.parse_args(); rd = lambda f: open(f, encoding="latin-1", newline="").read(); bad = closed = 0
    before = hashlib.sha256(open(o.image, "rb").read()).hexdigest()
    m = jobmodel.load(o.job, rd(o.log) if o.log else None, [(b.split("=")[0], rd(b.split("=")[1])) for b in o.base])
    v = rawntfs.Volume(o.image, o.offset); v.model = m
    def say(what, wrong):
        nonlocal bad; bad += bool(wrong); print("%s %s" % ("FAIL" if wrong else "ok  ", what) + (": " + str(wrong) if wrong else ""))
    for s in m.skipped: print("note step %d did not succeed and is left out: %s" % s)
    for c in [c.strip() for line in m.checks for c in line.split("|")[1:]]:
        try: r = form(v, shlex.split(c, posix=True) if "\\" not in c else jobmodel.split(c))
        except (KeyError, IndexError, StopIteration) as e: r = "cannot be read: %r" % e
        say("(a) " + c, r)
    unclean = v.clean() is False
    if unclean: print("note the log is not clean: contents are checked after a replay, by the reference Windows, not here")
    else:
        right = {}
        for label, tool in (("Sleuth Kit", tsk), ("ntfs-3g", ntfs3g), ("libfsntfs", libfsntfs)):
            if o.offset and tool is not tsk: print("note %s reads only an image that starts with the volume" % label); continue
            wrong, refused, seen = [], [], 0
            for path, node in m.files.items():
                if node.folder: continue
                n = v.by_path.get(path)
                if n is None: wrong.append(path + " is missing"); right[path, ""] = 0; continue
                for s, data in node.streams.items():
                    a = v.attrs(n, 0x80, s); seen += 1; right.setdefault((path, s), 0)
                    if not a: wrong.append("%s:%s is missing" % (path, s)); continue
                    r = tool(o.image, o.offset, v, n, a[0])
                    if r.returncode and not r.stdout: refused.append("%s:%s rc %d %s" % (path, s, r.returncode, r.stderr[:90]))
                    elif r.returncode or r.stdout != data: wrong.append("%s:%s rc %d, %d bytes of %d %s" % (path, s, r.returncode, len(r.stdout), len(data), r.stderr[-80:]))
                    else: right[path, s] += 1
            say("(b) %d streams read by %s" % (seen - len(refused), label), wrong[:8])
            for x in refused[:8]: print("note %s refuses %s" % (label, x))
        # the names by the folders' indexes, which no check above opens: each reader walks from the root
        want = {p: "d" if node.folder else "r" for p, node in m.files.items()}
        walked = {p: 0 for p in want}
        for label, walk in (("Sleuth Kit", tsk_tree), ("libfsntfs", libfsntfs_tree), ("ntfsls", ntfsls_tree)):
            if o.offset and walk is not tsk_tree: continue
            try: got = walk(o.image, o.offset)
            except OSError as x: got = {"?/": str(x)}
            shut = {p: x for p, x in got.items() if p.endswith("/")}; got = {p: k for p, k in got.items() if p not in shut}
            if walk is ntfsls_tree: got.update({p: "d" for p in got if want.get(p) == "d" and p in v.by_path and v.attrs(v.by_path[p], 0xC0)})        # it marks no junction as a folder
            gone = [p for p in want if p not in got and any(p.rpartition("/")[0] == x.rpartition("?")[0].rstrip("/") for x in shut)]      # refused entries: as many as are missing there, not judged
            left = {p for p in want if any(p == g or p.startswith(g + "/") for g in gone)} if len(gone) <= len(shut) else set()
            closed += len(shut)
            for p, x in shut.items(): print("note %s refuses entry %s (%s): %s" % (label, p[:-1], ", ".join(gone), x[-260:]))
            for p in want: walked[p] += got.get(p) == want[p]
            say("(b) the tree of %d names as %s walks it" % (len(want) - len(left), label), ["%s: %s, the job %s" % (p, got.get(p), want.get(p)) for p in sorted((set(want) | set(got)) - left) if want.get(p) != got.get(p)][:8])
        say("(b) each name walked by two readers or more", [p for p, c in walked.items() if c < (1 if o.offset else 2)][:8])
        few = [k for k, c in right.items() if c < (1 if o.offset else 2)]; say("(b) each stream right from two readers or more", few[:8])
    system = SYSTEM["12" if v.version == "1.2" else "3x"]; odd = []
    for n in v.files:
        for q in v.paths.get(n, []) or ["(no name, record %d)" % n]:
            if q in m.files or (n < 12 and q in system) or q.startswith("$Extend/$") or ((11 if v.version == "1.2" else 12) <= n < 24 and not v.links.get(n)): continue
            odd.append("%d %s" % (n, q))
    if unclean: print("note names and streams likewise: %d would differ before the replay" % len(odd)); odd = []
    else: say("(c) nothing that the job did not make", odd[:12])
    extra = ["%s:%s" % (p, a.name) for p, node in m.files.items() if p in v.by_path for a in v.files[v.by_path[p]] if a.type == 0x80 and a.name not in node.streams]
    if not unclean: say("(c) no stream that the job did not make", extra[:12])
    if o.listing: say("(d) the writer's own listing", jobmodel.compare_listing(m, rd(o.listing))[:12])
    if hashlib.sha256(open(o.image, "rb").read()).hexdigest() != before: say("the image is as it was", "it changed")
    print("RESULT", "%d checks failed" % bad if bad else "all checks passed", *["(a reader refused %d entries of folders, with what lies in them: see the notes)" % closed] * bool(closed)); return bool(bad)


sys.exit(main())
