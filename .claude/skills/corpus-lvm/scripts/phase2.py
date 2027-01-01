"""LVM2 for the Phase 2 engine (tools/corpus/phase2/formats.py): volumes activated by lvm2 and never mounted, a view of LVs, volume
groups and physical volumes with the content hash of each LV, and the checkers of rules.md section 3 run in the VM.

View paths: an LV is /<vg>/<lv> (hidden sub-LVs too, their content null), a volume group /<vg>, the disk $IMG<N> is /@pv<N> ('@' is
no character of an LVM name). A case's own volumes are named after it, in small letters without `LVM-`: LV or VG `snap-014`, or
`snap-014.<more>` where it needs several (names_case). A case without a volume of its own is a state of the group or the PV: every LV
of the disks answers for it.
"""
import errno
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import formats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lvmctl  # noqa: E402
sys.path.append(str(HERE.parents[3] / "tools" / "corpus" / "common"))
import lvmdisk  # noqa: E402
import tally_lvm  # noqa: E402
ETC = HERE / "etc"
CTL = [sys.executable, str(HERE / "lvmctl.py")]
HASH_LIMIT = 4 << 30        # an LV larger than this is not hashed whole: `lvm:samples`
READ_LIMIT = 1 << 40        # an LV larger than this is not read to its end: the reader run's nine samples, the last one at the end, are its read
SAMPLE = 1 << 16
SAMPLE_FROM = 1 << 30

# ---- the kernel log ----------------------------------------------------------------------------------------------------------------
# Lines of device-mapper, dm-vdo and md are problems unless their message is informational in the source (etc/kernel-log.tsv) or one
# of these, which sound volumes bring.
SOUND = (
    "%s (%d) used greatest stack depth: %lu bytes left",   # a debug figure of the kernel (kernel/exit.c:867)
    "Data device (%pg) %s: Disabling discard passdown.",
    "Origin device (%pg) %s: Disabling discard passdown.",
    "You have created a cache device with a lot of individual cache blocks (%llu)",
    "reached low water mark",
    "ignoring discards_supported",
    "md: async del_gendisk mode",
    # every new bitmap is made stale (md-bitmap.c:1382); one that really lags logs `(a < b) -- forcing full recovery` first (:927),
    # which stays a problem
    "%s: bitmap file is out of date, doing full recovery",
    "raid456 discard support disabled due to discard_zeroes_data uncertainty.",   # every raid4/5/6 table (dm-raid.c:2988)
    "Set dm-raid.devices_handle_discard_safely=Y to override.",
    "creating index: %s",                    # vdo_log_info("%s: %s") of index-session.c
    "loading index: %s",
    "loading or rebuilding index: %s",
    # the notice of every volume that was not stopped cleanly: its journal is replayed, as a filesystem's log (dm-vdo/repair.c:1714)
    "Device was dirty, rebuilding reference counts",
)


# Not among them: "not clean -- starting background reconstruction" of md is the replay of an array's log, which corpus-build's rule for
# KERNEL_PROBLEMS leaves out; every new array says it too.
# Messages the source prints as information that say a volume has lost something: a read or a member, or its write mode.
LOST = (
    r"Buffer I/O error on dev dm-\d+",                                                              # a read of a volume (fs/buffer.c)
    r"device-mapper: (?:thin|cache): .*switching (?:pool|cache) to (?:read-only|fail|out-of-data)",   # dm-thin.c:317, dm-cache-target.c:871
    r"md/raid[^ ]*: .*active with (\d+) out of (?!\1 )\d+ ",                                        # raid1.c:3247, raid10.c:4071, raid5.c:8223
    r"md/raid[^ ]*: .*(?:read error corrected|read correction write failed|unable to read back corrected|failing drive|"
    r"redirecting sector|recovery aborted due to read error)",
    r"md/[^ ]*: .*(?:Failing raid device|Raid device exceeded read_error)",                           # raid1-10.c:212
    r"device-mapper: raid: Faulty .* has readable super block",                                       # dm-raid.c:3899
    r"vdo\S*[: ].*(?:Read-only rebuild aborted|save index failed|index target state to error|compressed fragment error|lz4 error|"
    r"mapping (?:internal )?status code|Invalid (?:advice|physical block number) from deduplication)",
)


def message_pattern(fmt):
    """A regex of the kernel lines a format string of the source gives."""
    out = []
    for part in re.split(r"(%[-+ #0-9.*]*(?:hh|h|ll|l|z|t)?[a-zA-Z](?:[A-Za-z]*(?<=pg)|V)?|%%|\\[nt\"\\])", fmt):
        if part.startswith("%") and part != "%%":
            out.append(".*")
        elif part.startswith("\\"):
            out.append(".*")
        else:
            out.append(re.escape(part))
    return "".join(out)


def kernel_problems():
    ok = []
    for line in (ETC / "kernel-log.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        level, fmt, _ = line.split("\t")
        if level == "info" and len(re.sub(r"%[-0-9.*lhz]*[a-zA-Z]+|\W", "", fmt)) >= 6:
            ok.append(message_pattern(fmt))
    ok += [message_pattern(s) for s in SOUND]
    ok += [r"md: \w+: [\w -]+ (?:done|interrupted)\.", r"md: \w+ stopped\.", r"md: (?:bind|unbind)<"]
    prefix = r"(?:device-mapper: (?:[\w -]+: )?|vdo\S*(?: [\w-]+)?: |md/[^:]+:[^:]+: |md: |mdX: )"
    ok = "|".join(dict.fromkeys(ok))
    return rf"(?:\] |^)(?:(?=device-mapper: |vdo\S*[: ]|md/|md: |mdX: )(?!{prefix}?(?:[^ ]+: ){{0,2}}(?:{ok}))|{'|'.join(LOST)})"


# ---- the report fields ---------------------------------------------------------------------------------------------------------------
# (field, kind): what lvs, vgs and pvs print and the view keeps; fields that change with the time of the run (the kernel's device
# numbers, open counts, hit counters, sync progress) are left out
LV_FIELDS = (
    ("lv_uuid", "text"), ("lv_layout", "object"), ("lv_role", "object"), ("lv_parent", "text"), ("lv_permissions", "named"),
    ("lv_active", "named"), ("lv_allocation_policy", "named"), ("lv_fixed_minor", "named"), ("lv_major", "number"), ("lv_minor", "number"),
    ("lv_read_ahead", "text"), ("lv_skip_activation", "named"), ("lv_autoactivation", "named"), ("lv_when_full", "named"),
    ("lv_merging", "named"), ("lv_converting", "named"), ("lv_metadata_size", "number"), ("seg_count", "number"), ("origin", "text"),
    ("origin_size", "number"), ("pool_lv", "text"), ("data_lv", "text"), ("metadata_lv", "text"), ("mirror_log", "text"),
    ("move_pv", "text"), ("convert_lv", "text"), ("lv_tags", "object"), ("lv_profile", "text"), ("lv_time", "text"), ("lv_host", "text"),
    ("lv_health_status", "text"), ("lv_check_needed", "named"), ("lv_snapshot_invalid", "named"), ("data_percent", "text"),
    ("metadata_percent", "text"), ("cache_total_blocks", "number"), ("cache_used_blocks", "number"), ("vdo_operating_mode", "named"),
    ("vdo_compression_state", "named"), ("writecache_total_blocks", "number"))
SEG_FIELDS = (
    "segtype", "seg_start", "seg_size", "stripes", "data_stripes", "data_copies", "parity_chunks", "stripe_size", "region_size",
    "chunk_size", "reshape_len", "data_offset", "new_data_offset", "thin_count", "discards", "zero", "transaction_id", "thin_id",
    "cache_metadata_format", "cache_mode", "cache_policy", "cache_settings", "integrity_settings", "vdo_compression", "vdo_deduplication",
    "vdo_minimum_io_size", "vdo_block_map_cache_size", "vdo_block_map_era_length", "vdo_use_sparse_index", "vdo_index_memory_size",
    "vdo_slab_size", "vdo_ack_threads", "vdo_bio_threads", "vdo_bio_rotation", "vdo_cpu_threads", "vdo_hash_zone_threads",
    "vdo_logical_threads", "vdo_physical_threads", "vdo_max_discard", "vdo_header_size", "vdo_use_metadata_hints", "vdo_write_policy",
    "seg_tags", "seg_le_ranges", "seg_metadata_le_ranges")
VG_FIELDS = (
    ("vg_uuid", "text"), ("vg_permissions", "named"), ("vg_extendable", "named"), ("vg_exported", "named"), ("vg_autoactivation", "named"),
    ("vg_partial", "named"), ("vg_allocation_policy", "named"), ("vg_clustered", "named"), ("vg_shared", "named"), ("vg_systemid", "text"),
    ("vg_lock_type", "named"), ("vg_lock_args", "text"), ("vg_pr", "text"), ("vg_extent_size", "number"), ("vg_extent_count", "number"),
    ("vg_free_count", "number"), ("max_lv", "number"), ("max_pv", "number"), ("pv_count", "number"), ("vg_missing_pv_count", "number"),
    ("lv_count", "number"), ("vg_seqno", "number"), ("vg_tags", "object"), ("vg_profile", "text"), ("vg_mda_count", "number"),
    ("vg_mda_used_count", "number"), ("vg_mda_copies", "text"))
PV_FIELDS = (
    ("pv_uuid", "text"), ("dev_size", "number"), ("pv_mda_size", "number"), ("pv_ext_vsn", "number"), ("pe_start", "number"),
    ("pv_size", "number"), ("pv_allocatable", "named"), ("pv_exported", "named"), ("pv_missing", "named"), ("pv_pe_count", "number"),
    ("pv_pe_alloc_count", "number"), ("pv_tags", "object"), ("pv_mda_count", "number"), ("pv_mda_used_count", "number"),
    ("pv_ba_start", "number"), ("pv_ba_size", "number"), ("pv_in_use", "named"), ("pv_duplicate", "named"))
LISTS = {"lv_layout", "lv_role", "lv_tags", "vg_tags", "pv_tags", "seg_tags", "seg_le_ranges", "seg_metadata_le_ranges", "cache_settings",
         "integrity_settings"}


def device_size(row):
    """The size of an LV's device: the device's own where it is active, since lvs takes a reshape_count off the size of any segment type
    (lvm2:lib/report/report.c:2402) and the target only that of a raid one (lib/activate/dev_manager.c:422); else from its lvs row. lv_size of
    an old snapshot is its store's: the device is as large as the origin."""
    node = Path("/dev/mapper") / (f"{row['vg_name']}".replace("-", "--") + "-" + row["lv_name"].strip("[]").replace("-", "--"))
    # a node can outlive its device, and its number belong to another one by then (a table that the driver refused)
    if row["vg_name"] and node.exists() and any(p.read_text().strip() == node.name for p in Path("/sys/block").glob("dm-*/dm/name")
                                                if p.parent.parent.name == node.resolve().name or (p.parent.parent / "dev").read_text().strip()
                                                == "{}:{}".format(os.major(node.stat().st_rdev), os.minor(node.stat().st_rdev))):
        fd = os.open(node, os.O_RDONLY)
        try:
            return os.lseek(fd, 0, os.SEEK_END)
        finally:
            os.close(fd)
    return number(row["origin_size"] if row["lv_attr"][:1] in ("s", "S") else row["lv_size"])


def read_only(node, pool=False):
    """Whether an active volume takes no writes: its device has the read-only flag, or it is, or stands on, a thin pool or cache whose
    status line says `ro` (linux:drivers/md/dm-thin.c:3998, drivers/md/dm-cache-target.c:3252), or on a VDO pool in the mode `read-only`. The flag is read, not tried: the kernel
    lets a read-only device be opened for writing and fails each write (linux:block/fops.c:738). A thin pool's own device always has the
    flag (lvm2:lib/activate/dev_manager.c:91 read_only_lv), so of a pool only the status counts."""
    number = os.stat(node).st_rdev
    own = Path(f"/sys/dev/block/{os.major(number)}:{os.minor(number)}").resolve()
    if not pool and (own / "ro").read_text().strip() == "1":
        return True
    todo, seen = [own.name], set()
    while todo:
        dev = todo.pop()
        if dev in seen or not dev.startswith("dm-"):
            continue
        seen.add(dev)
        name = Path(f"/sys/block/{dev}/dm/name").read_text().strip()
        for line in subprocess.run(["dmsetup", "status", "--noflush", name], capture_output=True, text=True, check=True).stdout.splitlines():
            f = line.split()
            if len(f) > 3 and f[2] in ("thin-pool", "cache") and "ro" in f[3:] or len(f) > 4 and f[2] == "vdo" and f[4] == "read-only":
                return True
        todo += os.listdir(f"/sys/block/{dev}/slaves")
    return False


def registry():
    src = {}
    for line in (ETC / "report-fields.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        f, _, text, at = line.split("\t")
        src[f] = (text, at)
    out = {}
    for command, fields in (("lvs", LV_FIELDS), ("vgs", VG_FIELDS), ("pvs", PV_FIELDS)):
        what = {"lvs": "LV line", "vgs": "Volume group line", "pvs": "PV line"}[command]
        for f, kind in fields:
            enc = {"number": "`--units b --nosuffix`, sizes in bytes", "object": "list, empty when none"}.get(kind, "lvm2's word")
            out[f"lvm:{f}"] = (f"{what}: {src[f][0]} (`{command} -o {f}`, lvm2:{src[f][1]})".replace("|", "/"), kind, enc, "reader")
    out["lvm:lv_check_needed"] = (
        f"LV line: whether the kernel's status of a thin pool or a cache says needs_check (`lvs -o lv_check_needed`, lvm2:"
        f"{src['lv_check_needed'][1]}). Null also where the flag is on the disk: lvm2 runs `thin_check` or `cache_check` with "
        "--clear-needs-check-flag before it activates the volume (lvm2:lib/config/defaults.h:110), so the kernel never sees a flag that "
        "stands alone", "named", "lvm2's word", "reader")
    out["lvm:lv_permissions"] = (
        f"LV line: whether the metadata lets the LV be written (`lvs -o lv_permissions`, lvm2:{src['lv_permissions'][1]}): writeable or "
        "read-only, lvm2's `read-only-override` (the view's own read-only activation) read as writeable; null on an inactive writeable LV",
        "named", "lvm2's word", "reader")
    out["lvm:segments"] = (
        "LV line: its segments in order, each with the `lvs` segment fields that have a value (`lvs -o " + ",".join(SEG_FIELDS[:4]) +
        ",...`, lvm2:lib/report/columns.h SEGS), sizes in bytes; a PV in `seg_le_ranges` is its view path", "object",
        "list of objects by field name", "reader")
    out["lvm:table"] = (
        "LV line: the device-mapper tables lvm2 loaded for it, its own and its layers' (`dmsetup table`), a device number written as the "
        "view path of the disk or the device-mapper name", "object", "object: layer suffix to list of table lines", "reader")
    out["lvm:unmerged"] = (
        "LV line, only of an origin that a thin snapshot waits to merge into: its content as the disks hold it, read by its own device ID "
        "before activation. `content` is the content after the merge, which lvm2 finishes when it activates the origin "
        "(lvm2:lib/activate/dev_manager.c:3800, tools/vgchange.c:74). A reader that does what lvm2 does returns `content`; one that never "
        "merges and shows the origin's own device returns this one, and lists the snapshot, whose content is `content`", "object",
        "{size, sha256}", "reader")
    out["lvm:unwritten"] = (
        "LV line, of an active LV: what lvm2 returns where nobody wrote. `zero`: by definition (a thin LV's unmapped blocks, a VDO volume's, a "
        "zero segment). `disk`: what the disk holds there, also after a removed LV, a new leg's sync or a reshape; a fixture's zeros in "
        "such a range come from the zeroed disk its build starts on (ranges.py)", "named", "`zero` or `disk`", "reader")
    out["lvm:readable"] = (
        "LV line: an LV with ranges the driver refuses to read: the ranges it does read, at 64 KiB granularity, and the SHA-256 of their "
        "bytes in order", "object", "{ranges: [[offset, length]], sha256}", "reader")
    out["lvm:samples"] = (
        "LV line: an LV above 1 GiB (above 4 GiB `content` is null): SHA-256 of 64 KiB at each of nine offsets spread over it", "object",
        "list of [offset, sha256]", "reader")
    out["lvm:warnings"] = (
        "Volume: the WARNING lines of `vgs`, `lvs` and `pvs` on the open volume, device names as view paths", "object", "list", "reader")
    return out


def view_path(path):
    import tally   # not in the VM's build runs
    return tally.plugin("lvm").view_path(path)


# ---- names ---------------------------------------------------------------------------------------------------------------------------

def tails(case):
    return tally_lvm.disk_names(case)


def names_case(name, case):
    """Whether an LV or VG name is `case`'s own: `snap-014`, or it with a suffix after `.` or `_`."""
    return any(name == t or name.startswith((t + ".", t + "_")) for t in tails(case))


def disk_paths(text):
    """/dev/vda -> /@pv0, in any text of a report."""
    return re.sub(r"/dev/vd([a-z])\b", lambda m: f"/@pv{ord(m[1]) - 97}", text)


def number(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def value(field, kind, v):
    v = v or ""
    if field in LISTS:
        return [disk_paths(x) for x in v.split(",") if x]
    if field == "lv_permissions" and v == "read-only-override":
        v = "writeable"   # lvm2's word for a writeable LV on a read-only device, which our own --ro view makes (lib/report/report.c:3871)
    if v in ("", "unknown") or kind == "number" and v == "-1":
        return None
    return number(v) if kind == "number" else disk_paths(v.strip("[]"))


SAID = re.compile(r"WARNING|Label for sector \d+ found at|Ignoring additional label")   # label.c:295-319 says two without the word
# WARNING lines of lvm2 that say nothing about what is on the disks
HARMLESS = re.compile(r"NOT backed up|Sum of all thin volume sizes|not turned on protection|You have not turned on|"
                      r"amount of free space in volume group|for thin pool .* exceeds|WARNING: (Pool|Thin) .*autoextend|"
                      r"Not using (lvmetad|device)|File descriptor|lvmpolld|WARNING: Running as a non-root|"
                      r"Maximum(?: supported)? pool metadata size|combining activation change|"
                      r"locking_type|VDO .*minimum required|might be wiped")


# vgck does not look at a group that another host owns, that is exported, or that needs a lock manager
NOT_OURS = re.compile(r"Volume group \S+ is exported|Cannot access VG \S+ (?:with|due to)|with lock type")


class Lvm(formats.Format):
    PACKAGES = ("lvm2", "thin-provisioning-tools", "vdo")
    TAGS = {"lvm2": "v{}"}
    READERS = {"pvck": {"reader": "lvm2"}}                  # named by its package: PACKAGES has more than one
    NO_MOUNT = True
    CONTENT_STREAM = 2
    READER_OPTIONS = ("reader",)     # no option of lvm2: it tells open_commands the run apart from a build's
    CASE_FOLDERS = False
    OBJECT_NUMBERS = False
    VOLUME_RECOUNTED = ("lvm:warnings",)      # a repair that ends a warning loses nothing; the name and the UUID of the group count
    KERNEL_PROBLEMS = kernel_problems()
    REGISTRY = registry()
    IN_VM = ("dump", "check")
    VM_ENV = {"LVM_SYSTEM_DIR": str(ETC), "LVM_SUPPRESS_FD_WARNINGS": "1", "TZ": "UTC", "DM_DISABLE_UDEV": "1"}
    STEP_TOOLS = ("pvcreate", "pvremove", "pvresize", "pvchange", "pvmove", "pvck", "vgcreate", "vgremove", "vgchange", "vgextend", "vgreduce",
                  "vgrename", "vgconvert", "vgsplit", "vgmerge", "vgexport", "vgimport", "vgcfgbackup", "vgcfgrestore", "vgck", "vgimportclone",
                  "lvcreate", "lvremove", "lvchange", "lvextend", "lvreduce", "lvresize", "lvrename", "lvconvert", "thin_restore", "thin_dump",
                  "thin_repair", "thin_metadata_pack", "thin_metadata_unpack", "cache_restore", "cache_dump", "cache_repair",
                  "cache_writeback", "vdoformat", "vdoforcerebuild", "dmsetup", "blkdiscard", "blockdev", "dd", "cp", "true")
    HOST_TOOLS = ("truncate",)

    def host_argv(self, el, argv, step, img):
        """`$LVMEDIT IMG... -- EDIT...`: lvmedit.py on the unmounted disks (field edits by structure name, checksums on request)."""
        if argv[0] != "$LVMEDIT":
            return None
        return [sys.executable, str(HERE / "lvmedit.py")] + list(argv[1:])

    # ---- what the steps wrote -----------------------------------------------------------------------------------------------------

    origin_of = {}      # {snapshot: its origin} of the lvcreate commands seen, for a later merge

    def content_steps(self, argv):
        """The writes of ops.py, and the lvm2 commands that give an LV another one's content or take it away. An LV's size is not worked
        out: view() takes the bytes behind the last write for zeros, and compares them as such."""
        tool, args = Path(argv[0]).name, [str(a) for a in argv[1:]]
        path = lambda x: "/" + re.sub(r"^/dev/", "", x)  # noqa: E731
        if tool in ("$OPS", "ops.py"):
            opt = {a: b for a, b in zip(args, args[1:]) if a.startswith("--")}
            at = [tuple(int(n) for n in a.split(":")) for a in args[2:] if re.fullmatch(r"\d+:\d+", a)]
            if args[0] in ("write", "discard", "fill") and args[1].startswith("/dev/mapper/"):      # a set of LVs that dmsetup made: no LV
                return []
            if args[0] == "write" and "--at" in opt:      # a cache's data before it is one: the design's `content` says what the cached LV reads as
                return []
            if args[0] == "write":
                return [("write", path(args[1]), at, {"stream": int(opt.get("--stream", 1)), "seed": opt["--seed"], "identity": opt["--identity"]})]
            if args[0] == "discard":
                return [("zero", path(args[1]), at)]
            if args[0] == "fill":
                n = int(opt["--byte"], 0)
                if "--step" in args:
                    return [("byte", path(args[1]), [(x, 4096)], (n + (x - o) // 4096) % 256, f"the byte 0x{(n + (x - o) // 4096) % 256:02x}, repeated")
                            for o, k in at for x in range(o, o + k, 4096)]
                return [("byte", path(args[1]), at, n, f"the byte 0x{n:02x}, repeated")]
            return []
        if tool in ("$LVMEDIT", "lvmedit.py"):      # an LV or a group that gets another name in the text
            out = []
            for a in args:
                m = re.fullmatch(r"text:([^/:]+)/logical_volumes: *(\S+) \{ => (\S+) \{", a)
                g = re.fullmatch(r"text:([^/:]+)/: *(\S+) \{ => (\S+) \{", a)
                if m:
                    out.append(("move", f"/{m[1]}/{m[2]}", f"/{m[1]}/{m[3]}"))
                elif g:
                    out.append(("move", f"/{g[2]}", f"/{g[3]}"))
            return out
        if not re.fullmatch(r"(lv|vg)(create|remove|rename|convert)", tool):
            return []
        flags = {"-s", "--snapshot", "-y", "-qq", "-q", "--merge", "--mergethin", "--mergesnapshot", "--yes", "-f", "--trackchanges"}
        names = [a for n, a in enumerate(args) if not a.startswith("-") and not a.startswith("/dev/vd")
                 and (n == 0 or not args[n - 1].startswith("-") or args[n - 1] in flags or re.fullmatch(r"-[A-Za-z]{2,}", args[n - 1]))]
        given = next((b for a, b in zip(args, args[1:]) if a in ("-n", "--name")), None)
        lv = next((a for a in names if "/" in re.sub(r"^/dev/", "", a)), None)
        if tool == "lvcreate" and {"-s", "--snapshot"} & set(args) and given and lv:
            snap = path(f"{path(lv)[1:].split('/')[0]}/{given.split('/')[-1]}")
            self.origin_of[snap] = path(lv)
            return [("copy", path(lv), snap)]
        if tool in ("lvremove", "vgremove"):
            return [("remove", path(a)) for a in names]
        if tool in ("lvrename", "vgrename") and len(names) > 1:
            old, new = (names[0], names[1]) if "/" in names[0] or tool == "vgrename" else (f"{names[0]}/{names[1]}", names[2])
            return [("move", path(old), path(new if "/" in new or tool == "vgrename" else f"{path(old)[1:].split('/')[0]}/{new}"))]
        if tool == "lvconvert" and lv:
            group = path(lv)[1:].split("/")[0]
            if {"--merge", "--mergethin", "--mergesnapshot"} & set(args) and path(lv) in self.origin_of:
                return [("copy", path(lv), self.origin_of[path(lv)]), ("remove", path(lv))]      # done at the latest by the next activation
            made = next((b for a, b in zip(args, args[1:]) if a in ("--originname",)), given if "--splitmirrors" in args else None)
            if made:
                return [("copy", path(lv), f"/{group}/{made.split('/')[-1]}")]
        return []

    @staticmethod
    def placed(vm, path, node, size):
        """{"ranges"} of an LV (vm.ranges_of). The log says what was written, not how large lvm2 made the LV: the rest must be zeros."""
        want = vm.CONTENTS.get("files", {}).get(path)
        if want and want["size"] < size:
            r, more = want["ranges"], size - want["size"]
            if r and r[-1]["kind"] == "zero":
                r[-1]["length"] += more
            else:
                r.append({"offset": want["size"], "length": more, "kind": "zero"})
            want["size"] = size
        return vm.ranges_of(path, str(node), size)

    # ---- open, close ---------------------------------------------------------------------------------------------------------------

    def view_options(self, mount):
        return ["ro"]

    def open_commands(self, dev, mnt, mtype, options):
        """A build: a plain vgchange, so its log holds nothing of ours. The view and the reader run activate what comes up (lvmctl.py)
        and leave it to the view's lines and to read_case to say what did not. The boot that reads one case alone (observe.py, after a
        kernel line in the shared one) starts only the volumes named after it, so a neighbour's lines are not its own."""
        if "ro" in options or "reader" in options:
            argv = sys.argv
            cases = [b for a, b in zip(argv, argv[1:]) if a == "--case"] if "read" in argv else []
            return [CTL + ["open", "--reader"] + (["--ro"] if "ro" in options else []) + (["--only", tails(cases[0])[0]] if len(cases) == 1 else [])]
        return [CTL + ["open"]] if self.old_writer() else [["vgchange", "-qq", "-a", "y"]]

    def close_commands(self, dev, mnt):
        return [CTL + ["close"]] if self.old_writer() else [["vgchange", "-qq", "-a", "n"]]

    @staticmethod
    def old_writer():
        """Whether an older lvm2 writes the fixture (vmjob.py's `--writer`). Its volumes are then opened and closed by the pinned one:
        2.00.15 fails when there is no group yet, and has no `-q`. Neither writes to the disks."""
        return any(a.startswith("lvm2=") for a in sys.argv)

    def writer_env(self, prefixes):
        return {"LVM_SYSTEM_DIR": str(ETC / "old")} if "lvm2" in prefixes else {}

    # ---- the view ------------------------------------------------------------------------------------------------------------------

    def report(self, command, fields, *args):
        r = subprocess.run([command, "--reportformat", "json", "--units", "b", "--nosuffix", "-o", ",".join(fields), *args],
                           capture_output=True, text=True, errors="replace")
        try:
            rows = [x for rep in json.loads(r.stdout)["report"] for k, v in rep.items() if isinstance(v, list) for x in v]
        except (ValueError, KeyError):
            rows = []
        # a JSON report leaves lvm2's warnings out altogether: they are on stderr of the plain one only
        plain = subprocess.run([command, "-o", ",".join(fields), *args], capture_output=True, text=True, errors="replace")
        return rows, [x.strip() for x in plain.stderr.splitlines() if SAID.search(x) and not HARMLESS.search(x)], r

    def lvs(self, *args):
        """{(vg, lv): its rows, one per segment} of every LV, hidden ones too, and the warnings."""
        fields = ["vg_name", "lv_name", "lv_size", "lv_attr", "lv_dm_path"] + [f for f, _ in LV_FIELDS] + list(SEG_FIELDS)
        rows, warnings, _ = self.report("lvs", fields, "-a", *args)
        # lvm2 leaves the whole row out when it can't print one field: the use of a snapshot whose highest chunk is past what
        # dm_make_percent holds (lvm2:libdm/libdm-report.c:2724) is such a one. Those rows come without the percentages.
        have = {(x["vg_name"], x["lv_name"]) for x in rows}
        names, _, _ = self.report("lvs", ["vg_name", "lv_name"], "-a", *args)
        if any((x["vg_name"], x["lv_name"]) not in have for x in names):
            plain, _, _ = self.report("lvs", [f for f in fields if not f.endswith("_percent")], "-a", *args)
            rows += [x for x in plain if (x["vg_name"], x["lv_name"]) not in have]
        out = {}
        for x in rows:
            out.setdefault((x["vg_name"], x["lv_name"].strip("[]")), []).append(x)
        return out, warnings

    def tables(self):
        """{dm name: [table lines]}, device numbers as names."""
        names = {}
        for p in Path("/sys/block").iterdir():
            if (p / "dev").exists():
                num = (p / "dev").read_text().strip()
                dm = p / "dm" / "name"
                names[num] = dm.read_text().strip() if dm.exists() else disk_paths(f"/dev/{p.name}")
        out = {}
        for line in subprocess.run(["dmsetup", "table"], capture_output=True, text=True).stdout.splitlines():
            name, _, rest = line.partition(": ")
            if rest:
                out.setdefault(name, []).append(re.sub(r"\b\d+:\d+\b", lambda m: names.get(m[0], m[0]), rest))
        return out

    def content(self, node, size, line, tick=lambda: None):
        """`content` and the range keys of an active LV. `tick` tells the engine's watch that the read goes on."""
        if size > SAMPLE_FROM:   # the second oracle hashes no LV above it, and compares these
            samples = []
            with open(node, "rb", buffering=0) as f:
                for i in range(9):
                    at = min(size - SAMPLE, size * i // 8 // SAMPLE * SAMPLE)
                    f.seek(at)
                    samples.append([at, hashlib.sha256(f.read(SAMPLE)).hexdigest()])
            line["lvm:samples"] = samples
        if size > HASH_LIMIT:
            return
        h, ranges, at, bad = hashlib.sha256(), [], 0, None
        fd = os.open(node, os.O_RDONLY)
        try:
            while at < size:
                n = min(1 << 20, size - at)
                try:
                    b = os.pread(fd, n, at)
                    if len(b) != n:
                        raise OSError(5, "short read")
                    pieces = [(at, b)]
                except OSError as e:
                    pieces, bad = [], e
                    for o in range(at, at + n, SAMPLE):
                        tick()
                        k = min(SAMPLE, size - o)
                        try:
                            b = os.pread(fd, k, o)
                            if len(b) == k:
                                pieces.append((o, b))
                        except OSError:
                            pass
                for o, b in pieces:
                    h.update(b)
                    if ranges and sum(ranges[-1]) == o:
                        ranges[-1][1] += len(b)
                    else:
                        ranges.append([o, len(b)])
                at += n
                tick()
        finally:
            os.close(fd)
        if bad is None:
            line["content"] = {"sha256": h.hexdigest(), "holes": []}
        else:
            line["errors"] = {"read": errno.errorcode.get(bad.errno, str(bad.errno))}
            line["lvm:readable"] = {"ranges": ranges, "sha256": h.hexdigest()}

    def place(self, vm, line, node, size):
        """The ranges of an LV that was read whole. A RAID reads from one leg or another and does not try the other after every kind of error
        (a leg whose dm-integrity did not start), so this second reading may fail where the first did not: then the LV is one that does
        not read, with what a third reading gets. Any other error than EIO is ours."""
        try:
            line["content"].update(self.placed(vm, line["path"], node, size))
        except OSError as e:
            if e.errno != errno.EIO:
                raise
            again = {}
            self.content(node, size, again, vm.tick)
            line["content"], line["errors"] = None, {"read": "EIO"}
            line["lvm:readable"] = again.get("lvm:readable") or {"ranges": [[0, size]], "sha256": again["content"]["sha256"]}

    def view(self, vm, seed):
        lvmctl.reader_host()
        keys = [f"lvm:{f}" for f, _ in LV_FIELDS + VG_FIELDS + PV_FIELDS] + ["lvm:segments", "lvm:table", "lvm:readable", "lvm:samples", "lvm:unmerged", "lvm:unwritten"]
        blank = dict.fromkeys(keys)
        lines = []
        lvs, warnings = self.lvs()
        tables = self.tables()
        kept = Path("/run/lvm-unmerged.json")   # lvmctl.py open --ro
        unmerged = json.loads(kept.read_text(encoding="utf-8")) if kept.is_file() else {}
        for (vg, lv), rows in lvs.items():
            x = rows[0]
            size = device_size(x)
            line = {"path": f"/{vg}/{lv}", "type": "blockdev", "size": size, "content": None, "category": "ordinary", "errors": None, **blank}
            line.update({f"lvm:{f}": value(f, k, x.get(f)) for f, k in LV_FIELDS})
            line["lvm:segments"] = [{f: v for f in SEG_FIELDS for v in [value(f, "text", r.get(f))] if v not in (None, [], "")} for r in rows]
            for s in line["lvm:segments"]:
                s.update({f: int(v) for f, v in s.items() if isinstance(v, str) and re.fullmatch(r"\d{1,15}", v)})
            base = f"{vg.replace('-', '--')}-{lv.replace('-', '--')}"
            layers = {n[len(base):].lstrip("-"): t for n, t in tables.items() if n == base or re.fullmatch(re.escape(base) + r"-[a-z]+", n)}
            line["lvm:table"] = layers or None
            node = Path("/dev/mapper") / base
            pool = {r["segtype"] for r in rows} & {"thin-pool", "cache-pool", "vdo-pool"}
            if not pool and not x["lv_name"].startswith("[") and line["lvm:lv_active"] and node.exists() and size:
                try:
                    vm.access(line["path"], "read", self.content, node, size, line, vm.tick)
                except vm.NotAgain as e:
                    line["errors"] = {"read": e.said}
                if line["content"]:
                    self.place(vm, line, node, size)
                line["lvm:unwritten"] = "zero" if {r["segtype"] for r in rows} <= {"thin", "vdo", "zero"} else "disk"
            if line["path"] in unmerged:
                line["lvm:unmerged"] = unmerged[line["path"]]
            lines.append(line)
        vgs, w, _ = self.report("vgs", ["vg_name", "vg_size"] + [f for f, _ in VG_FIELDS])
        warnings += w
        for x in vgs:
            line = {"path": f"/{x['vg_name']}", "type": "dir", "size": number(x["vg_size"]), "content": None, "category": "ordinary",
                    "errors": None, **blank}
            line.update({f"lvm:{f}": value(f, k, x.get(f)) for f, k in VG_FIELDS})
            lines.append(line)
        pvs, w, _ = self.report("pvs", ["pv_name", "vg_name"] + [f for f, _ in PV_FIELDS], "-a")
        warnings += w
        for x in pvs:
            if not re.fullmatch(r"/dev/vd[a-z]", x["pv_name"]):
                continue   # a missing PV is `[unknown]`: the group's vg_missing_pv_count says it
            line = {"path": disk_paths(x["pv_name"]), "type": "blockdev", "size": number(x["dev_size"]), "content": None, "category": "ordinary",
                    "errors": None, **blank}
            line.update({f"lvm:{f}": value(f, k, x.get(f)) for f, k in PV_FIELDS})
            lines.append(line)
        one = vgs[0] if len(vgs) == 1 else {}
        return lines, {"label": one.get("vg_name"), "uuid": one.get("vg_uuid"), "lvm:warnings": sorted({disk_paths(x) for x in warnings})}

    # ---- the reader's word ---------------------------------------------------------------------------------------------------------

    def read_case(self, vm, case):
        """refuses: no volume group, or an LV of the case that does not come up; error-on-access: a read of it fails (OSError);
        read-only-only: a volume of the case takes no writes (its own permission, or a pool or cache that the kernel holds
        read-only); goes-read-only: only after the read; warn-continue: lvm2 warns about the group's metadata; else reads-as-valid."""
        lvmctl.reader_host()
        lvs, warnings = self.lvs()
        vgs, w, _ = self.report("vgs", ["vg_name"])
        pvs, on_pvs, _ = self.report("pvs", ["pv_name", "vg_name"])     # only pvs warns about a PV that no group lists (metadata.c:3282)
        own = {k: r for k, r in lvs.items() if names_case(k[1], case) or names_case(k[0], case)}
        own_vg = {x["vg_name"] for x in vgs if names_case(x["vg_name"], case)}
        shown = {k: r for k, r in (own or ({} if own_vg else lvs)).items() if not r[0]["lv_name"].startswith("[")}
        if not vgs and not pvs:
            return "refuses"
        if own and not shown:
            shown = {k: r for k, r in lvs.items() if k[0] in {g for g, _ in own} and not r[0]["lv_name"].startswith("[")}
        # whose state is the case's: its volume of exactly that name, else all it has; without one of its own, every volume must be read-only
        name = tails(case)[0]
        main = [k for k in shown if own and k[1] == name] or list(shown)
        first, last = [], []
        for (vg, lv), rows in sorted(shown.items()):
            types = {r["segtype"] for r in rows}
            if "cache-pool" in types:
                continue   # lvm2 never activates one by itself
            if "vdo-pool" in types:   # lvs has no lv_active of it: its layer's device tells
                if not Path(f"/dev/mapper/{vg.replace('-', '--')}-{lv.replace('-', '--')}-vpool").exists():
                    return "refuses"
                continue
            if not rows[0]["lv_active"]:
                if types == {"cache"} and lv.endswith("_corig") and (vg, lv.removesuffix("_corig")) in lvs and \
                        rows[0]["origin"].strip("[]") in ("", lv.removesuffix("_corig")):   # lvs names no origin of it (lvm2:lib/metadata/lv.c:679)
                    continue   # an uncache cut before its last commit: lvm2 adds no device for the old cache, and the LV has the data
                return "refuses"
            node = Path("/dev/mapper") / f"{vg.replace('-', '--')}-{lv.replace('-', '--')}"
            if not node.exists() and any(k[0] != vg and r[0]["lv_uuid"] == rows[0]["lv_uuid"] and r[0]["lv_active"] and
                                         Path("/dev/mapper", "-".join(x.replace("-", "--") for x in k)).exists() for k, r in lvs.items()):
                continue   # a copy with the same IDs: both have one device ID, and the one activated last took the device over
            if not node.exists() or Path(f"/sys/class/block/{node.resolve().name}/size").read_text().strip() == "0":
                return "refuses"      # lvm2 leaves the device when the kernel refuses to resume its table: active in `lvs`, without a node or a sector
            if (vg, lv) in main:
                first.append(read_only(node, pool="thin-pool" in types))
            if "thin-pool" in types:
                continue
            size = device_size(rows[0])
            for _ in range(2 if any(t.startswith("raid") or t == "mirror" for t in types) else 1):   # each leg gets its turn: place()
                line = {}
                vm.access(f"/{vg}/{lv}", "read", self.content, node, size, line, vm.tick)      # NotAgain is an OSError: error-on-access
                if line.get("errors"):
                    raise OSError(5, f"{vg}/{lv}")
            if HASH_LIMIT < size <= READ_LIMIT:   # too large to hash twice, but a case's volume is read to its end; above READ_LIMIT the samples stand for it
                with open(node, "rb", buffering=0) as f:
                    left = size
                    while left:
                        got = len(f.read(min(left, 4 << 20)))
                        if not got:
                            raise OSError(5, f"{vg}/{lv} ends {left} bytes early")
                        left -= got
            if (vg, lv) in main:
                last.append(read_only(node))
        some = any if own else all
        word = "read-only-only" if first and some(first) else "goes-read-only" if last and some(last) else None
        if not word and own and self.repaired(main):
            return "uses-redundant-copy", ["warn-continue"]
        groups = {k[0] for k in own} | own_vg
        disks = {x["pv_name"] for x in pvs if x["vg_name"] in groups}
        others = {x["pv_name"] for x in pvs} - disks
        if not groups and self.facts is None:      # in the VM nobody has read the disks yet
            sys.path.append(str(HERE.parents[3] / "tools" / "corpus" / "common"))
            import tally
            nodes = sorted(str(p) for p in Path("/dev").glob("vd?"))
            self.facts = tally.file_facts(tally.plugin("lvm"), nodes[0], [(p, "pv") for p in nodes[1:]])
        orphans = {p for p in self.rule_paths(case) if p.startswith("/@")} if not groups else set()   # the case is about PVs without a group
        if case.split("-")[1] != "VAL" and not vgs:
            orphans = {disk_paths(x["pv_name"]) for x in pvs}      # the break hides the group: what pvs says of its disks is the word
        elif self.groups_of(orphans):
            orphans = set()
        of_groups = None
        for text in dict.fromkeys(warnings + w + (on_pvs if orphans else [])):
            at = set(re.findall(r"/@pv\d+", disk_paths(text)))
            if orphans and at and not at & orphans:
                continue      # about another disk
            if orphans and not any(re.search(re.escape(d) + r"\b", disk_paths(text)) for d in orphans) and any(
                    re.search(rf"(?<![\w.+-]){re.escape(x['vg_name'])}(?![\w+-])", text) for x in vgs):
                continue      # about a group, which these PVs are not in
            named = {(g, v) for g, v in re.findall(r"([\w.+-]+)/\[?([\w.+-]+)", text) if (g, v.rstrip(".")) in lvs or g in {x["vg_name"] for x in vgs}}
            if own and named and not any((g, v.rstrip(".")) in own for g, v in named):
                continue      # it is about another LV
            if groups and not any(re.search(rf"(?<![\w.+-]){re.escape(g)}(?![\w+-])", text) for g in groups) and any(
                    re.search(rf"(?<![\w.+-]){re.escape(x['vg_name'])}(?![\w+-])", text) for x in vgs):
                continue      # about another group
            if groups and any(re.search(re.escape(d) + r"\b", text) for d in others) and not any(g in text for g in groups):
                continue
            if groups and not named and not at and not any(g in text for g in groups):     # it names nothing: what lvm2 says when asked for these groups alone
                if of_groups is None:
                    of_groups = {x for f in ("vgs", "lvs") for x in self.report(f, ["vg_name"], *sorted(groups))[1]}
                if text not in of_groups:
                    continue
            return (word, ["warn-continue", f"lvm2: {text}"]) if word else ("warn-continue", [f"lvm2: {text}"])
        return word or "reads-as-valid"

    # ---- the dump and the second oracle ---------------------------------------------------------------------------------------------

    def dump(self, el, img, others, numbers, cmdfile):
        """pvck's headers and metadata of every PV on the inactive disks, then the tables of the active groups and the pools' metadata."""
        lvmctl.reader_host()
        out = []

        def add(*argv, ok=False):
            r = el.run_tool(argv)
            out.append(f"$ {' '.join(argv)}\n" + "".join(x + "\n" for x in r["output"]) + (f"# exit {r['exit']}\n" if r["exit"] else ""))
            return r
        for d in [img] + [p for p, _ in others]:
            add("pvck", "--dump", "headers", *self.sector(d), str(d))
            add("pvck", "--dump", "metadata", *self.sector(d), str(d))
            add("pvck", "--dump", "metadata_search", *self.sector(d), str(d))
        for vg, lv, kind, part, _ in self.pools():
            with self.component(vg, lv, part=part) as node:
                if node:
                    if kind == "vdo-pool":
                        add("vdolistmetadata", node)
                    else:
                        add("thin_dump" if kind == "thin-pool" else "cache_dump", node)
        add("dmsetup", "ls")
        return "".join(out)

    def pools(self):
        """[(vg, the LV that holds the metadata, kind, the part of it as (first sector, sectors) or None for all, the pool)] of the thin,
        cache and VDO pools and of the cachevols, which hold the cache metadata in front of the cached data."""
        rows, _, _ = self.report("lvs", ["vg_name", "lv_name", "segtype", "metadata_lv", "data_lv", "pool_lv"], "-a")
        kind = {(x["vg_name"], x["lv_name"].strip("[]")): x["segtype"] for x in rows}
        out = []
        for x in rows:
            vg, lv, pool = x["vg_name"], x["lv_name"].strip("[]"), x["pool_lv"].strip("[]")
            if x["segtype"] in ("thin-pool", "cache-pool"):
                out.append((vg, x["metadata_lv"].strip("[]"), x["segtype"], None, lv))
            elif x["segtype"] == "vdo-pool":
                out.append((vg, x["data_lv"].strip("[]"), x["segtype"], None, lv))
            elif x["segtype"] == "cache" and kind.get((vg, pool)) != "cache-pool":
                out.append((vg, pool, "cachevol", self.cachevol_metadata(vg, pool), lv))
        return out

    @staticmethod
    def cachevol_metadata(vg, pool):
        """(metadata_start, metadata_len), in sectors, of the cache segment that uses the cachevol; no report field has them."""
        f = Path("/tmp/corpus-cachevol")
        subprocess.run(["vgcfgbackup", "-qq", "-f", str(f), vg], capture_output=True, check=True)
        for seg in re.findall(r"segment\d+ \{(.*?)\n\t*\}", f.read_text(encoding="utf-8", errors="replace"), re.S):
            if re.search(rf'cache_pool = "{re.escape(pool)}"', seg):
                return tuple(int(re.search(rf"{k} = (\d+)", seg)[1]) for k in ("metadata_start", "metadata_len"))
        raise RuntimeError(f"no cache segment of {vg} names {pool}")

    def component(self, vg, lv, write=False, part=None):
        """The hidden LV vg/lv activated on its own, as a context that gives its device or None. lvm2 activates a component read-only;
        with `write` the device is a second mapping of the same table, for a repair tool; with `part` a mapping of those sectors. lvm2
        activates no cachevol on its own (tools/lvchange.c:1671): its table comes from its segments."""
        mapper = lambda name: f"/dev/mapper/{name}"  # noqa: E731
        dm = lambda argv, text=None: subprocess.run(["dmsetup", *argv], input=text, capture_output=True, text=True)  # noqa: E731
        plug = self

        class Active:
            made = ()

            def __enter__(self):
                node = mapper(f"{vg.replace('-', '--')}-{lv.replace('-', '--')}")
                if part is None:
                    r = subprocess.run(["lvchange", "-qq", "-y", "-a", "y", f"{vg}/{lv}"], capture_output=True, text=True)
                    if r.returncode or not Path(node).exists():
                        return None
                    if not write:
                        return node
                    table = dm(["table", node]).stdout
                else:
                    table = plug.linear_table(vg, lv)
                    if not table or dm(["create", "corpus-whole"], table).returncode:
                        return None
                    self.made = ("corpus-whole",)
                    table = f"0 {part[1]} linear {mapper('corpus-whole')} {part[0]}\n"
                r = dm(["create", "corpus-repair"] + ([] if write else ["--readonly"]), table)
                if r.returncode:
                    self.__exit__()
                    if part is None:
                        raise RuntimeError(f"no second mapping of {vg}/{lv}: {r.stderr}")
                    return None
                self.made = ("corpus-repair", *self.made)
                return mapper("corpus-repair")

            def __exit__(self, *a):
                for name in self.made:
                    r = dm(["remove", "--retry", name])
                    if r.returncode:
                        raise RuntimeError(f"dmsetup remove {name}: {r.stderr}")
                self.made = ()
                if part is None:
                    subprocess.run(["lvchange", "-qq", "-a", "n", f"{vg}/{lv}"], capture_output=True)
        return Active()

    def linear_table(self, vg, lv):
        """The device-mapper table of an LV of linear segments, or '' when it has another kind."""
        rows, _, _ = self.report("lvs", ["segtype", "stripes", "seg_start", "seg_size", "seg_pe_ranges", "vg_extent_size"], "-a", f"{vg}/{lv}")
        pvs, _, _ = self.report("pvs", ["pv_name", "pe_start"])
        first = {x["pv_name"]: int(x["pe_start"]) // 512 for x in pvs}
        out = []
        for x in rows:
            m = re.fullmatch(r"(/dev/[^:]+):(\d+)-\d+", x["seg_pe_ranges"] or "")
            if x["segtype"] not in ("linear", "striped") or not m or m[1] not in first:
                return ""
            out.append(f"{int(x['seg_start']) // 512} {int(x['seg_size']) // 512} linear {m[1]} "
                       f"{first[m[1]] + int(m[2]) * int(x['vg_extent_size']) // 512}\n")
        return "".join(out)

    def oracle(self, lines, facts, volume):
        """Where the tally, read from the raw disks by our own code (lvmdisk.py), and the driver disagree: the LVs there are, sizes,
        UUIDs, segments, the content hash, the group's seqno and the PVs."""
        self.facts = facts
        view = {x["path"]: x for x in lines}
        out = []

        def differ(path, fact, v, d):
            if v != d:
                out.append({"path": path, "fact": fact, "view": v, "dump": d})
        seen = {}
        for o in facts["objects"]:
            seen.setdefault(view_path(o["path"]), []).append(o)
        for path, objs in seen.items():
            o, line = objs[0], view.get(path)
            if o.get("lvm:object") in ("lv", "vg") and line is None:
                if not o.get("lvm:lv.pseudo"):
                    out.append({"path": path, "fact": "listed", "view": None, "dump": o["lvm:object"]})
                continue
            if line is None:
                continue
            if o["lvm:object"] == "lv":
                differ(path, "size", line["size"], o.get("lvm:lv.size"))
                differ(path, "uuid", line["lvm:lv_uuid"], o.get("lvm:lv.id"))
                differ(path, "segments", line["lvm:seg_count"], len([x for x in objs if "lvm:seg.index" in x]) or None)
                if line.get("lvm:unmerged") or o.get("lvm:lv.sha256_unmerged"):
                    differ(path, "unmerged", (line.get("lvm:unmerged") or {}).get("sha256"), o.get("lvm:lv.sha256_unmerged"))
                if line["lvm:samples"] or line["content"]:   # what one reader has and the other has not is a difference too
                    if o.get("lvm:lv.sha256_none"):
                        differ(path, "content", "read", o["lvm:lv.sha256_none"])
                    elif line["lvm:samples"]:
                        differ(path, "samples", line["lvm:samples"], o.get("lvm:lv.samples"))
                    else:
                        differ(path, "content", line["content"]["sha256"], o.get("lvm:lv.sha256"))
            elif o["lvm:object"] == "vg":
                differ(path, "uuid", line["lvm:vg_uuid"], o.get("lvm:vg.id"))
                differ(path, "seqno", line["lvm:vg_seqno"], o.get("lvm:vg.seqno"))
                differ(path, "extent_size", line["lvm:vg_extent_size"], (o.get("lvm:vg.extent_size") or 0) * 512)
            elif o["lvm:object"] == "pv" and line["lvm:pv_uuid"]:
                differ(path, "uuid", line["lvm:pv_uuid"], o.get("lvm:pvh.uuid"))
        for path, line in view.items():
            if path not in seen and (line["lvm:lv_uuid"] or line["lvm:vg_uuid"]):
                out.append({"path": path, "fact": "listed", "view": "lv" if line["lvm:lv_uuid"] else "vg", "dump": None})
        return out

    def case_lines(self, lines, case, folder):
        """The case's own volumes, else those of the object its tally rule holds on, else every LV; of each only what a reader gets:
        its size, its content and its errors, or a group's and a PV's identity (a repair raises the seqno and may rename a pool's
        metadata LV without losing anything)."""
        by = {x["path"]: x for x in lines}
        own = [p for p in by if any(names_case(part, case) for part in p.split("/")[1:])]
        if not own:
            own = self.rule_paths(case)
            groups = {p for p in own if p.count("/") == 1 and not p.startswith("/@")}
            own = [p for p in by if p in own or any(p.startswith(g + "/") for g in groups)]
            if not [p for p in own if p.count("/") == 2 and by[p]["content"]]:
                own = list(by)   # a PV, a hidden sub-LV or an unknown place: every LV answers for it
        keep = ("path", "type", "content", "errors", "lvm:readable", "lvm:samples", "lvm:vg_uuid", "lvm:pv_uuid")
        out = []
        for p in own:
            x = by[p]
            if p.count("/") == 2 and "private" in (x["lvm:lv_role"] or []):
                continue
            out.append({**{k: x.get(k) for k in keep}, "size": x["size"] if p.count("/") == 2 else None})
        return sorted(out, key=lambda x: x["path"])   # the engine compares the lists, and only one of its two views comes sorted

    facts = None

    @staticmethod
    def repaired(lvs):
        """Whether dm-integrity found a bad block below one of the LVs, which all read without an error: the RAID above took another leg."""
        bad = set(re.findall(r"integrity: (dm-\d+): Checksum failed", subprocess.run(["dmesg"], capture_output=True, text=True, errors="replace").stdout))
        names = [n.read_text().strip() for n in (Path(f"/sys/block/{d}/dm/name") for d in bad) if n.exists()]
        return any(n.startswith(f"{vg.replace('-', '--')}-{lv.replace('-', '--')}_") for n in names for vg, lv in lvs)

    def rule_paths(self, case):
        import tally
        rule = tally.load_rules("lvm").get(case, ("-", ""))[0]
        if rule == "-" or not self.facts:
            return []
        where = tally.evaluate_all(tally.parse(rule), self.facts, tally.plugin("lvm").VOLUME_PREFIXES)
        return [] if where in (None, "volume") else list(dict.fromkeys(view_path(p) for p in where))

    # ---- the checkers --------------------------------------------------------------------------------------------------------------

    def check(self, el, img, others, volume):
        """rules.md section 3, one checker per layer: pvck on each PV, vgck on each group, thin_check and cache_check on each pool's
        metadata, vdoaudit on each VDO volume, all inactive; the repairs where one finds something, then the same checks again.
        `fixed` needs a repair that wrote and a second round that is clean. `state` is of everything that ran; `states` has each check's
        own ("pvck /@pv0", "vgck main", "thin-pool main/pool"), for case_state; null where lvm2 does not let this host check a group."""
        lvmctl.reader_host()
        disks = [str(img)] + [str(p) for p, _ in others]
        runs = []
        first = self.check_round(el, disks, runs)

        def states(last):
            out = {}
            for k in {**first, **last}:
                was, now = first.get(k, ""), last.get(k, first.get(k))
                name = f"pvck /@pv{disks.index(k[1])}" if k[0] == "pvck" else " ".join((k[0], "/".join(k[1:])))
                out[name] = None if now is None else "abort" if now == "abort" else "report-only" if now else "fixed" if was else "clean"
            return out
        if "abort" in first.values():
            return {"runs": runs, "state": "abort", "repaired": False, "states": states(first)}
        if not any(first.values()):
            return {"runs": runs, "state": "clean", "repaired": False, "states": states(first)}
        self.repair(el, disks, first, runs)
        last = self.check_round(el, disks, runs)
        state = "abort" if "abort" in last.values() else "report-only" if any(last.values()) else "fixed"
        return {"runs": runs, "state": state, "repaired": True, "states": states(last)}

    # which check reads the structure a fact comes from (rules.md section 3); a structure no checker reads is not listed
    CHECKED_BY = {**dict.fromkeys(("label", "pvh", "sig", "mda1", "mda2", "pv", "text", "vg", "lv", "seg"), "lvm2"),
                  **dict.fromkeys(("tsb", "tbt", "tdev", "dsm"), "thin-pool"), **dict.fromkeys(("csb", "cmap"), "cache"),
                  **dict.fromkeys(("geo", "vsb", "vmap", "vslab", "vjrn", "uds"), "vdo-pool")}
    UNCHECKED = {"rsb", "raid", "rbm", "wc", "isb", "ij", "mlog", "mirror", "snap"}
    BY_AREA = {"THIN": "thin-pool", "CACHE": "cache", "VDO": "vdo-pool", **dict.fromkeys(("RAID", "INTEGRITY", "WRITECACHE", "MIRROR", "SNAPSHOT"), None)}

    def case_layer(self, case):
        """lvm2, thin-pool, cache, vdo-pool: the check that reads what the case is about, by the facts of its tally rule; None when no
        checker reads it. A pool's text keys beside its metadata's facts: the metadata's check. No rule: by the case's area."""
        import tally
        rule = tally.load_rules("lvm").get(case, ("-", ""))[0]
        names = set() if rule == "-" else {a[1][4:] for alt in tally.parse(rule) for a in alt}
        area = case.split("-")[2]
        if area in ("LABEL", "PVHEADER", "PV", "MDA", "TEXT", "VG", "LV"):   # about the text also where a target's fact shows it
            return "lvm2"
        families = {(n.split(".")[2] if n.startswith("set.has.") else "seg" if n.startswith("set.seg.") else n.split(".")[0]) for n in names}
        if families & self.UNCHECKED:
            return None
        layers = {self.CHECKED_BY.get(f) for f in families} - {None}
        if not layers and "msm" in families:
            return self.BY_AREA.get(area, "lvm2")
        return next(iter(layers - {"lvm2"}), "lvm2") if layers else self.BY_AREA.get(area, "lvm2")

    def case_state(self, case, checked):
        """The checks' verdict on what the case is about: of its own disks, group or pool, by its name or else where its rule holds. A finding that may be another case's is an
        error, never this case's word: such a case needs an image of its own."""
        import envlib
        import tally
        layer, states = self.case_layer(case), checked.get("states")
        if layer is None:
            return None
        if states is None:
            return checked["state"]
        own = self.case_paths(case)
        kinds = {"lvm2": ("pvck", "vgck"), "cache": ("cache-pool", "cachevol")}.get(layer, (layer,))
        mine = {k: v for k, v in states.items() if k.split(" ")[0] in kinds}
        if layer == "lvm2":
            groups = {p.split("/")[1] for p in own if not p.startswith("/@")} | self.groups_of({p for p in own if p.startswith("/@")})
            disks = {p for p in own if p.startswith("/@")} or self.disks_of(groups)
            near = {k: v for k, v in mine.items() if k.split(" ", 1)[1] in groups | disks}
        else:
            near = {k: v for k, v in mine.items() if "/" + k.split(" ", 1)[1] in own}
        rule = tally.load_rules("lvm").get(case, ("-", ""))[0]
        if not own and rule != "-" and self.facts and \
                tally.evaluate_all(tally.parse(rule), self.facts, tally.plugin("lvm").VOLUME_PREFIXES) == "volume":
            near = mine   # a form of several objects together: every check of the layer is about it
        got = list(near.values())
        if not got or None in got:
            return None   # no check read the case's own object (a pool still zeroed has nothing to check): unchecked, whatever others say
        if set(got) == {"clean"}:
            return "clean"
        objects = [o["path"].split("#")[0].split("/")[1:] for o in (self.facts or {}).get("objects", [])]
        named = any(names_case(part, case) for parts in objects for part in parts)
        if not named and "clean" in near.values():
            return "clean"   # the check reads the form there and says nothing: what it says elsewhere is not about the form
        for k in (k for k, v in near.items() if v != "clean"):
            at = k.split(" ", 1)[1].strip("/").split("/")
            group = at[0] if not at[0].startswith("@") else next(iter(self.groups_of({"/" + at[0]})), None)
            others = {m[0] for parts in objects if parts[0] == group and (len(at) == 1 or len(parts) > 1 and parts[1] == at[1])
                      for part in parts for m in [re.match(r"(?:(?:val|dmg|grd|chk)-)?[a-z]+-\d{3}(?![0-9])", part)] if m} - set(tails(case))
            alone = group is None and at[0].startswith("@") and own == {"/" + at[0]}      # a PV without a group, and the rule holds nowhere else
            if others or not (named or alone):
                raise envlib.Fatal(f"`{k}` finds something, and it may be about {', '.join(sorted(others)[:4]) or 'another case'} instead of "
                                   f"{case}: check {case} in an image of its own")
        return next(s for s in ("abort", "report-only", "fixed", "clean") if s in got)

    def case_paths(self, case):
        """The view paths of the case: of the volumes named after it, else of the objects its rule holds on, a thin LV's pool too."""
        objects = (self.facts or {}).get("objects", [])
        own = {view_path(o["path"]) for o in objects if any(names_case(part, case) for part in o["path"].split("#")[0].split("/")[1:])} \
            or set(self.rule_paths(case))
        return own | {f"/{o['path'].split('/')[1]}/{o[k]}" for o in objects if view_path(o["path"]) in own
                      for k in ("lvm:seg.thin_pool", "lvm:seg.cache_pool", "lvm:seg.vdo_pool") if k in o}

    def groups_of(self, disks):
        return {o["lvm:pv.vg"] for o in (self.facts or {}).get("objects", []) if view_path(o["path"]) in disks and "lvm:pv.vg" in o}

    def disks_of(self, groups):
        return {view_path(o["path"]) for o in (self.facts or {}).get("objects", []) if o.get("lvm:pv.vg") in groups and o["path"].startswith("/@")}

    @staticmethod
    def word(run, bad):
        """'' (clean), 'bad' or 'abort' of one checker run; bad: the exit codes that say a problem is left."""
        return "" if run["exit"] == 0 else "bad" if run["exit"] in bad else "abort"

    def check_round(self, el, disks, runs):
        out = {}

        # the exit code alone is the verdict (rules.md section 3): a CHECK or WARNING line under exit 0 is clean
        def tool(what, argv, bad):
            r = el.run_tool(argv)
            runs.append(r)
            out[what] = self.word(r, bad)
        labelled = [d for d in disks if self.labelled(d)]
        for d in labelled or disks:   # a disk that is no PV is no finding, unless none is: then nothing else would run, and all look clean
            tool(("pvck", d), ["pvck", *self.sector(d), d], (5,))
        vgs, _, _ = self.report("vgs", ["vg_name"])
        # the groups the disks hold too: one whose text lvm2 refuses is on no list of vgs, and vgck says so
        for vg in dict.fromkeys([x["vg_name"] for x in vgs] + self.groups_on(disks)):
            tool(("vgck", vg), ["vgck", vg], (5,))
            if out[("vgck", vg)] == "bad" and any(NOT_OURS.search(x) for x in runs[-1]["output"]):
                out[("vgck", vg)] = None
        for vg, lv, kind, part, pool in self.pools():
            with self.component(vg, lv, part=part) as node:
                if node is None:
                    out[(kind, vg, pool)] = "bad"
                    runs.append({"argv": ["lvchange", "-a", "y", f"{vg}/{lv}"], "exit": 5, "output": ["the metadata LV does not activate"]})
                    continue
                if kind == "vdo-pool":
                    with open(node, "rb") as f:
                        if not any(f.read(4096)):
                            continue   # not formatted yet (the kernel does it): vdoaudit has nothing to read
                    tool((kind, vg, pool), ["vdoaudit", node], (1,))
                    if any("newly formatted and has no auditable state" in x for x in runs[-1]["output"]):
                        out[(kind, vg, pool)] = None   # never started: it counts nothing and finds nothing, so there is nothing to repair
                else:
                    with open(node, "rb") as f:
                        if not any(f.read(4096)):
                            continue   # zeroed, formatted by the kernel at the first activation
                    # both print and exit 64 on an error (thin-provisioning-tools:src/commands/utils.rs to_exit_code)
                    check = "thin_check" if kind == "thin-pool" else "cache_check"
                    tool((kind, vg, pool), [check, node], (1, 64))
            if kind != "vdo-pool" and out.get((kind, vg, pool)) == "":
                # needs_check alone is no error to either tool; what --auto-repair writes is the finding (src/thin/check.rs:1567)
                with self.component(vg, lv, write=True, part=part) as node:
                    r = el.run_tool([check, "--auto-repair", node])
                    runs.append(r)
                    out[(kind, vg, pool)] = self.word(r, (1, 64)) or \
                        ("bad" if any(re.search(r"Cleared needs_check|Repairing ", x) for x in r["output"]) else "")
        return out

    @staticmethod
    def groups_on(disks):
        """The names of the groups in the committed texts on the disks, read from the bytes; an ignored area's text is an old one."""
        import lvmdisk
        out = []
        for e in lvmdisk.Stack([lvmdisk.Disk(d) for d in disks]).texts:
            m = re.search(rb"^([A-Za-z0-9_+.-]+)\s*\{", e["raw"], re.M)
            if m and e["slot"] == 0 and not e["ignored"]:
                out.append(m[1].decode())
        return out

    @staticmethod
    def label_sector(disk):
        """The first of the four scanned sectors that holds a label, or None."""
        with open(disk, "rb") as f:
            head = f.read(2048)
        return next((i for i in range(4) if head[i * 512:i * 512 + 8] == b"LABELONE"), None)

    @staticmethod
    def sector(disk):
        """pvck looks for the label in sector 1 alone unless told (lvm2:tools/pvck.c:3079), where the scan takes sectors 0 to 3."""
        with open(disk, "rb") as f:
            if f.read(1024)[512:520] == b"LABELONE":
                return []
        n = Lvm.label_sector(disk)
        return [] if n is None else ["--labelsector", str(n)]

    @staticmethod
    def labelled(disk):
        return Lvm.label_sector(disk) is not None

    def repair(self, el, disks, found, runs):
        """PV headers first, from a text another area still holds, so that the group misses no PV when lvm2 writes it; then the group,
        then each pool's metadata."""
        def headers_bad(d):
            return el.run_tool(["pvck", *self.sector(d), d])["exit"]

        def missing(vg):
            return any("is missing" in x for x in el.run_tool(["vgck", vg])["output"])
        groups = list(dict.fromkeys(k[1] for k, w in found.items() if w and k[0] == "vgck"))
        bad_pvs = [k[1] for k, w in found.items() if w and k[0] == "pvck"]
        lost = [vg for vg in groups if missing(vg)]
        if lost:   # a disk without its label may be the missing one: pvck finds it in the text by its UUID or its device name
            bad_pvs += [d for d in disks if not self.labelled(d)]
            self.repair_headers(el, disks, bad_pvs, runs)
        for vg in groups:
            if not missing(vg):
                runs.append(el.run_tool(["vgck", "--updatemetadata", "-y", vg]))
        self.repair_headers(el, disks, [d for d in bad_pvs if self.labelled(d) and headers_bad(d)], runs)
        for vg, lv, kind, part, pool in self.pools():
            if not found.get((kind, vg, pool)):
                continue
            again = {"exit": None}
            with self.component(vg, lv, write=True, part=part) as node:
                if node and kind == "vdo-pool":
                    again = el.run_tool(["vdoforcerebuild", node])
                    runs.append(again)
                    if again["exit"]:   # it takes a volume in read-only mode only (utils/vdo/vdoConfig.c:401)
                        runs.append(el.run_tool(["vdoreadonly", node]))
                        runs.append(el.run_tool(["vdoforcerebuild", node]))
                elif node:
                    again = el.run_tool(["thin_check" if kind == "thin-pool" else "cache_check", "--auto-repair", node])
                    runs.append(again)
            if kind == "vdo-pool":
                el.open_volume(["reader"], logged=False)   # the rebuild runs when the volume starts
                el.close_volume(logged=False)
            elif again["exit"] != 0 and kind != "cachevol":   # lvm2 repairs no cachevol (tools/lvchange.c:727)
                runs.append(el.run_tool(["lvconvert", "--repair", "-y", f"{vg}/{pool}"]))

    @staticmethod
    def repair_headers(el, disks, bad, runs):
        """`pvck --repair --file TEXT` on each PV of `bad`, TEXT the newest metadata text a sound area gives."""
        texts = []
        for i, d in enumerate(disks):
            f = Path(f"/tmp/corpus-text-{i}")
            r = el.run_tool(["pvck", "--dump", "metadata", "-f", str(f), *Lvm.sector(d), d])
            if f.is_file() and f.stat().st_size and not r["exit"]:
                m = re.search(r"^\s*seqno = (\d+)", f.read_text(encoding="utf-8", errors="replace"), re.M)
                texts.append((-int(m[1]) if m else 0, str(f)))
        for d in bad:
            for _, f in sorted(texts):
                r = el.run_tool(["pvck", "--repair", "-y", "--file", f, *Lvm.sector(d), d])
                runs.append(r)
                if not r["exit"]:
                    break


FORMAT = Lvm()
