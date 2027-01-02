"""The server's listing of a volume against the job that wrote it and against programs that are not Windows.

  compare.py outside READER SOURCE VIEW OUT.json    what READER shows, field by field; only the places of the holes come from the view
        READER: records (IMAGE; our own, for what the others do not show), sleuthkit (IMAGE), libfsntfs (IMAGE; Python with pyfsntfs), mounted (a folder where Linux has the volume mounted)
  compare.py check VIEW [--job JOB LOG]... [--also FILE] [--ignore FILE] OUT.json...      every difference; exit code 1 if one is left
        --ignore: lines "reader<TAB>field<TAB>condition<TAB>why"; a rule covers a difference only where its condition holds (CONDITIONS); what it covers is counted and shown

A field that a reader cannot give is absent from its file and is not compared; the last lines say how many values were compared.
Times are FILETIME counts (100 ns since 1601), so nothing is lost by a program's own form.
"""
import argparse, fnmatch, hashlib, mmap, json, os, re, struct, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "host"))
import jobmodel

import glob
sys.setrecursionlimit(20000)       # the walks call themselves for each folder; a chain of folders may be far deeper than the usual limit
BIN = os.environ.get("NTFS_READERS") or next(iter(sorted(glob.glob("/home/*/ntfs-lab/readers/bin"))), os.path.expanduser("~/ntfs-lab/readers/bin"))
BITS = {"readonly": 1, "hidden": 2, "system": 4, "directory": 16, "archive": 32, "normal": 128, "temporary": 256, "sparse_file": 0x200, "reparse_point": 0x400, "compressed": 0x800,
        "offline": 0x1000, "not_content_indexed": 0x2000, "encrypted": 0x4000, "integrity_stream": 0x8000, "ea": 0x40000, "pinned": 0x80000, "unpinned": 0x100000}
EPOCH = 11644473600


def ticks(s):
    """A time of a view as a FILETIME."""
    if s is None: return None
    if s[0] == "@": a, b = s[1:].split("."); return (int(a) + EPOCH) * 10**7 + int(b) // 100
    m = re.fullmatch(r"(-?\d{4,})-(\d\d)-(\d\d)[T ](\d\d):(\d\d):(\d\d)\.(\d+)(?:Z| .*)?", s); y, mo, d, h, mi, se = map(int, m.groups()[:6])
    a = (14 - mo) // 12; yy, mm = y + 4800 - a, mo + 12 * a - 3
    day = d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045 - 2440588
    return (day * 86400 + h * 3600 + mi * 60 + se + EPOCH) * 10**7 + int(m[7].ljust(9, "0")[:7])


def digest(data, holes):
    """As a view has it: the bytes outside the holes. A hole that is not zero is a difference of its own.
    In pieces, without a copy of the whole: a file may be larger than the memory of the VM that reads it."""
    h, at, m = hashlib.sha256(), 0, memoryview(data)
    def pieces(a, b):
        for i in range(a, min(b, len(m)), 1 << 20): yield bytes(m[i:min(i + (1 << 20), b)])
    for o, n in holes or []:
        for p in pieces(at, o): h.update(p)
        at = o + n
        ends = [(o, o + n)] if n < 1 << 36 else [(o, o + (1 << 24)), (o + n - (1 << 24), o + n)]     # of a hole of terabytes only both ends are looked at
        if any(any(p) for a, b in ends for p in pieces(a, b)): return "a hole at %d is not zero" % o
    if at > len(data): return "ends at %d" % len(data)
    for p in pieces(at, len(data)): h.update(p)
    return h.hexdigest()


def security(b):
    """Control bits, owner, group and both lists of a descriptor, whatever their order in the bytes."""
    if not b: return None
    c = struct.unpack_from("<H", b, 2)[0]; o = struct.unpack_from("<4I", b, 4)
    def acl(x):     # its entries one by one: the size it states may include room behind the last one, which Windows drops
        if not x: return None
        n, at, out = struct.unpack_from("<H", b, x + 4)[0], x + 8, [b[x]]
        for _ in range(n): z = struct.unpack_from("<H", b, at + 2)[0]; out.append(b[at:at + z].hex()); at += z
        return out
    return [c & ~0x8000, *(jobmodel.sid(b, x) if x else None for x in o[:2]), acl(o[2]), acl(o[3])]


# whose content is that behind the reparse point of a filter, and for which tags; every other reader gives the unnamed stream as stored
DECODES = {"libfsntfs": {"wof"}, "ntfs3": {"wof"}, "mounted": {"wof"}}


TAGS = {0xA0000003: "mount_point", 0xA000000C: "symlink", 0x80000017: "wof", 0x80000013: "dedup", 0x8000001B: "app_exec_link", 0xA000001D: "lx_symlink", 0x80000023: "af_unix"}
def tag(t): return TAGS.get(t, "unknown_0x%08x" % t)


# where a known difference may be: (entry of the server, what our reader of the records says of it, what it says of the volume)
CONDITIONS = {
    "own descriptor": lambda a, e, vol: e.get("own_sd"),        # attribute 0x50, no id
    "a folder's index block lies in two runs": lambda a, e, vol: e.get("split"),       # and libfsntfs said that it refuses it: see excused()
    "$SII has blocks": lambda a, e, vol: vol.get("sii_blocks"),
    "junction": lambda a, e, vol: a["tag"] == "mount_point",
    "half a surrogate pair": lambda a, e, vol: a["broken"],
    "junction without a print name": lambda a, e, vol: a["tag"] == "mount_point" and not a["print"],
}


def mangled(p, reader):
    """A path with half a surrogate pair as a reader that writes UTF-8 gives it, or None."""
    if not re.search("[\ud800-\udfff]", p): return None
    return {"ntfs3": re.sub("[\ud800-\udfff]", "", p), "sleuthkit": re.sub("[\ud800-\udfff].?", "^", p)}.get(reader)


def text(s):
    """Two halves that make a pair joined, and a half without its partner as U+FFFD, as in the paths of a view."""
    return s.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")


def through(x, reader):
    """A file as a reader that decodes it has to show it."""
    if reader in ("ntfs3", "mounted") and x["tag"] == "mount_point": x = dict(x, type="symlink")       # Linux has no other word for it
    d = x.get("through")
    if not d or x["tag"] not in DECODES.get(reader, ()): return x
    c = d.get("content") or {}; return dict(x, size=d.get("size"), content=c.get("sha256") or d.get("errors"), holes=dict(x["holes"], **{"": c.get("holes", [])}))


def joined(runs):
    """Runs with neighbours that follow one another made one."""
    out = []
    for a, b, n in runs or []:
        if out and a == out[-1][0] + out[-1][2] and (b == -1 == out[-1][1] or b != -1 != out[-1][1] and b == out[-1][1] + out[-1][2]): out[-1][2] += n
        else: out.append([a, b, n])
    return out


def view(path):
    with open(path, encoding="utf-8") as f: lines = [json.loads(l) for l in f]
    out = {}
    for e in lines[1:]:
        flags = lambda names: sum(BITS.get(n, 0) if not n.startswith("unknown") else int(n[8:], 16) for n in names)
        w = e.get("ntfs:path_raw"); k = bytes.fromhex(w).decode("utf-16-le", "surrogatepass") if w else e["path"]
        if k in out: sys.exit("two lines of the view have the path " + ascii(k))
        x = {"type": e["type"], "nlink": e["nlink"], "object": e["object"], "attributes": flags(e["ntfs:attributes"]), "target": e["target"], "short": e["ntfs:short_name"],
             "streams": {n: [s["size"], s["content"] and s["content"]["sha256"]] for n, s in e["ntfs:streams"].items()}, "holes": {"": (e["content"] or {}).get("holes", [])},
             "eas": {n.upper(): v["sha256"] for n, v in e["xattrs"].items()}, "sd": security(bytes.fromhex(e.get("ntfs:security_descriptor") or "")), "errors": e.get("errors")}
        x["holes"].update({n: (s["content"] or {}).get("holes", []) for n, s in e["ntfs:streams"].items()})
        if e["type"] == "file": x["size"], x["content"] = e["size"], e["content"] and e["content"]["sha256"]
        for t in ("btime", "mtime", "ctime", "atime"): x[t] = ticks(e[t])
        i = e["ntfs:index"]
        if i: x["index"] = {"size": i["size"], "attributes": flags(i["attributes"]), **{t: ticks(i[t]) for t in ("btime", "mtime", "ctime", "atime")}}
        x["object_id"] = e.get("ntfs:object_id"); x["tag"] = (e.get("ntfs:reparse") or {}).get("tag"); x["reparse"] = (e.get("ntfs:reparse") or {}).get("data")
        x["broken"] = bool(w); x["compression"] = e.get("ntfs:compression"); x["ea_facts"] = {n.upper(): [y["bytes"], y["ntfs:need_ea"]] for n, y in e["xattrs"].items()}
        x["stream_places"] = {n: [y["allocated"], joined(y["runs"])] for n, y in e["ntfs:streams"].items()}
        if i: x["index"]["ea_size or tag"] = i.get("reparse_tag", i.get("ea_size"))
        x["print"] = (e.get("ntfs:reparse") or {}).get("print_name")
        x["allocated"], x["valid"], x["links"], x["case"], x["usn"] = e["ntfs:allocated"], e.get("ntfs:valid_length"), e.get("ntfs:links"), e.get("ntfs:case_sensitive"), e.get("ntfs:usn"); x["runs"] = joined(e.get("ntfs:runs"))
        if i: x["index"]["allocated"] = i["allocated"]
        x["through"] = e.get("ntfs:content_through_reparse")
        out[k] = x
    short = {text(k) for k, x in out.items() if x["short"]}
    for x in out.values():      # a short name is a name of its own in the record
        x["stored_links"] = x["nlink"] and x["nlink"] + sum(1 for l in x["links"] or [] if l in short)
    return lines[0]["volume"], out


# ---- the readers ----

def windows_flags(x):
    """The flags as stored: a folder has bit 28 (29 for a folder of an index of another kind) in $FILE_NAME, and Windows shows 0x10 for it.
    A file with extended attributes has 0x40000 there, which Windows does not show."""
    return x & 0xCFFBFFFF | (16 if x & 0x10000000 else 0)


def system(record, path): return record < 16 and record != 5 or path.startswith("/$Extend") or path.startswith("/$OrphanFiles")


def sleuthkit(image, v):
    env = dict(os.environ, TZ="UTC", LC_ALL="C.UTF-8"); out = {}
    def run(tool, *a): return subprocess.run([os.path.join(BIN, tool), "-f", "ntfs", *a], capture_output=True, env=env, timeout=120)
    seen, listed = {}, [("/", 5, "144-1")]
    r = run("fls", "-r", "-p", "-u", image)
    if r.returncode: return {"error": r.stderr.decode("utf-8", "replace").strip()}
    for l in r.stdout.decode("utf-8", "surrogateescape").split("\n"):
        m = re.match(r"\S+ (\d+)(?:-(\d+-\d+))?:\t(.*)", l)        # no attribute id: an entry whose attributes it cannot load
        if m: listed.append(("/" + m[3], int(m[1]), m[2] or ""))
    for path, n, attr in listed:
        if system(n, path): continue
        if n not in seen:
            q = run("istat", image, str(n)); s = q.stdout.decode("utf-8", "surrogateescape"); e = {"streams": {}}
            said = " ".join(q.stderr.decode("utf-8", "replace").split())[:200]
            if not (re.search(r"Links: \d+", s) and re.search(r"Entry: \d+\s+Sequence: \d+", s)):
                seen[n] = {"error": "istat: " + (said or "no record")}; out[path] = dict(seen[n]); continue
            if said: e["said"] = "istat: " + said
            info = s.split("$FILE_NAME Attribute")[0]
            for k, w in (("btime", "Created"), ("mtime", "File Modified"), ("ctime", "MFT Modified"), ("atime", "Accessed")):
                m = re.search(w + r":\s+(\S+ \S+) \(UTC\)", info); e[k] = ticks(m[1]) if m and m[1][:4] != "0000" else None     # zeros: a time it cannot show, before 1970 or after 2106
            e["stored_links"] = int(re.search(r"Links: (\d+)", s)[1]); e["type"] = "dir" if re.search(r"^Allocated Directory", s, re.M) else "file"
            e["object"] = int(re.search(r"Entry: \d+\s+Sequence: (\d+)", s)[1]) << 48 | n
            for i, name, size in re.findall(r"Type: \$DATA \(128-(\d+)\)\s+Name: (.*?)\s+(?:Non-)?Resident.*?\s+size: (\d+)", s):
                e["streams"]["" if name == "N/A" else name] = (i, int(size))
            if "Reparse Point" in info:     # a link is a file or a folder to it, and nothing more
                del e["type"]
                if e["streams"].get("", (0, 0))[1] == 0: e["streams"].pop("", None)
            seen[n] = e
        e = seen[n]; stream = None
        if "streams" not in e: out[path] = dict(e); continue
        if attr.startswith("128"):      # a named stream is listed as "file:stream"
            stream = next((k for k, (i, _) in e["streams"].items() if attr == "128-" + i), None)
            if stream: path = path[:-len(stream) - 1]
            if path.endswith("/."): path = path[:-2] or "/"        # of a folder: "folder/.:stream"
        if path in out: continue
        x = {k: e[k] for k in ("btime", "mtime", "ctime", "atime", "stored_links", "type", "object") if e.get(k) is not None}; x["streams"] = {}
        if not attr and "said" in e: x["error"] = e["said"]
        holes = v.get(path, {}).get("holes", {})
        for name, (i, size) in e["streams"].items():
            d = run("icat", image, "%d-128-%s" % (n, i)); h = digest(d.stdout, holes.get(name)) if d.returncode == 0 else "error"
            if name: x["streams"][name] = [size, h]
            else: x["size"], x["content"] = size, h
        out[path] = x
    return out


def volume(image):
    """What fsstat says of the volume, by the names of a view."""
    s = subprocess.run([os.path.join(BIN, "fsstat"), "-f", "ntfs", image], capture_output=True, env=dict(os.environ, LC_ALL="C.UTF-8")).stdout.decode("utf-8", "replace"); out = {}
    for k, w, f in (("uuid", r"Volume Serial Number: (\S+)", str.lower), ("label", r"Volume Name: (.*)", str), ("sector_size", r"Sector Size: (\d+)", int), ("ntfs:cluster_size", r"Cluster Size: (\d+)", int), ("ntfs:mft_cluster", r"First Cluster of MFT: (\d+)", int),
                    ("ntfs:mft_mirror_cluster", r"First Cluster of MFT Mirror: (\d+)", int), ("ntfs:record_size", r"Size of MFT Entries: (\d+)", int)):
        m = re.search(w, s); out[k] = f(m[1]) if m else None
    return out


def libfsntfs(image, v):
    import pyfsntfs
    vol = pyfsntfs.volume(); vol.open(image); out = {}; shut = {}
    def content(o, holes):
        o.seek(0); b = bytearray()
        try:
            while len(b) < o.get_size():
                p = o.read(min(1 << 20, o.get_size() - len(b)))
                if not p: return "ends at %d" % len(b)
                b += p
        except OSError as e: return "error: " + str(e).split(".")[0][:90]
        return digest(b, holes)
    def walk(e, path, names):
        n = e.get_file_reference() & 0xFFFFFFFFFFFF
        try: flags = e.get_file_attribute_flags()      # none without a STANDARD_INFORMATION
        except OSError: flags = None
        if system(n, path): return
        h = v.get(path, {}).get("holes", {}); folder = e.has_directory_entries_index()
        x = {"object": e.get_file_reference(), "nlink": None, "btime": e.get_creation_time_as_integer(), "mtime": e.get_modification_time_as_integer(), "ctime": e.get_entry_modification_time_as_integer(),
             "atime": e.get_access_time_as_integer(), "streams": {}, "attributes": None if flags is None else windows_flags(flags) | 16 * folder}
        try: fn = [a for a in e.attributes if a.attribute_type == 0x30]
        except OSError: fn = []      # an attribute that it cannot load: it still gives the rest
        x["nlink"] = sum(1 for a in fn if a.name_space != 2) if fn and hasattr(fn[0], "name_space") else None
        try: x["sd"] = security(e.get_security_descriptor_data() or b"")
        except OSError as z: x["refused"] = {"security descriptor": str(z).split(": ", 1)[-1]}
        for s in e.alternate_data_streams: x["streams"][s.get_name()] = [s.get_size(), content(s, h.get(s.get_name()))]
        t = e.get_symbolic_link_target(); x["type"] = "dir" if folder else "file"
        if t:       # it does not say whether the text is that of a symbolic link or of a junction
            x["target"] = t; del x["type"]
        if not folder and not t and e.has_default_data_stream(): x["size"], x["content"] = e.get_size(), content(e, h.get(""))
        if e.has_i30_entry():
            x["index"] = {"attributes": windows_flags(e.get_i30_file_attribute_flags()), "btime": e.get_i30_creation_time_as_integer(), "mtime": e.get_i30_modification_time_as_integer(),
                          "ctime": e.get_i30_entry_modification_time_as_integer(), "atime": e.get_i30_access_time_as_integer()}
        out[path] = {k: y for k, y in x.items() if y is not None}
        if folder and not (flags or 0) & 0x400:
            for i in range(e.number_of_sub_file_entries):
                try: c = e.get_sub_file_entry(i)
                except OSError as z: print("note  libfsntfs refuses entry %d of %s: %s" % (i, ascii(path), str(z)[-200:])); shut[path] = shut.get(path, 0) + 1; continue       # what is missing is a difference
                q = path.rstrip("/") + "/" + c.get_name()
                try: walk(c, q, names)
                except OSError as z: out[q] = {"error": str(z).split(": ", 1)[-1][:200]}     # one object it cannot give does not end the listing
    walk(vol.get_root_directory(), "/", None); out[""] = {"shut": shut}; return out


def excused(v, other, shut, ours):
    """What lies in a folder that the reader said it refuses: only if as many entries of the parent are missing as it refused, and each has a split index block. {path: what the records say of that folder}"""
    up = lambda p: p.rpartition("/")[0] or "/"
    top = [p for p in v if p != "/" and p not in other and up(p) in other]; out = {}
    for parent, n in shut.items():
        gone = [p for p in top if up(p) == parent]
        if len(gone) == n and all(ours.get(p, {}).get("split") for p in gone): out.update({q: ours[p] for p in gone for q in v if q == p or q.startswith(p + "/")})
    return out


def records(image, v):
    """Not an outside reader: this repository's own rawntfs.py, for the fields that no outside reader shows. Values as they are stored."""
    import rawntfs
    U = struct.unpack_from; vol = rawntfs.Volume(image); out = {}; index = {}; shorts = {}
    def entries(b, at, parent):
        while at + 16 <= len(b):
            ref, l, k, fl = U("<QHHH", b, at)
            if l < 16: break
            if k: d = b[at + 16:at + 16 + k]; index[parent, d[65], d[66:66 + 2 * d[64]].decode("utf-16-le", "surrogatepass")] = (ref, d)
            if fl & 2: break
            at += l
    for n in vol.files:
        root = vol.attrs(n, 0x90, "$I30")
        if not root: continue
        entries(root[0].data, 16 + U("<I", root[0].data, 16)[0], n); parts = vol.attrs(n, 0xA0, "$I30"); used = b"".join(a.data for a in vol.attrs(n, 0xB0, "$I30"))  if parts and not vol.attrs(n, 0xB0, "$I30")[0].nonresident else None
        if not parts: continue
        if used is None: used = vol.content(vol.attrs(n, 0xB0, "$I30"))
        b = vol.content(parts); z = U("<I", root[0].data, 8)[0]     # a folder of NT 4.0's convert has its own block size
        for i in range(len(b) // z):
            if used[i // 8] >> i % 8 & 1: k = bytearray(b[i * z:(i + 1) * z]); assert vol.unfix(k), "index block"; entries(k, 24 + U("<I", k, 24)[0], n)
    sds, own = {}, {}; secure = vol.attrs(9, 0x80, "$SDS") if 9 in vol.files else []; b = vol.content(secure) if secure else b""
    for at in range(0, len(b) - 20, 16):
        _, i, o, z = U("<IIQI", b, at)
        if o == at and z > 20 and not at // 0x40000 & 1: sds[i] = b[at + 20:at + z]
    def holes(parts):       # places without clusters; in a compressed sparse stream a whole unit without any. Of one that is not sparse Windows says that all of it is there
        f = parts[0]
        if not f.nonresident or not f.flags & 0x8000: return []
        out, at = [], 0; unit = (1 << f.unit) * vol.cluster if f.flags & 0xFF else vol.cluster
        for a in parts:
            for c, lcn in a.runs:
                z = c * vol.cluster
                if lcn is None:
                    lo, hi = -(-at // unit) * unit, (at + z) // unit * unit
                    if hi > lo and lo < f.size:
                        if out and out[-1][0] + out[-1][1] == lo: out[-1][1] += hi - lo
                        else: out.append([lo, hi - lo])
                at += z
        return [[o, min(z, f.size - o)] for o, z in out]
    def places(parts):
        f = parts[0]
        if not f.nonresident: return None
        at, l = 0, []
        for a in parts:
            for c, lcn in a.runs: l.append([at, -1 if lcn is None else lcn, c]); at += c
        return [U("<Q", f.raw, 64)[0] if f.flags & 0x8001 else f.alloc, joined(l)]
    def split(n):       # an index block of the folder whose clusters do not follow one another
        at, l = 0, []
        for c, lcn in (r for a in vol.attrs(n, 0xA0, "$I30") for r in a.runs): l.append([at, lcn, c]); at += c
        at, l = 0, joined(l)
        for _, _, c in l[:-1]:
            at += c
            if at * vol.cluster % (U("<I", vol.attrs(n, 0x90, "$I30")[0].data, 8)[0] or vol.index): return True
        return False
    where = lambda p, x: "/" + ("" if p == 5 else vol.paths[p][0] + "/") + x
    for n, l in vol.links.items():
        dos = [(p, x) for p, ns, x in l if ns == 2]
        for p, ns, x in l:
            path = where(p, x) if n != 5 else "/"
            if ns == 2 or system(n, path) or n < 16 and n != 5: continue
            si = vol.attrs(n, 0x10)[0].data; at = vol.files[n]; r = vol.recs[n]; e = {"object": r.seq << 48 | n, "nlink": len([1 for _, k, _ in l if k != 2]), "stored_links": r.links, "type": "dir" if r.folder else "file"}
            e.update(zip(("btime", "mtime", "ctime", "atime"), U("<4Q", si))); e["usn"] = U("<Q", si, 64)[0] if len(si) >= 72 else 0
            if r.folder: e["case"] = U("<I", si, 40)[0] == 1
            e["short"] = next((y for q, y in dos if q == p and ns == 1), None)
            e["links"] = sorted(text("/" + y) for y in vol.paths[n]) if n != 5 else None
            if e["links"] is None: del e["links"]
            o = [a.data for a in at if a.type == 0x40]; e["object_id"] = o[0].ljust(64, b"\0").hex() if o else None
            e["split"] = r.folder and split(n)
            o = vol.attrs(n, 0x50); e["own_sd"] = bool(o); e["sd"] = security(vol.content(o) if o else sds.get(U("<I", si, 52)[0] if len(si) >= 72 else None, b""))
            q = vol.attrs(n, 0xE0); d = vol.content(q) if q else b""; g = 0; e["ea_facts"], e["eas"] = {}, {}
            while g + 8 <= len(d):
                nx, fl, nl, vl = U("<IBBH", d, g); name = d[g + 8:g + 8 + nl].decode("latin-1").upper(); e["ea_facts"][name] = [vl, bool(fl & 0x80)]; e["eas"][name] = hashlib.sha256(d[g + 9 + nl:g + 9 + nl + vl]).hexdigest()
                if not nx: break
                g += nx
            q = vol.attrs(n, 0xC0); d = vol.content(q) if q else None; e["reparse"] = d[8:8 + U("<H", d, 4)[0] + 16 * (not d[3] & 0x80)].hex() if d else None; e["tag"] = tag(U("<I", d)[0]) if d else None
            if e["tag"] in ("mount_point", "symlink"):
                o = 16 if e["tag"] == "mount_point" else 20; so, sn, po, pn = U("<4H", d, 8); e["target"], e["print"] = (text(d[o + i:o + i + z].decode("utf-16-le", "surrogatepass")) for i, z in ((so, sn), (po, pn)))
            names = sorted({a.name for a in at if a.type == 0x80 and a.name}); e["hole_places"] = {}; e["stream_places"] = {}
            for y in names: g = vol.attrs(n, 0x80, y); e["hole_places"][y] = holes(g); e["stream_places"][y] = places(g)
            if e["reparse"] is not None and d[2] == 0 and d[3] & 0x20 and U("<I", d)[0] == 0xA000000C: e["type"] = "symlink"
            data = vol.attrs(n, 0x80, "")
            if data and not r.folder: e["hole_places"][""] = holes(data); e["compression"] = "lznt1" if data[0].flags & 0xFF else "none"
            if data and data[0].nonresident:
                f = data[0]; e["allocated"] = U("<Q", f.raw, 64)[0] if f.flags & 0x8001 else f.alloc; e["valid"] = f.valid; e["size"] = f.size; at0, runs = 0, []
                for a in data:
                    for c, lcn in a.runs: runs.append([at0, -1 if lcn is None else lcn, c]); at0 += c
                e["runs"] = joined(runs)
            elif data: e["size"] = e["valid"] = data[0].size; e["allocated"] = -(-data[0].size // 8) * 8; e["runs"] = []      # Windows rounds what lies in the record up to 8
            # the size of the extended attributes is stored packed, in 16 bits; Windows gives 4 more
            if (p, ns, x) in index and n != 5:
                ref, d = index[p, ns, x]; t = U("<4Q2QI", d, 8); e["index"] = {**dict(zip(("btime", "mtime", "ctime", "atime", "allocated", "size"), t)), "attributes": windows_flags(t[6]), "ea_size or tag": tag(U("<I", d, 60)[0]) if t[6] & 0x400 else (U("<H", d, 60)[0] or -4) + 4}
                if ref != e["object"]: e["error"] = "its index entry leads to %x" % ref
            elif n != 5: e["error"] = "no index entry"
            if e["type"] == "symlink": e.pop("size", None)
            out[path] = e
    bits = vol.content(vol.attrs(6, 0x80, "")); total = vol.sectors * vol.sector // vol.cluster
    out[""] = {"label": vol.label, "ntfs:version": vol.version, "ntfs:dirty": bool(vol.flags & 1), "ntfs:clusters": total, "ntfs:free_clusters": sum(1 for c in range(total) if not bits[c // 8] >> c % 8 & 1), "bytes": vol.sectors * vol.sector,
               "sector_size": vol.sector, "ntfs:cluster_size": vol.cluster, "ntfs:record_size": vol.record, "ntfs:mft_cluster": vol.mft, "ntfs:mft_mirror_cluster": vol.mirror, "uuid": "%016x" % U("<Q", vol.boot, 72)[0],
               "ntfs:mft_valid_length": vol.attrs(0, 0x80, "")[0].valid, "sii_blocks": bool(secure and vol.attrs(9, 0xA0, "$SII"))}
    return out


def mounted(top, v):
    import ctypes
    out, libc, buf = {}, ctypes.CDLL(None, use_errno=True), ctypes.create_string_buffer(65536)
    def attribute(p, n):        # with a large buffer at once: ntfs3 answers a small one with ENODATA, and Python then stops asking
        r = libc.lgetxattr(os.fsencode(p), n.encode(), buf, 65536)
        if r < 0: raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()))
        return buf.raw[:r]
    def walk(p, path):
        s = os.lstat(p); x = {"nlink": s.st_nlink, "mtime": s.st_mtime_ns // 100 + EPOCH * 10**7, "ctime": s.st_ctime_ns // 100 + EPOCH * 10**7, "atime": s.st_atime_ns // 100 + EPOCH * 10**7,
                              "record": s.st_ino, "type": {0o040000: "dir", 0o120000: "symlink"}.get(s.st_mode & 0o170000, "file"), "size": s.st_size}
        r = subprocess.run(["stat", "-c", "%w", p], capture_output=True, text=True, env=dict(os.environ, TZ="UTC")).stdout.strip()
        if r and r != "-": x["btime"] = ticks(r)
        if x["type"] == "symlink": 
            del x["size"]
            try: x["link"] = os.readlink(p)
            except OSError as e: x["refused"] = {"readlink": e.strerror}
        else:
            for n, k in (("system.ntfs_attrib", "attributes"), ("system.ntfs_security", "sd")):
                try: b = attribute(p, n); x[k] = windows_flags(struct.unpack("<I", b)[0]) if k == "attributes" else security(b)
                except OSError as e: x.setdefault("refused", {})[n] = e.strerror
            try: x["eas"] = {n[5:].upper() if n.startswith("user.") else n: hashlib.sha256(os.getxattr(p, n)).hexdigest() for n in os.listxattr(p) if not n.startswith("system.")}
            except OSError as e: x.setdefault("refused", {})["listxattr"] = e.strerror
        if x["type"] == "file":
            try:
                with open(p, "rb") as f:
                    if s.st_size < 1 << 36:
                        while f.read(1 << 20): pass          # a read error is this file's answer; in the mapping it would end the reader by a signal; of a file of terabytes only what the view has is read
                with open(p, "rb") as f: x["content"] = digest(mmap.mmap(f.fileno(), 0, prot=mmap.PROT_READ) if s.st_size else b"", v.get(path, {}).get("holes", {}).get(""))
            except OSError as e: x["content"] = "error: " + e.strerror
        if x["type"] == "dir":
            del x["size"]
            try: names = os.listdir(p)
            except OSError as e: names, x["content"] = [], "error: " + e.strerror
            for n in names:
                q = path.rstrip("/") + "/" + n
                try: walk(p + "/" + n, q)
                except OSError as e: out[q] = {"error": e.strerror}
        out[path] = x
    walk(top, "/"); return {k: x for k, x in out.items() if not system(x.get("record", 99), k)}


def job(jobs):
    """What the job wrote, with the content whole; compare() hashes it at the view's holes."""
    logs = [(p, open(l, encoding="latin-1", newline="").read()) for p, l in jobs]; m, out = jobmodel.load(*logs[-1], logs[:-1]), {}
    for p, n in m.files.items():
        k = n.know; x = {"type": "dir" if n.folder else "file", "raw": n.streams}
        if not n.folder: x["nlink"] = n.links
        if "times" in k: x["btime"], x["atime"], x["mtime"] = k["times"]
        if "attributes" in k: x["bits"] = k["attributes"]
        if "reparse" in k: x["target"] = "\\??\\" + k["target"]
        if "objid" in k: x["object_id"] = k["objid"].lower()
        if "ea" in k: x["eas"] = {k["ea"][0].upper(): hashlib.sha256(bytes.fromhex(k["ea"][1])).hexdigest()}
        if "owner" in k: x["owner"] = k["owner"]
        if "aces" in k: x["aces"] = k["aces"]
        for w, b in (("compressed", 0x800), ("sparse", 0x200)):
            if w in k: x["has"] = x.get("has", 0) | b
        out["/" + p.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "surrogatepass")] = x
    return out, m.skipped


# ---- the comparison ----

def compare(v, name, other):
    """(field, path, the server's value, the other's), and how many values were compared"""
    diff, count = [], 0
    def same(f, p, a, b):
        nonlocal count; count += 1
        if a != b: diff.append((f, p, a, b))
    svi = "/System Volume Information"; ordinary = {p for p in v if p != svi and not p.startswith(svi + "/")}
    for p in sorted(ordinary):     # two names may be given alike: the same one takes it in every run
        m = mangled(p, name)
        if m and m in other and p not in other and m not in v: other[p] = other.pop(m); print("note  %s gives %s the name %s" % (name, ascii(p), ascii(m)))
    for p in sorted(ordinary - set(other)):
        if not (name == "job" and p == "/"): diff.append(("missing", p, "there", None))
    for p in sorted(set(other) - set(v)): diff.append(("extra", p, None, "there"))
    for p in sorted(set(other) & ordinary):
        a, b = through(v[p], name), other[p]
        if "error" in b: diff.append(("error: " + b["error"], p, None, b["error"])); continue
        if "raw" in b:
            for s, data in b.pop("raw").items():
                h = digest(data, a["holes"].get(s))
                if s: same("stream " + s, p, a["streams"].get(s), [len(data), h])
                else: same("size", p, a.get("size"), len(data)); same("content", p, a.get("content"), h)
        for f, y in b.items():
            if f == "streams":
                for s in sorted(set(a["streams"]) | set(y)): same("stream " + s, p, a["streams"].get(s), y.get(s))
            elif f == "index":
                for k, z in y.items():
                    if a.get("index"): same("index " + k, p, a["index"][k], z)
            elif f == "bits": same("attributes", p, a["attributes"] & 7, y)
            elif f == "has": same("attributes", p, a["attributes"] & y, y)
            elif f == "object_id" and y and len(y) == 32: same(f, p, a[f] and a[f][:32], y)
            elif f == "owner": same("owner", p, a["sd"][1:3], y)
            elif f == "aces": same("aces", p, len(a["sd"][4]) - 1 if a["sd"][4] else None, y)
            elif f == "record": same("record", p, a["object"] & 0xFFFFFFFFFFFF, y)
            elif f in ("own_sd", "split"): pass
            elif f == "hole_places":
                for s, z in y.items(): same("holes " + s, p, a["holes"].get(s), z)
            elif f == "stream_places":
                for s, z in y.items():
                    if z: same("places of stream " + s, p, a["stream_places"].get(s), z)
            elif f == "refused":
                for k, e in y.items(): diff.append(("refused %s: %s" % (k, e), p, None, e))
            elif f == "link": same("link text", p, (a["print"] or "").replace("\\", "/"), y)
            else: same(f, p, a.get(f), y)
    return diff, count


def main():
    if sys.argv[1] == "outside":
        reader, source, v, out = sys.argv[2:6]; r = {"sleuthkit": sleuthkit, "libfsntfs": libfsntfs, "mounted": mounted, "records": records}[reader](source, {k: through(x, reader) for k, x in view(v)[1].items()})
        facts = r.pop("", {}) if reader in ("records", "libfsntfs") else volume(source) if reader == "sleuthkit" else {}
        json.dump({"reader": reader if reader != "mounted" else "ntfs3", "entries": r, "volume": facts}, open(out, "w", encoding="utf-8", errors="surrogatepass"), indent=0); print(reader, len(r), "entries"); return 0
    p = argparse.ArgumentParser(); p.add_argument("command"); p.add_argument("view"); p.add_argument("--job", nargs=2, action="append", help="several: they ran one after the other"); p.add_argument("--also", help="JSON: what else is expected beside the job"); p.add_argument("--ignore"); p.add_argument("--all", action="store_true"); p.add_argument("others", nargs="*")
    o = p.parse_intermixed_args(); vol, v = view(o.view); left = 0; sets = []; ours, facts = {}, {}
    shut = {}; known = [l.rstrip("\n").split("\t") for l in open(o.ignore, encoding="utf-8") if l.strip() and l[0] != "#"] if o.ignore else []
    if o.job:
        j, skipped = job(o.job); j.update(json.load(open(o.also, encoding="utf-8-sig")) if o.also else {}); sets.append(("job", j))
        for s in skipped: print("note  step %d did not succeed and is left out: %s" % s)
        for q, a in v.items():      # a stream that no step made
            if q in j and "raw" in j[q] and set(a["streams"]) - set(j[q]["raw"]): left += 1; print("DIFF  job     streams", q, sorted(set(a["streams"]) - set(j[q]["raw"])))
    for f in o.others:
        d = json.load(open(f, encoding="utf-8"))
        if "failed" in d: left += 1; print("DIFF  %-9s unread: %s" % (d["reader"], d["failed"])); continue
        sets.append((d["reader"], d["entries"]))
        shut[d["reader"]] = d.get("volume", {}).pop("shut", {})
        if d["reader"] == "records": ours, facts = d["entries"], dict(d["volume"]); d["volume"].pop("sii_blocks")
        for k in ("ntfs:version", "ntfs:free_clusters", "ntfs:mft_valid_length", "ntfs:dirty") if o.view.endswith("-child.view.jsonl") else ():
            x = d.get("volume", {}).pop(k, None)        # the readers have the image, the server a mounted child of it: the mount may change these
            if x is not None and vol.get(k) != x: print("note  the mount changed %s: %s to %s" % (k, x, vol.get(k)))
        left += sum(1 for k, x in d.get("volume", {}).items() if vol.get(k) != x and not print("DIFF  %-9s volume %s: server %s, %s" % (d["reader"], k, vol.get(k), x)))
    refused = [(q, a["errors"]) for q, a in v.items() if a["errors"]] + [(q, a["through"]["errors"]) for q, a in v.items() if a["through"] and a["through"].get("errors")] + [("the volume", vol["errors"])] * bool(vol.get("errors"))
    if refused: print("note  the server refused something of %d objects" % len(refused))
    for q, e in refused if o.all else refused[:20]: print("note  the server refused", q, e)
    for name, other in sets:
        diff, count = compare(v, name, other); why = {}; behind = excused(v, other, shut.get(name, {}), ours)
        for f, q, a, b in diff:
            k = next((k for k in known if fnmatch.fnmatch(name, k[0]) and fnmatch.fnmatch(f, k[1]) and q in v and CONDITIONS[k[2]](v[q], behind.get(q, {}) if f == "missing" else ours.get(q, {}), facts)), None)
            if k: why.setdefault((k[1], k[3]), []).append(q); continue
            left += 1
            if left <= 60 or o.all: print("DIFF  %-9s %-14s %s: server %s, %s %s" % (name, f, ascii(q), str(a)[:90], name, str(b)[:90]))
        for (f, w), q in why.items(): print("known %-9s %-14s %d times (%s): %s" % (name, f, len(q), ascii(q[0]), w))
        print("%s: %d values in %d entries compared, %d differ, %d of them explained" % (name, count, len(other), len(diff), sum(map(len, why.values()))))
    print("RESULT", "%d differences left" % left if left else "no difference left", "against", ", ".join(n + (" (only %d of %d entries)" % (len(x), len(v)) if shut.get(n) else "") for n, x in sets) or "NOTHING"); return bool(left) or not sets


if __name__ == "__main__": sys.exit(main())
