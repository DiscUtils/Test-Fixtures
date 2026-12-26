"""The checks of lvm2 on a group's metadata text, one per rule of catalog/lvm (`SEG-001` of LVM-INV-SEG-001).

    faults(vgnode, root)     [(rule, why)] of an lvmdisk.Text's volume group section
    (`PV-019+`: the second half of a rule, which lvm2 looks at in another place)
    GROUP                    the rules that lvm2 looks at after it has chosen a text: it then refuses the group. With any other fault it can't use
                             the text at all and takes another area's (lvm2:lib/metadata/metadata.c:4643 _vg_read), older or not
    LATE                     the rules that keep only the volume from starting; the reason then begins with its name and a colon

Sources: lvm2 2.03.44 lib/format_text/import_vsn1.c, lib/metadata/merge.c check_lv_segments, lib/metadata/metadata.c vg_validate, and each segment
type's text_import. lvmcheck.py uses it. Python 3.9+, standard library only."""
import re

import lvmdisk as ld

U32 = 0xFFFFFFFF
FLAGS = set("""ACTIVATION_SKIP ALLOCATABLE CACHE_USES_CACHEVOL CACHE_VOL CLUSTERED CROP_METADATA ERROR_WHEN_FULL EXPORTED FIXED_MINOR LOCKED
METADATA_FORMAT MISSING NOAUTOACTIVATE NOTSYNCED PVMOVE READ REBUILD REMOVE_AFTER_RESHAPE RESHAPE RESHAPE_DATA_OFFSET RESHAPE_DELTA_DISKS_MINUS
RESHAPE_DELTA_DISKS_PLUS RESIZEABLE SHARED VDOFORMAT VISIBLE WRITE WRITEMOSTLY WRITE_LOCKED PARTIAL""".split())      # lib/format_text/flags.c
TYPES = {"striped", "linear", "mirror", "zero", "error", "snapshot", "thin", "thin-pool", "cache", "cache-pool", "writecache", "integrity", "vdo", "vdo-pool", *ld.RAID_TYPES}
RESHAPES = {"RESHAPE", "RESHAPE_DELTA_DISKS_PLUS", "RESHAPE_DELTA_DISKS_MINUS"}
ONE_SEGMENT = {"cache", "cache-pool", "integrity", "thin-pool", "thin", "vdo-pool", "vdo", *ld.RAID_TYPES}
GROUP = set("""PV-019 VG-009 PV-011 MIRROR-001 MIRROR-002 MIRROR-033 MIRROR-034 SEG-004 SEG-032 SEG-033 SEG-040 SEG-041 SEG-042 SEG-045 SEG-046 SEG-047
SEG-048+ SEG-049 SEG-050 SEG-051 SEG-053 SEG-054 SEG-057 SEG-058+ SEG-059 SEG-061+ CACHE-051 CACHE-074 THIN-037+ THIN-121 VDO-155""".split())
LATE = set("LV-019 SEG-013 SEG-020 SEG-052+ SEG-081 RAID-029 RAID-060 INTEG-027 INTEG-028 INTEG-045 INTEG-047 INTEG-048 CACHE-053 CACHE-072 SNAP-038 WCACHE-011".split())


def kind(n, key):
    c = n.get(key)
    return None if c is None else "section" if c.children is not None else c.kind


def integer(n, key):
    return kind(n, key) == "int"


def string(n, key):
    return kind(n, key) == "str"


def uuid(n):
    v = n.val("id")
    return isinstance(v, str) and len(v.replace("-", "")) == 32 and all(c in ld.NAMECHARS for c in v.replace("-", "")) and v[:1] != "-"


def power(n):
    return isinstance(n, int) and n > 0 and not n & n - 1


def entries(n, key):
    v = n.val(key)
    return v if isinstance(v, list) else [] if v is None else [v]


class Group:
    def __init__(self, v):
        self.v = v
        self.pvs = v.get("physical_volumes")
        lvs = v.get("logical_volumes")
        self.lvs = lvs.sections() if lvs else []
        self.by_name = {n.key: n for n in self.lvs}
        self.pv_names = {p.key for p in self.pvs.children or []} if self.pvs else set()
        self.segs = {n.key: n.sections() for n in self.lvs}      # of two volumes with one name the later
        self.used = {}      # {LV: [(user, segment, role)]}
        for lv in self.lvs:
            for s in lv.sections():
                a, metas = ld.areas(s)
                for name, _ in a:
                    self.used.setdefault(name, []).append((lv.key, s, "area"))
                for name in metas:
                    self.used.setdefault(name, []).append((lv.key, s, "rmeta"))
                for k in ld.REF_KEYS:
                    if string(s, k):
                        self.used.setdefault(s.val(k), []).append((lv.key, s, k))

    def types(self, name):
        return {ld.seg_type(s)[0] for s in self.segs.get(name, [])}

    def extents(self, name):
        return sum(s.val("extent_count", 0) & U32 for s in self.segs[name])


def of_root(root, v):
    yield "TEXT-007", root.val("contents") != "Text Format Volume Group", "contents"
    yield "TEXT-008", root.val("version") != 1, "version"
    yield "TEXT-016", next((c for c in root.children if c.children is not None), None) is not v, "another section stands before the group's"


def of_vg(g):
    v = g.v
    yield "VG-001", not integer(v, "extent_size"), "no extent_size"
    yield "VG-009", integer(v, "extent_size") and not v.val("extent_size") & U32, "extent_size 0"
    yield "VG-002", not integer(v, "seqno"), "no seqno"
    yield "TEXT-012" if isinstance(v.val("id"), str) and len(v.val("id").replace("-", "")) > 32 else "VG-006", not uuid(v), "the group's id"
    yield "VG-010", not integer(v, "max_lv") or not integer(v, "max_pv"), "max_lv or max_pv"
    yield "LV-004", g.pvs is None, "no physical_volumes"
    for n in [v, *(g.pvs.sections() if g.pvs else []), *g.lvs]:
        if n.children:
            yield "TEXT-009", kind(n, "status") != "array" and kind(n, "status") != "str", f"{n.key} has no status"
        status, compat = entries(n, "status"), entries(n, "flags")
        yield "TEXT-010", any(not isinstance(x, str) for x in status + compat), f"{n.key}: a flag is no string"
        # lvm2 ignores an unknown name in `flags`, but not behind an LV's CACHE_VOL (lvm2:lib/format_text/flags.c read_flags)
        strict = status + (compat[compat.index("CACHE_VOL") + 1:] if n in g.lvs and "CACHE_VOL" in compat else [])
        yield "TEXT-011", any(isinstance(x, str) and x not in FLAGS for x in strict), f"{n.key}: an unknown flag"
        yield "TEXT-013", any(not isinstance(x, str) for m in [n, *n.sections()] for x in entries(m, "tags")), f"{n.key}: a tag is no string"


def of_pv(g):
    ids = set()
    for p in g.pvs.sections() if g.pvs else []:
        if not p.children:
            yield "LV-004", True, f"{p.key} is empty"
            continue
        yield "PV-004", not uuid(p), f"{p.key}: id"
        yield "PV-002", p.val("id") in ids, f"{p.key} has the id of another PV"
        ids.add(p.val("id"))
        yield "PV-001", not integer(p, "pe_start") or not integer(p, "pe_count"), f"{p.key}: pe_start or pe_count"
        yield "PV-006", kind(p, "dev_size") not in (None, "int"), f"{p.key}: dev_size"
        yield "PV-008", bool(p.val("ba_start")) != bool(p.val("ba_size")), f"{p.key}: half a boot loader area"


def of_lv(g):
    seen, spare = set(), 0
    for lv in g.lvs:
        n = lv.key
        segs = lv.sections()
        yield "LV-026", n in seen, f"two volumes named {n}"
        seen.add(n)
        yield "PV-011", n in g.pv_names, f"{n} is a PV's name, too"
        yield "LV-014", not uuid(lv), f"{n}: id"
        yield "LV-011", (lv.get("creation_time") is None) != (lv.get("creation_host") is None), f"{n}: half a creation"
        spare += "_pmspare" in n and "VISIBLE" not in entries(lv, "status")
        yield "LV-008", spare > 1, "a second pool metadata spare"
        yield "LV-001", lv.val("segment_count") != len(segs) and not (lv.val("segment_count") == 0 and not segs), f"{n}: {len(segs)} segments"
        yield "SEG-024", (not segs or not g.extents(n)) and not re.fullmatch(r"pvmove\d+", n), f"{n} has no extent"
        yield "LV-018", any(not s.children or not integer(s, "start_extent") or not integer(s, "extent_count") for s in segs), f"{n}: start_extent or extent_count"
        starts = [s.val("start_extent") for s in segs]
        yield "SEG-082", starts != sorted(starts, key=lambda x: x or 0), f"{n}: segments out of order"
        at = 0
        for s in sorted(segs, key=lambda s: s.val("start_extent") if integer(s, "start_extent") else 0):
            if integer(s, "start_extent") and integer(s, "extent_count"):
                yield ("LV-003" if not at else "LV-002"), s.val("start_extent") & U32 != at, f"{n}: a segment begins at extent {s.val('start_extent')}, not {at}"
                at += s.val("extent_count") & U32
        yield "SEG-050", len(segs) > 1 and bool(g.types(n) & ONE_SEGMENT), f"{n}: a second segment"
        yield "LV-036", loops(g, n, ()), f"{n} stands on itself"
        for s in segs:
            yield from of_segment(g, n, lv, s)


def loops(g, name, path):
    if name in path:
        return True
    return any(loops(g, a, (*path, name)) for s in g.segs.get(name, []) for a, _ in ld.areas(s)[0] if a in g.by_name)


def named(g, s, key, need=True):
    """A key that has to name an LV."""
    return (s.val(key) in g.by_name if string(s, key) else False) if need or s.get(key) is not None else True


def of_segment(g, n, lv, s):
    if not s.children:
        return
    yield "LV-030", kind(s, "type") not in (None, "str"), f"{n}: type"
    t, flags = ld.seg_type(s)
    if t is None:
        return
    size = g.v.val("extent_size") or 0
    count = s.val("extent_count") if integer(s, "extent_count") else 0
    yield "SEG-081", t not in TYPES, f"{n}: type {t}"
    yield "LV-019", any(f not in FLAGS for f in flags), f"{n}: type flag"
    yield "SEG-057", "CROP_METADATA" in flags and t != "thin-pool", f"{n}: CROP_METADATA"
    images = any(r in ("area", "rmeta") and ld.seg_type(u)[0] in ld.RAID_TYPES for _, u, r in g.used.get(n, []))
    yield "SEG-042", bool(set(flags) & RESHAPES) and (t in ("raid0", "raid0_meta", "raid1") or t not in ld.RAID_TYPES and not images), f"{n}: a reshape flag"
    if t in ("striped", "linear"):
        yield from of_striped(g, n, s, size, count)
    elif t == "mirror":
        yield from of_mirror(g, n, s, size, count)
    elif t in ld.RAID_TYPES:
        yield from of_raid(g, n, s, t, flags, size)
    elif t == "snapshot":
        yield from of_snapshot(g, n, s, count)
    elif t in ("thin", "thin-pool"):
        yield from of_thin(g, n, s, t)
    elif t in ("cache", "cache-pool"):
        yield from of_cache(g, n, s, t, flags)
    elif t == "writecache":
        yield "WCACHE-014", not named(g, s, "origin") or not named(g, s, "writecache") or not integer(s, "writecache_block_size"), f"{n}: origin, writecache or block size"
        yield "WCACHE-024", any(kind(s, k) not in (None, "int") for k in ("high_watermark", "low_watermark", "writeback_jobs", "autocommit_blocks", "autocommit_time")), f"{n}: a setting"
        yield "WCACHE-011", integer(s, "writecache_block_size") and (not power(s.val("writecache_block_size")) or not 512 <= s.val("writecache_block_size") <= 4096), f"{n}: block size"
    elif t == "integrity":
        yield from of_integrity(g, n, s)
    elif t in ("vdo", "vdo-pool"):
        yield from of_vdo(g, n, s, t, flags)


def of_striped(g, n, s, size, count):
    c = s.val("stripe_count")
    yield "SEG-002", not integer(s, "stripe_count"), f"{n}: stripe_count"
    yield "SEG-004", c == 0, f"{n}: stripe_count 0"
    yield "SEG-003", kind(s, "stripes") != "array", f"{n}: no stripes"
    if not integer(s, "stripe_count") or not c or kind(s, "stripes") != "array":
        return
    c &= U32
    yield "SEG-001", c > 1 and not integer(s, "stripe_size"), f"{n}: stripe_size"
    a = s.val("stripes")
    odd = any(not isinstance(x, str) for x in a[::2]) or any(not isinstance(x, int) for x in a[1::2]) or len(a) % 2
    yield "SEG-006", bool(odd), f"{n}: an entry of stripes"
    if odd:
        return
    yield "SEG-005", len(a) != 2 * c, f"{n}: {len(a) // 2} stripes for {c}"
    yield "SEG-029", any(not 0 <= x <= U32 for x in a[1::2]), f"{n}: start extent"
    yield "SEG-007", g.pvs is not None and any(x not in g.pv_names and x not in g.by_name for x in a[::2]), f"{n}: an unknown area"
    yield "SEG-012", bool(count % c), f"{n}: {count} extents on {c} stripes"
    if c > 1 and integer(s, "stripe_size"):
        k = s.val("stripe_size")
        yield "SEG-020", k == 0, f"{n}: stripe_size 0"
        yield "SEG-013", bool(k) and bool(count // c * size % k), f"{n}: stripe size"
    for name, x in zip(a[::2], a[1::2]):
        if name in g.by_name and name != n and any(ld.seg_type(q)[0] == "mirror" for q in g.segs[n]):
            yield "MIRROR-033", x >= g.extents(name), f"{n}: area behind {name}"


def of_mirror(g, n, s, size, count):
    c, r, log = s.val("mirror_count"), s.val("region_size"), s.val("mirror_log")
    yield "MIRROR-006", not integer(s, "mirror_count"), f"{n}: mirror_count"
    yield "LV-032", c == 0, f"{n}: mirror_count 0"
    yield "MIRROR-005", kind(s, "mirrors") != "array", f"{n}: no mirrors"
    a, _ = ld.areas(s)
    if kind(s, "mirrors") == "array" and integer(s, "mirror_count") and c:
        yield "MIRROR-007", len(a) != c, f"{n}: {len(a)} mirrors for {c}"
        yield "MIRROR-017", c > 9, f"{n}: {c} mirrors"
        names = [x for x, _ in a]
        yield "MIRROR-033", len(set(names)) != len(names) or any(x in g.by_name and e >= g.extents(x) for x, e in a), f"{n}: an image twice, or past its end"
        yield "MIRROR-034", any(x in g.by_name and e < g.extents(x) != count for x, e in a), f"{n}: an image of another length"
    yield "MIRROR-008", kind(s, "extents_moved") not in (None, "int") or not 0 <= (s.val("extents_moved") or 0) <= U32, f"{n}: extents_moved"
    yield "MIRROR-003", s.get("mirror_log") is not None and not r, f"{n}: a log and no region_size"
    if s.get("mirror_log") is not None:
        yield "MIRROR-004", log not in g.by_name, f"{n}: log {log}"
        yield "MIRROR-019", log in g.by_name and len(g.used.get(log, [])) > 1, f"{n}: log {log} is in use elsewhere"
    if r:
        yield "MIRROR-001", r > count * size, f"{n}: region_size"
        yield "MIRROR-002", not power(r) or r < 2, f"{n}: region_size {r}"


def of_raid(g, n, s, t, flags, size):
    level = ld.RAID_TYPES[t][0]
    c = s.val("device_count") if s.get("device_count") is not None else s.val("stripe_count")
    key = "raid0_lvs" if t == "raid0" else "raids"
    yield "RAID-002", s.get("device_count") is None and s.get("stripe_count") is None, f"{n}: no device_count"
    yield "RAID-003", kind(s, key) != "array", f"{n}: no {key}"
    a, metas = s.val(key), []
    if kind(s, key) == "array":
        yield "RAID-054", any(not isinstance(x, str) for x in a), f"{n}: an area is no string"
        yield "SEG-040", t == "raid0" and (s.get("raids") is not None or any("_rmeta_" in x for x in a if isinstance(x, str))), f"{n}: metadata of raid0"
    if isinstance(c, int):
        yield "RAID-055", c == 0, f"{n}: no device"
        yield "SEG-032", c > 64, f"{n}: {c} devices"
    if kind(s, key) == "array" and all(isinstance(x, str) for x in a) and isinstance(c, int) and c:
        metas = a[0::2] if key == "raids" else []
        images = a[1::2] if key == "raids" else a
        unnamed = key == "raids" and not any("_rmeta_" in x for x in a)
        yield "SEG-047", key == "raids" and len(a) < 2 * c and len({x for x in a if "_rimage_" in x}) == c, f"{n}: an image without metadata"
        yield "RAID-004", not unnamed and key == "raids" and (len(a) != 2 * c or any(x not in g.by_name for x in a)) \
            and (len(a) > 2 * c or len({x for x in a if "_rimage_" in x}) != c) or any(x not in g.by_name for x in a), f"{n}: areas"
        yield ("SEG-048" if level != 10 else "SEG-048+"), c < {4: 2, 5: 2, 6: 5, 10: 4}.get(level, 0), f"{n}: {c} areas"
        sizes = {g.extents(x) for x in images if x in g.by_name and "_rimage_" in x}
        yield "SEG-033", len(sizes) > 1, f"{n}: images of different length"
        lost = sum("REBUILD" in entries(g.by_name[x], "status") for x in images if x in g.by_name)
        yield "RAID-060", level != 0 and lost > {1: c - 1, 4: 1, 5: 1, 6: 2, 10: c // 2}[level], f"{n}: {lost} images to rebuild"
    k = s.val("stripe_size")
    yield "SEG-045", level == 1 and bool(k), f"{n}: stripe_size of raid1"
    yield "SEG-046", level != 1 and not power(k), f"{n}: stripe_size {k}"
    yield "RAID-029", level != 1 and power(k) and k < 8, f"{n}: stripe_size {k}"
    o = s.val("data_offset")
    if isinstance(o, int) and o:
        yield "SEG-041", o > 1 and ("RESHAPE_DATA_OFFSET" not in flags or level in (0, 1) or bool(o % (size or 1))), f"{n}: data_offset"
    yield "SEG-049", level == 10 and (s.val("data_copies", 2) > 2 or bool(s.val("writebehind"))), f"{n}: data_copies"


def of_snapshot(g, n, s, count):
    cow, merging, origin = s.val("cow_store"), s.val("merging_store"), s.val("origin")
    yield "SNAP-005", s.get("cow_store") is not None and s.get("merging_store") is not None, f"{n}: cow_store and merging_store"
    store = cow if cow is not None else merging
    yield "SNAP-022", not integer(s, "chunk_size") or not isinstance(store, str) or store not in g.by_name or not isinstance(origin, str) or origin not in g.by_name, f"{n}: chunk_size, store or origin"
    c = s.val("chunk_size")
    yield "SNAP-023", isinstance(c, int) and (not power(c) or not 8 <= c <= 1024), f"{n}: chunk_size"
    yield "SEG-061", store == origin, f"{n}: store and origin"
    yield "SEG-061+", "snapshot" in g.types(store) | g.types(origin), f"{n}: store and origin"
    yield "SNAP-025", len({u for u, _, r in g.used.get(store, []) if r in ("cow_store", "merging_store")}) > 1, f"{n}: {store} is the store of another snapshot"
    yield "SNAP-038", origin in g.by_name and count > g.extents(origin), f"{store}: longer than its origin"
    yield "SNAP-039", len(g.segs[n]) > 1, f"{n}: a second segment"


def of_thin(g, n, s, t):
    if t == "thin-pool":
        ok = string(s, "metadata") and string(s, "pool") and s.val("metadata") in g.by_name and s.val("pool") in g.by_name
        yield "THIN-036", not ok, f"{n}: metadata or pool"
        yield "THIN-078", not integer(s, "transaction_id") or not integer(s, "chunk_size"), f"{n}: transaction_id or chunk_size"
        c = s.val("chunk_size")
        yield "THIN-037", isinstance(c, int) and not 128 <= c <= 2097152, f"{n}: chunk_size {c}"
        yield "THIN-037+", isinstance(c, int) and bool(c % 128), f"{n}: chunk_size {c}"
        yield "THIN-038", s.val("discards") not in (None, "passdown", "nopassdown", "ignore"), f"{n}: discards"
        yield "SEG-054", ok and any(len(g.used[s.val(k)]) > 1 for k in ("metadata", "pool")), f"{n}: its parts are used elsewhere"
        return
    pool, ident = s.val("thin_pool"), s.val("device_id")
    yield "THIN-120", not string(s, "thin_pool"), f"{n}: thin_pool"
    yield "THIN-114", not integer(s, "transaction_id"), f"{n}: transaction_id"
    yield "THIN-115", not integer(s, "device_id"), f"{n}: device_id"
    if string(s, "thin_pool"):
        yield "SEG-058", pool not in g.by_name, f"{n}: pool {pool}"
        yield "SEG-058+", pool in g.by_name and "thin-pool" not in g.types(pool), f"{n}: pool {pool}"
    yield "SEG-058", isinstance(ident, int) and ident > 16777215, f"{n}: device_id"
    yield "THIN-080", not all(named(g, s, k, False) for k in ("origin", "merge", "external_origin")), f"{n}: origin"
    yield "SEG-059", s.val("merge") in g.by_name and not g.types(s.val("merge")) & {"thin"} or \
        s.val("external_origin") in g.by_name and "WRITE" in entries(g.by_name[s.val("external_origin")], "status"), f"{n}: merge or external origin"


def of_cache(g, n, s, t, flags):
    vol = t == "cache" and s.get("metadata_start") is not None
    if t == "cache":
        yield "CACHE-019", not named(g, s, "cache_pool") or not named(g, s, "origin"), f"{n}: cache_pool or origin"
        pool = s.val("cache_pool")
        if pool in g.by_name:
            yield "CACHE-053", sum(r == "cache_pool" for _, _, r in g.used[pool]) > 1 and n != g.used[pool][0][0], f"{n}: {pool} caches another volume"
            marked = "CACHE_VOL" in entries(g.by_name[pool], "flags") + entries(g.by_name[pool], "status")
            yield "SEG-051", "cache-pool" not in g.types(pool) and not vol and not marked, f"{pool} is no cache pool"
            yield "CACHE-074", marked and not vol, f"{pool} is a cache volume"
    else:
        yield "CACHE-037", not named(g, s, "data") or not named(g, s, "metadata"), f"{n}: data or metadata"
    if vol:
        yield "CACHE-038", not all(integer(s, k) for k in ("metadata_len", "data_start", "data_len")), f"{n}: ranges"
        r = [s.val(k) for k in ("metadata_start", "metadata_len", "data_start", "data_len")]
        if all(isinstance(x, int) for x in r) and s.val("cache_pool") in g.by_name:
            end = g.extents(s.val("cache_pool")) * (g.v.val("extent_size") or 0)
            yield "CACHE-072", not r[1] or not r[3] or r[0] + r[1] > end or r[2] + r[3] > end, f"{n}: ranges"
    if t == "cache-pool" or vol:
        c, f = s.val("chunk_size"), s.val("metadata_format")
        odd = isinstance(c, int) and (not 64 <= c <= 2097152 or bool(c % 64))
        yield ("CACHE-051" if vol else "SEG-053"), odd, f"{n}: chunk_size {c}"
        used = vol or bool(g.used.get(n))
        yield "SEG-052+", vol and f is None, f"{n}: no metadata_format"
        yield "SEG-052", f not in (None, 1, 2) or vol and f == 1 or \
            s.get("cache_mode") is not None and str(s.val("cache_mode")).lower() not in ("writethrough", "writeback", "passthrough"), f"{n}: metadata_format {f}"
        yield "SEG-053", used and "METADATA_FORMAT" in flags + entries(g.by_name[n], "flags") and f == 1, f"{n}: METADATA_FORMAT with format 1"
        yield "CACHE-076", kind(s, "policy") not in (None, "str"), f"{n}: policy"


def of_integrity(g, n, s):
    yield "INTEG-025", s.get("data_sectors") is None, f"{n}: no data_sectors"
    odd = any(kind(s, k) not in (None, "int") for k in ("data_sectors", "tag_size", "block_size", "recalculate")) or any(kind(s, k) not in (None, "str") for k in ("mode", "internal_hash"))
    yield "INTEG-029", odd, f"{n}: a value's type"
    yield "SEG-065", not string(s, "origin"), f"{n}: no origin"
    yield "INTEG-024", string(s, "origin") and s.val("origin") not in g.by_name, f"{n}: origin"
    yield "INTEG-026", not named(g, s, "meta_dev", False), f"{n}: meta_dev"
    if odd:
        return
    yield "INTEG-027", s.val("block_size", 512) not in (512, 1024, 2048, 4096), f"{n}: block_size"
    yield "INTEG-028", s.val("tag_size", 4) > 255, f"{n}: tag_size"
    yield "INTEG-048", s.val("tag_size", 4) == 0, f"{n}: tag_size 0"
    yield "INTEG-045", s.val("data_sectors") == 0, f"{n}: data_sectors 0"
    yield "INTEG-047", s.val("mode", "J") not in tuple("JBDRI"), f"{n}: mode"


VDO_POOL = ("header_size", "virtual_extents", "minimum_io_size", "block_map_cache_size_mb", "block_map_era_length", "index_memory_size_mb", "slab_size_mb", "ack_threads", "bio_threads",
            "bio_rotation", "cpu_threads", "hash_zone_threads", "logical_threads", "physical_threads")


def of_vdo(g, n, s, t, flags):
    if t == "vdo":
        yield "VDO-102", not integer(s, "vdo_offset") or not string(s, "vdo_pool"), f"{n}: vdo_pool or vdo_offset"
        # SEG-064, a pool of another type: lvm2 does not refuse it (lvmcheck.py vdo)
        yield "VDO-101", string(s, "vdo_pool") and s.val("vdo_pool") not in g.by_name, f"{n}: vdo_pool"
        return
    yield "VDO-050", not string(s, "data") or any(not integer(s, k) for k in VDO_POOL), f"{n}: a key"
    yield "VDO-100", string(s, "data") and s.val("data") not in g.by_name, f"{n}: data"
    yield "VDO-103", any(kind(s, k) not in (None, "int") for k in ("use_compression", "use_deduplication", "use_metadata_hints", "use_sparse_index", "use_kernel_format")), f"{n}: a switch"
    m = s.val("slab_size_mb")
    yield "VDO-155", isinstance(m, int) and not 128 <= m <= 32768, f"{n}: slab_size_mb"


def of_history(g):
    h = g.v.get("historical_logical_volumes")
    names, ids = set(), {lv.val("id") for lv in g.lvs}
    for x in h.sections() if h else []:
        names.add(x.val("name", x.key))
    for x in h.sections() if h else []:
        ok = lambda r: isinstance(r, str) and (r[1:] in names if r[:1] == "-" else r in g.by_name)  # noqa: E731
        yield "LV-005", x.get("origin") is not None and not ok(x.val("origin")) or x.get("descendants") is not None and (not entries(x, "descendants") or any(not ok(d) for d in entries(x, "descendants"))), \
            f"historical {x.key}: origin or descendants"
        yield "LV-021", not uuid(x) or x.val("name", x.key) in g.by_name or x.val("id") in ids, f"historical {x.key}"
        ids.add(x.val("id"))
        yield "LV-048", x.get("name") is not None and x.val("name") != x.key, f"historical {x.key}: another name"


def of_areas(g):
    """Extents of the PVs."""
    taken = {}
    for lv in g.lvs:
        for s in lv.sections():
            a, _ = ld.areas(s)
            if ld.seg_type(s)[0] not in ("striped", "linear") or not a or not integer(s, "extent_count"):
                continue
            k = (s.val("extent_count") & U32) // len(a)
            for name, x in a:
                p = g.pvs.get(name) if g.pvs else None
                if p is None or p.children is None or not isinstance(x, int):
                    continue
                n = p.val("pe_count") if integer(p, "pe_count") else None
                yield "PV-019+", n is not None and 0 <= x <= U32 and x + k > n & U32, f"{lv.key} ends past the last extent of {name}"
                for lo, hi, other in taken.setdefault(name, []):
                    yield "PV-019", x < hi and lo < x + k, f"{lv.key} and {other} both hold extents of {name}"
                taken[name].append((x, x + k, lv.key))


def faults(v, root):
    g = Group(v)
    return [(r, why) for part in (of_root(root, v), of_vg(g), of_pv(g), of_lv(g), of_history(g), of_areas(g)) for r, wrong, why in part if wrong]
