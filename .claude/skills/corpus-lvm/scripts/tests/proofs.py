#!/usr/bin/env python3
"""Proofs of the LVM2 plug-in: predicted against seen, on edited copies of stored fixtures (nothing in the store changes).

    proofs.py verdicts [NAME...]   the checker's state and which checks fail, one VM boot per row (vmjob.py's own `hook check`)
    proofs.py rebuild [SLUG]       the driver's view of the stored image and of the replay's rebuild (/root/corpus-replay-<slug>), and who
                                   owns each 4 KiB block that differs
    proofs.py words                the kernel lines that are a problem, and the check each case's word comes from (no VM);
                                   [--catalog DIR]: whose cases expect a word that no checker gives
    proofs.py edits                lvmedit.py on each target's structure: the right bytes and no others (no VM)
    proofs.py reader               the word of a case read alone in lvm-thin-flagged with one pool damaged
    proofs.py ranges               ranges.py finds old bytes, another LV's bytes and a mirror whose images differ (no VM)
    proofs.py tally                three facts that follow the bytes, and an image without the form
In WSL as root from the repository root; the fixtures lvm-base-three-pvs, lvm-layered-targets and lvm-vdo-base must be in the store. The predictions
stand here with the source they come from. Exit 1 when one is not met."""
import collections
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "tools" / "corpus").is_dir())
sys.path[:0] = [str(REPO / "tools" / "corpus" / "phase2"), str(REPO / "tools" / "corpus" / "common")]
import envlib as el  # noqa: E402
import fixturelib as fl  # noqa: E402
import lvmdisk as ld  # noqa: E402
import observe  # noqa: E402
import tally as tl  # noqa: E402
import tally_lvm  # noqa: E402

WORK = Path("/root/corpus-proofs-lvm")
LVMEDIT = Path(__file__).resolve().parents[1] / "lvmedit.py"
BASE, VDO, LAYERS, DAMAGED = "lvm-base-three-pvs", "lvm-vdo-base", "lvm-layered-targets", "lvm-thin-flagged"
CVOL = "main/cfast_cvol"
TMETA, CMETA, VDATA = "main/thin-059_tmeta", "main/fast_cpool_cmeta", "main/pool_vdata"


def le(disks, at):
    """Edits that need a place found on the disks first."""
    s = ld.Stack([ld.Disk(d) for d in disks])
    vg = s.vgs["main"] if isinstance(s.vgs, dict) else next(v for v in s.vgs if v.name == "main")
    return at(s, vg)


def cache_root(s, vg):
    return struct.unpack("<Q", s.dev(vg, "fast_cpool_cmeta").read(192, 8))[0]


def vdo_refcount(s, vg):
    """The byte of the first slab's reference counts of the first data block in use."""
    v = s.vdo_volume(vg, "pool")
    sb = v.sb
    at = (sb["first_block"] + sb["data_blocks"]) * 4096
    raw = v.dev.read(at, 512)
    return at + 8 + next(i for i, x in enumerate(raw[8:]) if x == 1)


def leak(kind):
    """The edit that counts the last block of a space map's first bitmap once: the thin data map, the cache metadata map."""
    def at(s, vg):
        if kind == "thin":
            meta, name, root = ld.ThinMeta(s.dev(vg, "thin-059_tmeta")), TMETA, 64
        else:
            meta, name, root = ld.CacheMeta(s.dev(vg, "fast_cpool_cmeta")), CMETA, 64
        sm = meta.space_map(meta.raw[root:root + 128], kind == "cache")
        block, last = sm["index"][0][0], min(sm["nr_blocks"], 16320) - 1
        return [f"block:{name}:{block}+{16 + last // 4}=xor8:{2 << (last % 4 * 2)}:bitmap"]   # the low bit of a pair is its second
    return at


def vdo_sb(s, vg):
    v = s.vdo_volume(vg, "pool")
    return v.sb_at


# name: (fixture, edits (a list, or a function of the stack), stale, state, the checks that fail first, why)
VERDICTS = collections.OrderedDict((
    ("sound", (BASE, [], 0, "clean", [], "nothing is wrong")),
    ("sound-vdo", (VDO, [], 0, "clean", [], "nothing is wrong")),
    ("mda-header-crc", (BASE, ["mda1:pv1:checksum=le32:1"], 1, "fixed", ["pvck", "vgck"],
                        "tools/pvck.c:746 CHECK; vgck names the area; pvck --repair or the group's rewrite makes it")),
    ("mda-text-crc", (BASE, ["mda2:pv1:slot0_checksum=le32:1"], 1, "fixed", ["pvck", "vgck"],
                      "tools/pvck.c:985 CHECK; vgck --updatemetadata writes the bad areas (tools/vgck.c vg_write_commit_bad_mdas)")),
    ("label-crc", (BASE, ["label:pv0:crc=le32:1"], 1, "fixed", ["pvck", "vgck"],
                   "tools/pvck.c:686 CHECK; the PV is missing for vgck (vgck_single); pvck --repair --file finds it by its UUID (pvck.c:2088)")),
    ("label-gone", (BASE, ["disk:2:+512=zero:512"], 1, "fixed", ["vgck"],
                    "the group misses pv2; pvck --repair --file finds it by the device name in the text (pvck.c:2083)")),
    ("label-and-text-gone", (BASE, ["disk:0:+0=zero:1048576", "disk:1:+0=zero:1048576", "disk:1:+103809024=zero:1048576",
                                    "disk:2:+0=zero:1048576"], 1, "report-only", ["pvck"],
                             "pvck finds no label (pvck.c:1553, exit 5) and there is no text to repair from")),
    ("thin-needs-check", (BASE, [f"thin:{TMETA}:flags=le32:1"], 0, "fixed", ["thin-pool"],
                          "thin_check passes; thin_check --auto-repair clears the flag (check.rs:1567)")),
    ("thin-data-leak", (BASE, leak("thin"), 0, "fixed", ["thin-pool"],
                        "a free data block counted once: 'data space map contains leaks', exit 64; --auto-repair (check.rs:1543)")),
    ("thin-superblock-crc", (BASE, [f"thin:{TMETA}:csum=le32:1"], 1, "report-only", ["thin-pool"],
                             "thin_repair wants the block size of a corrupt superblock as an option (seen in the first run of this proof)")),
    ("thin-all-gone", (BASE, [f"lv:{TMETA}:+4096=zero:1048576"], 0, "report-only", ["thin-pool"],
                       "no root is left for find_roots")),
    ("cache-needs-check", (BASE, [f"cache:{CMETA}:flags=le32:2"], 0, "fixed", ["cache-pool"],
                           "cache_check passes; cache_check --auto-repair clears the flag (check.rs:420)")),
    ("cache-metadata-leak", (BASE, leak("cache"), 0, "fixed", ["cache-pool"],
                             "a free metadata block counted once: 'metadata space map contains leaks', exit 64; --auto-repair")),
    ("cache-superblock-crc", (BASE, [f"cache:{CMETA}:csum=le32:1"], 1, "report-only", ["cache-pool"],
                              "cache_repair needs the superblock (src/cache/repair.rs read_superblock)")),
    ("vdo-refcount", (VDO, lambda s, vg: [f"lv:{VDATA}:+{vdo_refcount(s, vg)}=le8:9"], 0, "fixed", ["vdo-pool"],
                      "vdoaudit counts the references itself (vdoaudit.c:795); vdoreadonly, vdoforcerebuild and a start count them again")),
    ("vdo-superblock-crc", (VDO, lambda s, vg: [f"lv:{VDATA}:+{vdo_sb(s, vg) + 60}=xor8:1"], 0, "report-only", ["vdo-pool"],
                            "vdoaudit.c:759 cannot load it, nor can vdoforcerebuild")),
    ("vdo-geometry-magic", (VDO, [f"lv:{VDATA}:+0=xor8:1"], 0, "report-only", ["vdo-pool"],
                            "no geometry block: neither tool can load the volume")),
))


VERDICTS.update({
    "cachevol-sound": (LAYERS, [], 0, "clean", [], "nothing is wrong"),
    "cachevol-needs-check": (LAYERS, [f"cache:{CVOL}:flags=le32:2"], 0, "fixed", ["cache-pool"],
                             "the metadata in front of a cachevol is read by cache_check like a pool's (check.rs:420)"),
    "cachevol-superblock-crc": (LAYERS, [f"cache:{CVOL}:csum=le32:1"], 1, "report-only", ["cache-pool"],
                                "cache_check refuses it, and lvm2 repairs no cachevol (tools/lvchange.c:727)"),
    "text-unparsed": (BASE, ["text:main:extent_size = 8192 => extent_size = 819X"], 0, "report-only", ["pvck", "vgck"],
                      "no config text any more: pvck cannot parse it (exit 5) and vgck finds no group"),
    "text-refused": (BASE, ['text:main:format = "lvm2" => format = "lvm9"'], 0, "report-only", ["vgck"],
                     "sound checksums and a config text pvck prints, but a group lvm2 refuses: vgs lists none, vgck names it (exit 5)"),
    "exported": (BASE, ['text:main:status = ["RESIZEABLE", "READ", "WRITE"] => status = ["RESIZEABLE", "READ", "WRITE", "EXPORTED"]'], 0,
                 "clean", ["vgck"], "vgck does not look at an exported group: no verdict, and no finding (toollib.c:232)"),
})


def kernel():
    """The kernel lines that are a problem and those that are not, each as the source prints it."""
    pattern = re.compile(el.FMT.KERNEL_PROBLEMS)
    rows = (("[    3.1] md/raid1:mdX: active with 1 out of 2 mirrors", True), ("[    3.1] md/raid1:mdX: active with 2 out of 2 mirrors", False),
            ("[    3.1] md/raid10:mdX: active with 3 out of 4 devices", True), ("[    3.1] md/raid10:mdX: active with 4 out of 4 devices", False),
            ("[    3.1] md/raid:mdX: raid level 5 active with 2 out of 3 devices, algorithm 2", True),
            ("[    3.1] md/raid:mdX: raid level 5 active with 3 out of 3 devices, algorithm 2", False),
            ("[    3.1] md/raid1:mdX: active with 1 out of 10 mirrors", True),
            ("[    3.1] device-mapper: cache: 253:4: switching cache to read-only mode", True),
            ("[    3.1] device-mapper: cache: 253:4: switching cache to fail mode", True),
            ("[    3.1] device-mapper: cache: 253:4: switching cache to write mode", False),
            ("[    3.1] device-mapper: thin: 253:4: switching pool to out-of-data-space (queue IO) mode", True),
            ("[    3.1] device-mapper: thin: 253:4: switching pool to write mode", False),
            ("[    3.1] md/raid1:mdX: redirecting sector 8 to other mirror: dm-3", True),
            ("[    3.1] md/raid1:mdX: not clean -- starting background reconstruction", False),
            ("[    3.1] device-mapper: snapshots: Snapshot is marked invalid.", True),
            ("[    3.1] device-mapper: raid1: Mirror read failed.", True),
            ("[    3.1] device-mapper: writecache: 253:3: Invalid checksum", True),
            ("[    3.1] device-mapper: integrity: dm-3: Checksum failed at sector 0x8", True),
            ("[    3.1] vdo0:journalQ: Entering recovery mode", False), ("[    3.1] vdo0:dedupeQ: save index failed", True))
    bad = 0
    for line, want in rows:
        got = bool(pattern.search(line))
        bad += got != want
        if got != want:
            print(f"FAIL kernel line {line!r}: predicted {want}, seen {got}")
    print(f"{'ok  ' if not bad else 'FAIL'} {len(rows)} kernel lines, {bad} not as predicted")
    return bad


def layers():
    """Which check a case's word comes from."""
    want = {"RAID-050": None, "INTEG-001": None, "WCACHE-006": None, "MIRROR-015": None, "SNAP-014": None, "RAID-001": "lvm2", "WCACHE-026": "lvm2",
            "THIN-002": "thin-pool", "THIN-059": "lvm2", "CACHE-009": "cache", "CACHE-051": "lvm2", "CACHE-016": "cache", "VDO-036": "vdo-pool",
            "MDA-012": "lvm2", "LABEL-002": "lvm2"}
    got = {c: el.FMT.case_layer(f"LVM-{c}") for c in want}
    wrong = {c: (want[c], got[c]) for c in want if want[c] != got[c]}
    print(f"{'ok  ' if not wrong else 'FAIL'} the check of {len(want)} cases, as predicted" + (f" but {wrong} (predicted, seen)" if wrong else ""))
    catalog = Path(sys.argv[sys.argv.index("--catalog") + 1]) if "--catalog" in sys.argv else REPO / "catalog" / "lvm"
    for line in (catalog / "cases.jsonl").read_text(encoding="utf-8").splitlines():
        c = json.loads(line)
        word = c.get("status") != "retired" and c["expected"].get("checker")
        if word and word != "unobserved" and el.FMT.case_layer(c["id"]) is None:
            print(f"catalog: {c['id']} expects the checker word {word}, but no checker reads what its rule looks at")
    return len(wrong)


def disks_of(slug, dest):
    dest.mkdir(parents=True)
    out = []
    for p in sorted(p for _, p in stored(slug)):
        out.append(dest / fl.work_name(p.name))
        fl.unpack_image(p, out[-1])
    return out


def stored(slug):
    img = observe.fixture_image(REPO / "images" / "lvm", slug)
    return [(0, img)] + [(i, p) for i, p in enumerate(el.sibling_disks(img), 1)]


def edit(disks, edits, stale=0):
    if callable(edits):
        edits = le(disks, edits)
    if edits:
        r = subprocess.run([sys.executable, str(LVMEDIT), *map(str, disks), "--", *edits, "--checksum", "stale" if stale else "recompute"],
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"lvmedit {edits}: {r.stdout}{r.stderr}")


def failed_kinds(runs):
    """The kinds of check of the first round that found something: a run up to the first repair, by its exit or its lines."""
    kinds = {"pvck": "pvck", "vgck": "vgck", "thin_check": "thin-pool", "cache_check": "cache-pool", "vdoaudit": "vdo-pool"}
    out = []
    for r in runs:
        argv = r["argv"]
        if "--repair" in argv or "--updatemetadata" in argv or argv[0].endswith("vdoforcerebuild"):
            break
        k = kinds.get(Path(argv[0]).name)
        if k in ("thin-pool", "cache-pool") and "--auto-repair" in argv:   # the look for needs_check: its lines, not its exit, tell
            if any("Cleared" in x or "Repairing" in x for x in r["output"]) and k not in out:
                out.append(k)
            continue
        if k and (r["exit"] or any(x.strip().startswith(("CHECK", "WARNING")) for x in r["output"])) and k not in out:
            out.append(k)
    return out


def verdicts(names):
    bad = 0
    for name, (slug, edits, stale, state, kinds, why) in VERDICTS.items():
        if names and name not in names:
            continue
        shutil.rmtree(WORK, ignore_errors=True)
        disks = disks_of(slug, WORK / "c")
        edit(disks, edits, stale)
        job = WORK / "check.json"
        job.write_text(json.dumps({"hook": "check", "roles": ["pv"] * (len(disks) - 1), "volume": {}}), encoding="utf-8")
        res = el.vm_job(disks[0], ["hook", "--opts", "reader", "--file", job], work=WORK, label="proof")["result"]
        seen = failed_kinds(res["runs"])
        ok = res["state"] == state and sorted(seen) == sorted(kinds)
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {name}: predicted {state} {kinds}, seen {res['state']} {seen}")
        if not ok or "-v" in sys.argv:
            print(f"     {why}")
            for r in res["runs"]:
                print("     ", r["exit"], " ".join(r["argv"]), "|", " / ".join(x.strip() for x in r["output"] if x.strip())[-300:])
        sys.stdout.flush()
    return bad


def reader():
    """The reader's word of one case read alone: an empty pool that does not activate is refused though no volume of it exists, and the
    kernel lines of a damaged neighbour are not the case's."""
    global WORK
    WORK = Path(f"{WORK}-reader")
    shutil.rmtree(WORK, ignore_errors=True)
    disks = disks_of(DAMAGED, WORK / "c")
    edit(disks, ["thin:main/thin-023.empty_tmeta:magic=le64:0"])   # a pool without a thin volume
    bad = 0
    for case, word, lines, why in (("LVM-THIN-023", "refuses", True, "dm-thin-metadata.c:279, no thin volume in the pool"),
                                   ("LVM-THIN-009", "reads-as-valid", False, "the kernel tests bit 0 of the flags only (dm-thin-metadata.c:2123)")):
        copy = WORK / case
        copy.mkdir()
        for d in disks:
            shutil.copy(d, copy / d.name)
        r = el.vm_job(copy / disks[0].name, ["read", "--opts", "reader", "--case", case], work=copy, label="proof")
        seen, loud = r["words"][case], el.kernel_problems(r["dmesg"])
        ok = seen == word and bool(loud) == lines
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} reader {case}: predicted {word}, seen {seen} with {len(loud)} kernel line(s) ({why})")
        if not ok:
            print("     ", "\n      ".join(loud[:6]))
    return bad


def facts_of(disks):
    others = [(p, "pv") for p in disks[1:]]
    return tl.file_facts(tally_lvm, disks[0], others)


def tally():
    global WORK
    WORK = Path(f"{WORK}-tally")
    rules = tl.load_rules("lvm")
    rows = (("the VG's max_pv", ["text:main:max_pv = 0 => max_pv = 7"], 0, "/main", "lvm:vg.max_pv", 0, 7),
            ("the thin pool's needs_check flag", [f"thin:{TMETA}:flags=le32:1"], 0, "/main/thin-059", "lvm:tsb.needs_check", False, True),
            ("an md superblock's event count", ["rsb:main/raid-001_rmeta_0:events=le64:4242"], 0, "/main/raid-001", "lvm:raid.events_differ",
             False, True))
    bad = 0
    shutil.rmtree(WORK, ignore_errors=True)
    before = facts_of(disks_of(BASE, WORK / "a"))
    held = set(tl.match(before, rules, tally_lvm.VOLUME_PREFIXES))
    for k, (what, edits, stale, path, fact, old, new) in enumerate(rows):
        disks = disks_of(BASE, WORK / f"b{k}")
        edit(disks, edits, stale)
        after = facts_of(disks)
        get = lambda f: next((o[fact] for o in f["objects"] if o["path"] == path and fact in o), False)  # noqa: E731
        now = set(tl.match(after, rules, tally_lvm.VOLUME_PREFIXES))
        ok = (get(before), get(after)) == (old, new)
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {what}: {fact} predicted {old} -> {new}, seen {get(before)} -> {get(after)}; cases gained "
              f"{sorted(now - held)}, lost {sorted(held - now)}")
    shutil.rmtree(WORK, ignore_errors=True)
    hits = sorted(c for c in tl.match(facts_of(disks_of(VDO, WORK / "v")), rules, tally_lvm.VOLUME_PREFIXES)
                  if c.split("-")[1] in ("RAID", "THIN", "CACHE", "SNAP", "WCACHE", "INTEG", "MIRROR"))
    bad += bool(hits)
    print(f"{'ok  ' if not hits else 'FAIL'} {VDO} has no raid, thin, cache, snapshot, writecache, integrity or mirror LV: predicted no case "
          f"of theirs, seen {hits}")
    return bad


# structure: (fixture, the LV that holds it, its fields with a new value, the bytes its checksum takes)
TARGETS = {
    "bitmap": (LAYERS, "main/integ-004_rmeta_0", {"events": "le64:0x1122334455667788", "state": "le32:0x12", "chunksize": "le32:0x100000",
                                                  "version": "le32:5", "sectors_reserved": "le32:9"}, 0),
    "wc": (LAYERS, None, {"version": "le32:7", "block_size": "le32:1024", "pad": "le32:0x99", "n_blocks": "le64:77", "seq_count": "le64:0x1234567890"}, 0),
    "integrity": (LAYERS, "main/integ-004_rimage_0_imeta", {"version": "le8:5", "flags": "le32:0x10", "recalc_sector": "le64:3", "salt": "hex:" + "a5" * 16,
                                                              "log2_sectors_per_block": "le8:3"}, 0),
    "snap": (LAYERS, "main/snap-016", {"magic": "le32:0", "valid": "le32:0", "version": "le32:2", "chunk_size": "le32:16"}, 0),
    "mlog": (LAYERS, "main/mirror-001_mlog", {"magic": "le32:1", "version": "le32:3", "nr_regions": "le64:0xffffffffffffffff"}, 0),
    "geo": (VDO, VDATA, {"unused": "le32:133524", "nonce": "le64:5", "uuid": "hex:" + "5a" * 16, "bio_offset": "le64:1"}, 4),
    "vsb": (VDO, VDATA, {"state": "le32:3", "complete_recoveries": "le64:9", "journal_start": "le64:5", "zone_count": "le8:4"}, 4),
}


def edits():
    """lvmedit.py on each target's structure: the field at the place the driver's table gives, its bytes and those of its checksum alone
    changed, the checksum taken by vdolistmetadata; and the value kind `copy`."""
    global WORK
    WORK = Path(f"{WORK}-edits")
    shutil.rmtree(WORK, ignore_errors=True)
    bad = 0
    sets = {}
    for slug in (LAYERS, VDO):
        sets[slug] = disks_of(slug, WORK / slug)
    tool = next(p for p in Path("/opt/corpus/tools/vdo-8.3.2.1").rglob("vdolistmetadata") if p.is_file())

    def content(slug, lv):
        s = ld.Stack([ld.Disk(d) for d in sets[slug]])
        d = s.plain(s.vgs["main"], lv.split("/")[1])
        return s, d

    def accepted(slug, lv):
        """vdolistmetadata reads a copy of the front of the data LV, sparse to the LV's size."""
        s, d = content(slug, lv)
        f = WORK / "vdata"
        with open(f, "wb") as o:
            v = ld.Vdo(d)
            end = v.sb_at + 4096 if v.formatted else 1 << 20
            for at in (0, end - 4096):
                o.seek(at)
                o.write(d.read(at, 4096))
            o.truncate(d.size)
        r = subprocess.run([str(tool), str(f)], capture_output=True, text=True)
        return r.returncode == 0
    for head, (slug, lv, fields, crc) in TARGETS.items():
        if lv is None:
            lv = "main/" + next(x.val("writecache") for v in ld.Stack([ld.Disk(d) for d in sets[slug]]).vgs["main"].lvs.values()
                                for x in v.segments if x.val("writecache"))
        for field, value in fields.items():
            for stale in ((0, 1) if crc else (0,)):
                _, d = content(slug, lv)
                at = 0
                if head == "vsb":
                    at = ld.Vdo(d).sb_at
                elif head == "bitmap":
                    at = 4096
                before = d.read(at, 4096)
                saved = {p: file_hash(p) for p in sets[slug]} if field == next(iter(fields)) and not stale else None
                out = subprocess.run([sys.executable, str(LVMEDIT), *map(str, sets[slug]), "--", f"{head}:{lv}:{field}={value}", "--checksum",
                                      "stale" if stale else "recompute"], capture_output=True, text=True)
                after = content(slug, lv)[1].read(at, 4096)
                changed = [i for i in range(4096) if before[i] != after[i]]
                table = dict((n, (o, struct.calcsize("<" + f))) for n, f, o in lvmedit().TARGET[head][1])
                off, size = table[field]
                kind, v = value.split(":")
                want = bytes.fromhex(v) if kind == "hex" else (int(v, 0)).to_bytes(size, "little")
                rest = [i for i in changed if not off <= i < off + size]
                ok = out.returncode == 0 and after[off:off + size] == want and len(rest) <= (0 if stale else crc) and \
                    (not rest or rest[-1] - rest[0] < 4)
                note = ""
                if crc:
                    seen = accepted(slug, lv)
                    # another bio_offset moves the super block away: the tool finds none, whatever the checksum
                    ok = ok and seen != (bool(stale) or field == "bio_offset")
                    note = f", vdolistmetadata {'takes' if seen else 'refuses'} it"
                if saved:
                    ok = ok and sum(file_hash(p) != h for p, h in saved.items()) == 1
                    note += ", one disk changed"
                bad += not ok
                print(f"{'ok  ' if ok else 'FAIL'} {head}:{field}{' stale' if stale else ''}: bytes {changed[:1]}..{changed[-1:]} changed{note}"
                      + ("" if ok else f" {out.stdout}{out.stderr}"))
                back = subprocess.run([sys.executable, str(LVMEDIT), *map(str, sets[slug]), "--", f"lv:{lv}:+{at}=hex:{before[:512].hex()}"],
                                      capture_output=True, text=True)
                if back.returncode or content(slug, lv)[1].read(at, 4096) != before:
                    raise SystemExit(f"could not undo {head}:{field}: {back.stderr}")
    # copy: the bytes of one LV at a place of another
    s, src = content(LAYERS, "main/snap-016")
    want = src.read(0, 8192)
    r = subprocess.run([sys.executable, str(LVMEDIT), *map(str, sets[LAYERS]), "--", "lv:main/mirror-001_mlog:+65536=copy:main/snap-016+0*8192"],
                       capture_output=True, text=True)
    ok = r.returncode == 0 and content(LAYERS, "main/mirror-001_mlog")[1].read(65536, 8192) == want
    bad += not ok
    print(f"{'ok  ' if ok else 'FAIL'} copy: 8192 bytes of one LV at a place of another {r.stderr}")
    return bad + area_edits()


# run by a process of its own, with none of the corpus' code: the label's, the area header's and the text's checksum of a disk
AREA_CHECK = """
import struct, sys, zlib
crc = lambda b: zlib.crc32(b, 0xf597a6cf ^ 0xffffffff) ^ 0xffffffff
d = open(sys.argv[1], "rb").read(1 << 20)
at = next(i for i in range(0, 2048, 512) if d[i:i + 8] == b"LABELONE")
h = d[4096:4608]
offset, size, text = struct.unpack_from("<QQI", h, 40)
ring = d[4096 + offset:4096 + offset + size]
print(crc(d[at + 20:at + 512]) == struct.unpack_from("<I", d, at + 16)[0], crc(h[4:]) == struct.unpack_from("<I", h)[0],
      crc(ring) == text, b"max_pv = 1" in ring, struct.unpack_from("<I", h, 60)[0])
"""


def area_edits():
    """The text and the header of a metadata area edited in one run and alone, on a disk whose text lies right behind the header (one read
    ahead holds both): every checksum is right for a process that reads the disk anew."""
    bad = 0
    disk = disks_of("lvm-headers-written-1", WORK / "area")[0]
    vg = next(iter(ld.Stack([ld.Disk(disk)]).vgs))
    text, flags, pv = f"text:{vg}:max_pv = 0 => max_pv = 1", "mda1:pv0:slot0_flags=le32:1", "pvh:pv0:+40=le64:0x100001"
    for name, run in (("text", [text]), ("header", [flags]), ("text and header", [text, flags]), ("header and text", [flags, text]),
                      ("PV header and text", [pv, text])):
        copy = WORK / "area" / "copy.dd"
        subprocess.run(["cp", "--sparse=always", str(disk), str(copy)], check=True)
        edit([copy], run)
        got = subprocess.run([sys.executable, "-I", "-c", AREA_CHECK, str(copy)], capture_output=True, text=True, check=True).stdout.split()
        ok = got == ["True"] * 3 + [str(text in run), str(int(flags in run))]
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} area, {name} edited in one run: label, header and text checksum, the edit there: {' '.join(got)}")
    return bad


def unwritten():
    """ranges.py on the middle of an LV that no step wrote: silent on the stored image, and each kind of foreign byte named."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("ranges", LVMEDIT.with_name("ranges.py"))
    rg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rg)
    global WORK
    WORK = Path(f"{WORK}-ranges")
    shutil.rmtree(WORK, ignore_errors=True)
    slug, bad = "lvm-raid-written-1", 0
    disks = disks_of(slug, WORK)
    known = rg.streams(json.loads((REPO / "images" / "lvm" / f"{slug}.build.json").read_text(encoding="utf-8")))
    at = 512 << 10   # raid-027: 8 MiB, written at its ends only
    for what, edits, want in (
            ("as stored", [], (True, True, True)),
            ("old bytes on both images", [f"lv:main/raid-027_rimage_{i}:+{at}=hex:{'5aa5' * 256}" for i in (0, 1)], (False, True, True)),
            ("another LV's bytes on both images", [f"lv:main/raid-027_rimage_{i}:+0=copy:main/raid-029_rimage_0+0*4096" for i in (0, 1)],
             (True, False, True)),
            ("old bytes on the second image", [f"lv:main/raid-027_rimage_1:+{at}=hex:{'5aa5' * 256}"], (False, None, False))):
        edit(disks, edits)
        s = ld.Stack([ld.Disk(d) for d in disks])
        vg = s.vgs["main"]
        dev = s.dev(vg, "raid-027")
        got = rg.ranges(dev, dev.size, known)
        mine = {f"/main/{x}" for x in rg.origins(vg, "raid-027")}
        seen = (all(k is not None for _, _, k in got), all(not isinstance(k, tuple) or k[2] in mine for _, _, k in got),
                not list(rg.legs(s, vg, vg.lvs["raid-027"])))
        ok = all(w is None or w == x for w, x in zip(want[1:], seen[1:])) and (want[2] is False or want[0] == seen[0])
        whole = got[0][0] == 0 and got[-1][1] == dev.size and all(a[1] == b[0] for a, b in zip(got, got[1:]))
        bad += not (ok and whole)
        print(f"{'ok  ' if ok and whole else 'FAIL'} ranges, {what}: defined, its own, images equal: {seen}, no gap: {whole}")
        for d in s.disks:
            d.f.close()
        if edits:
            edit(disks, [f"lv:main/raid-027_rimage_{i}:+{at}=zero:512" for i in (0, 1) if any(f"_{i}:+{at}" in e for e in edits)])
    return bad


def file_hash(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def lvmedit():
    import importlib.util
    spec = importlib.util.spec_from_file_location("lvmedit", LVMEDIT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# what two builds may differ in: lvm2 has no option for these
MAY_DIFFER = {"lvm:lv_uuid": "random (lvcreate)", "lvm:vg_uuid": "random (vgcreate)", "lvm:lv_time": "the clock at lvcreate"}


def owners(s, vg):
    """{(disk index, 4 KiB block): LV} of every extent a segment places on a PV."""
    out = {}
    index = {id(d): i for i, d in enumerate(s.disks)}
    for lv in vg.lvs.values():
        for seg in lv.segments:
            if ld.seg_type(seg)[0] not in ("striped", "linear"):
                continue
            areas = ld.areas(seg)[0]
            for name, first in areas:
                if name not in vg.pvs:
                    continue
                pv = s.by_uuid[vg.pvs[name].val("id")]
                start = vg.pvs[name].val("pe_start") * 512 + first * vg.extent
                for b in range(start // 4096, (start + seg.val("extent_count") // len(areas) * vg.extent) // 4096):
                    out[(index[id(pv.disk)], b)] = lv.name
    return out


# and what a metadata text may differ in: the UUIDs, the times, and the program's path in the description (build.py runs a tool by its
# full path, replay.py by its name)
MASKS = ((rb'"[A-Za-z0-9]{6}(-[A-Za-z0-9]{4}){5}-[A-Za-z0-9]{6}"', b"UUID"), (rb"(creation_time = )\d+(\t# [^\n]*)?", rb"\1T"),
         (rb"(# Generated by LVM2 [^:]*): [^\n]*", rb"\1"), (rb"(Write(?:\[\d+\])? from |executing '|before )/\S*/", rb"\1"))


def texts(path, group):
    """Every metadata text on a disk outside the LVs, the old ones too: [(place, text with MASKS)]."""
    out = []
    with open(path, "rb") as f:
        head = f.read(1 << 20)
        f.seek(-(1 << 20), 2)
        areas = ((0, head), (f.tell(), f.read()))
    for base, area in areas:
        for m in re.finditer(rb"\0(" + group.encode() + rb" \{\nid = )", area):
            text = area[m.start(1):area.find(b"\0", m.start(1))]
            for pat, new in MASKS:
                text = re.sub(pat, new, text)
            out.append((base + m.start(1), text))
    return out


def rebuild(slug):
    shutil.rmtree(WORK, ignore_errors=True)
    old = disks_of(slug, WORK / "a")
    new = []
    (WORK / "b").mkdir()
    for p in sorted(Path(f"/root/corpus-replay-{slug}/{slug}").glob("*.dd")):
        new.append(WORK / "b" / p.name)
        subprocess.run(["cp", "--sparse=always", str(p), str(new[-1])], check=True)
    s = ld.Stack([ld.Disk(d) for d in old])
    own, where = owners(s, s.vgs["main"]), collections.defaultdict(list)
    for i, (x, y) in enumerate(zip(old, new)):
        with open(x, "rb") as f, open(y, "rb") as g:
            at = 0
            while True:
                p, q = f.read(1 << 20), g.read(1 << 20)
                if not p:
                    break
                if p != q:
                    for k in range(0, len(p), 4096):
                        if p[k:k + 4096] != q[k:k + 4096]:
                            b = (at + k) // 4096
                            where[own.get((i, b), "label and metadata areas" if b < 256 or b >= 24320 else "no LV")].append(
                                (i, b, sum(1 for c, d in zip(p[k:k + 4096], q[k:k + 4096]) if c != d)))
                at += len(p)
    views = [el.vm_job(d[0], ["view", "--opts", "reader", "--seed", slug], work=WORK, label="proof")["view"] for d in (old, new)]
    by = [{x["path"]: x for x in v} for v in views]
    bad = sorted(by[0]) != sorted(by[1])
    keys = collections.defaultdict(list)
    for p in by[0]:
        for k in by[0][p]:
            if by[0][p][k] != by[1].get(p, {}).get(k):
                keys[k].append(p)
    for k, ps in sorted(keys.items()):
        bad |= k not in MAY_DIFFER
        print(f"{'ok  ' if k in MAY_DIFFER else 'FAIL'} view key {k} differs on {len(ps)} line(s): {MAY_DIFFER.get(k, ps[:4])}")
        if k not in MAY_DIFFER:
            print("    ", str(by[0][ps[0]][k])[:300], "|", str(by[1][ps[0]][k])[:300])
    print(f"content of {sum(1 for x in views[0] if x['content'])} volumes: "
          f"{'equal' if 'content' not in keys and 'lvm:samples' not in keys else 'DIFFERENT'}")
    pairs = [(texts(x, "main"), texts(y, "main")) for x, y in zip(old, new)]
    n = sum(len(x) for x, _ in pairs)
    same = n and all([t for _, t in x] == [t for _, t in y] for x, y in pairs)
    bad |= not same
    print(f"{'ok  ' if same else 'FAIL'} {n} metadata texts, old ones included, equal once UUIDs, times and the program's path are masked")
    for name, blocks in sorted(where.items()):
        print(f"disk blocks that differ: {name}: {len(blocks)} (disk, block, bytes): {blocks[:6]}")
    return int(bool(bad))


if __name__ == "__main__":
    el.use("lvm")
    a = [x for x in sys.argv[1:] if x != "-v"]
    if not a or a[0] not in ("verdicts", "tally", "rebuild", "words", "edits", "reader", "ranges"):
        sys.exit(__doc__)
    failed = edits() if a[0] == "edits" else unwritten() if a[0] == "ranges" else reader() if a[0] == "reader" else kernel() + layers() if a[0] == "words" else verdicts(a[1:]) if a[0] == "verdicts" else tally() if a[0] == "tally" else rebuild((a[1:] or [BASE])[0])
    shutil.rmtree(WORK, ignore_errors=True)
    sys.exit(1 if failed else 0)
