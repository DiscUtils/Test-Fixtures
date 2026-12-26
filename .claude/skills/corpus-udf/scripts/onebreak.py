"""What must agree on a sound volume, for the check that a break breaks one thing only (breaks.py differs, in the dry run): relations(IMG)
names every agreement that does not hold. One that holds before the break and not after it is recomputed by the design, stands in the
rule's also_breaks, or is the rule."""
import tally_udf as tu

get = tu.get


def relations(img):
    """{name: what does not agree}"""
    d = tu.Disk(str(img))
    try:
        v = tu.Volume(d)
        return found(v) if v.found else {}
    finally:
        d.close()


def found(v):
    bad, seq = {}, v.sequences
    if set(seq) == {"main", "reserve"}:
        a, b = ([(r["name"], bytes(r["data"][16:])) for r in seq[w]["seq"]] for w in ("main", "reserve"))
        if a != b:
            bad["the two sequences"] = f"{[x[0] for x in a]} {[x[0] for x in b]}"
    for m in v.maps:
        if m["kind"] == "sparable" and len({repr(t.get("entries")) for t in m["spare"]}) > 1:
            bad["the sparing tables"] = ""
        if m["kind"] == "metadata" and m.get("file") and m.get("mirror"):
            try:
                if v.content(m["file"]) != v.content(m["mirror"]):
                    bad["metadata file and mirror"] = ""
            except (tu.Unreadable, ValueError) as x:
                bad["metadata file and mirror"] = str(x)
    links, files, dirs, held, named = {}, set(), set(), {}, []
    todo, seen, uid = [], set(), {}
    if v.fsd:
        todo = [("/", *get(v.fsd["data"], "fsd", "root")[1:3])]
    while todo:
        path, b, p = todo.pop()
        if (b, p) in seen:
            continue
        seen.add((b, p))
        try:
            e = v.icb(b, p, hidden=True)
        except (tu.Unreadable, ValueError) as x:
            bad[f"{path}: the entry can be read"] = str(x)
            continue
        if e["name"] not in ("fe", "efe") or e.get("problems") or "form" not in e:
            bad[f"{path}: the entry can be read"] = str(e.get("refused"))
            continue
        g = lambda k: get(e["data"], e["name"], k)  # noqa: B023,E731
        uid[b, p] = g("unique_id")
        total = e["ad_length"] if e["form"] == 3 else sum(x[1] for x in e["extents"])
        if e["form"] == 3 and total != e["size"] or e["form"] != 3 and not e["size"] <= total < e["size"] + v.bs:
            bad[f"{path}: size and descriptors"] = f"{e['size']} and {total}"
        if e["name"] == "efe" and not g("streams")[0] and g("object_size") != e["size"]:
            bad[f"{path}: size and object size"] = f"{e['size']} and {g('object_size')}"
        blocks = 0 if e["form"] == 3 else sum(-(-x[1] // v.bs) for x in e["extents"] if x[0] == 0)
        if g("blocks") != blocks:
            bad[f"{path}: blocks recorded"] = f"{g('blocks')} and {blocks}"
        for t, ln, blk, part in e["extents"]:
            for k in range(min(-(-ln // v.bs), 5000)) if t != 2 else ():
                try:
                    n = v.physical(blk + k, part)
                except tu.Unreadable:
                    bad[f"{path}: extents inside the volume"] = f"block {blk + k} of {part}"
                    break
                if held.setdefault(n, path) != path:
                    bad[f"{path}: blocks of its own"] = f"{n} is of {held[n]}"
        kind = g("icb.file_type")
        (dirs if kind == 4 else files).add((b, p))
        links.setdefault((b, p), [path, 0, None])
        links[b, p][2] = g("links")
        if kind != 4:
            continue
        try:
            fids = v.fids(e)
        except (tu.Unreadable, ValueError) as x:
            bad[f"{path}: the entries can be read"] = str(x)
            continue
        names = [x["name"] for x in fids if not x["chars"] & 12]
        if len(set(names)) != len(names):
            bad[f"{path}: names differ"] = ""
        if sum(bool(x["chars"] & 8) for x in fids) != 1:
            bad[f"{path}: one parent"] = ""
        for x in fids:
            if x["chars"] & 4 or not x["icb"][0]:
                continue
            to = tuple(x["icb"][1:3])
            links.setdefault(to, [path, 0, None])[1] += 1
            if not x["chars"] & 8:
                shown = f"{path.rstrip('/')}/{(tu.file_name(x['name'])[0] or b'?').decode('utf-8', 'replace')}"
                todo.append((shown, *to))
                named.append((shown, to, int.from_bytes(x["icb"][3][2:6], "little")))
    for path, n, said in links.values():
        if said is not None and said != n:
            bad[f"{path}: link count"] = f"{said} and {n}"
    for path, to, use in named:
        if to in uid and uid[to] & 0xFFFFFFFF != use:
            bad[f"{path}: unique id"] = f"{uid[to]} and {use}"
    if not v.lvid:
        return bad
    ld = v.lvid["data"]
    n = get(ld, "lvid", "partitions")
    if n != len(v.maps):
        bad["maps and integrity descriptor"] = f"{len(v.maps)} and {n}"
    for i, m in enumerate(v.maps[:n]):
        if m["kind"] not in ("type1", "sparable") or not m.get("pd"):
            continue
        free, size = (int.from_bytes(ld[80 + 4 * k:84 + 4 * k], "little") for k in (i, n + i))
        if size != m["blocks"]:
            bad["partition's length in the integrity descriptor"] = f"{m['blocks']} and {size}"
        got = bits_of(v, m)
        if not got:
            continue
        bits, count, used = got
        if bits != m["blocks"]:
            bad["partition's length in the bitmap"] = f"{m['blocks']} and {bits}"
        if free not in (count, tu.NONE32):
            bad["free blocks"] = f"{free} and {count}"
        for block, path in held.items():
            if m["kind"] == "type1" and not used(block - m["start"]):
                bad[f"{path}: blocks marked used"] = str(block)
    at = 80 + 8 * n
    if at + 46 <= v.bs and v.fsd:
        said = tuple(int.from_bytes(ld[at + k:at + k + 4], "little") for k in (32, 36))
        if said != (len(files), len(dirs)):
            bad["counts of files and folders"] = f"{said} and {(len(files), len(dirs))}"
    return bad


def bits_of(v, m):
    """(bits, how many say free, block -> used) of the space bitmap, or None"""
    ln, at = get(m["pd"], "pd", "unalloc_bitmap")
    if not ln & 0x3FFFFFFF:
        return None
    try:
        first = v.physical(at, v.maps.index(m))
        d = b"".join(v.block(first + k) for k in range(min(-(-(ln & 0x3FFFFFFF) // v.bs), 4096)))
    except tu.Unreadable:
        return None
    bits = get(d, "sbd", "bits")
    if (bits + 7) // 8 + 24 > len(d):
        return None
    whole = int.from_bytes(d[24:24 + (bits + 7) // 8], "little") & (1 << bits) - 1
    return bits, bin(whole).count("1"), lambda k: not whole >> k & 1 if 0 <= k < bits else True
