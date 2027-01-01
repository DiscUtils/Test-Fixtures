#!/usr/bin/env python3
"""The whole build flow (build-design.sh: build, tally, observe, replay, lint) for made-up formats, in a temporary copy of the
repository's tools:
  tsq   made from a source tree, read-only, no checker, another reader's run kept: a SquashFS image by mksquashfs, mounted by the
        driver
  tmd   two disks, the second with the role `log` and read by the tally with the first, VM and host steps, a checker of three runs:
        ext4 with an external journal, by the engine's generic hooks only
  tvg   five blank disks the VM steps make into an LVM2 volume group (more than the four disks init.sh has nodes for), activated by
        commands and never mounted, with a view and a read of its own
  tft   FAT mounted as msdos, which cuts names to 8 characters and numbers inodes by a counter of the mount
  tro   no build: the reader run of volumes that cannot be opened read-write (tro_words)
  tba   no build: a batch of volumes in one VM (batch.py), of which some hang, taint or crash the kernel, or leave something behind (tba_batch)
  tsb   designs on a shared base, and several fixtures observed in one boot (tsb_bases)
tsq, tvg and tft run with the environment files and the kernel of corpus-host-setup (/opt/corpus/env-squashfs.tsv, env-lvm.tsv,
env-fat.tsv), tmd with ext4's. Needs WSL as root, KVM and both setups. Boots about ten VMs, one at a time.
Run (in WSL as root): python3 tools/corpus/phase2/tests/test_e2e.py [FS...] [--keep]   (exit 1 on a failed expectation, 2 when it cannot run)"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "tools" / "corpus" / "common").is_dir())

TSQ = r'''
import subprocess
import formats
class Tsq(formats.Format):
    CONTENT_STREAM = 2
    PACKAGES = ("squashfs-tools",)
    MOUNT_TYPE = "squashfs"
    READ_ONLY = True
    OBSERVED_VOLUME = ("bytes", "tsq:mount_options")
    KERNEL_PROBLEMS = "SQUASHFS error"
    HOST_TOOLS = ("mksquashfs",)
    ENTRY_VALUES = ("statx",)
    def dump_commands(self, el, disks, numbers):
        return [["unsquashfs", "-s", disks[0]], ["unsquashfs", "-lln", "-d", "", disks[0]]]
    def oracle(self, lines, facts, volume):
        size = {o["path"]: o.get("tsq:entry.size") for o in facts["objects"]}
        return [{"path": x["path"], "fact": "size", "view": x["size"], "dump": size.get(x["path"])} for x in lines
                if x["type"] == "file" and size.get(x["path"]) != x["size"]]
    def other_readers(self, el, img, others):
        return [["unsquashfs", "-q", "-n", "-d", str(img.parent / "out"), str(img)]]
FORMAT = Tsq()
'''
TALLY_TSQ = r'''
import re, subprocess
import fixturelib as fl
VOLUME_PREFIXES = ("tsq:sb.",)
VOCABULARY = [("tsq:sb.compression", "text", "", "raw", ""), ("tsq:entry.size", "number", "", "raw", ""), ("tsq:entry.type", "text", "", "raw", "")]
def facts(img):
    run = lambda *a: subprocess.run(["unsquashfs", *a, str(img)], env=fl.tool_env("tsq"), capture_output=True, text=True, check=True).stdout
    objects = []
    for line in run("-lln", "-d", "").splitlines():
        m = re.match(r"([-dl])\S+ \d+/\d+\s+(\d+) \S+ \S+ (/\S*|)$", line)
        if m:
            objects.append({"path": m.group(3) or "/", "tsq:entry.size": int(m.group(2)), "tsq:entry.type": {"-": "file", "d": "dir", "l": "symlink"}[m.group(1)]})
    return {"volume": {"tsq:sb.compression": re.search(r"Compression (\S+)", run("-s")).group(1)}, "objects": objects, "errors": []}
'''
VM_RUN = ".claude/skills/corpus-base-setup/scripts/vm/vm-run.sh"
RANGED = ("tsq", "tmd", "tft", "tjr")   # their plug-ins have CONTENT_STREAM = 2
TMD = r'''
import formats
class Tmd(formats.Format):
    CONTENT_STREAM = 2
    PACKAGES = ("e2fsprogs",)
    MOUNT_TYPE = "ext4"
    STEP_TOOLS = ("e2label",)
    HOST_TOOLS = ("e2label", "debugfs")
    FORMAT_ENV_NAMES = ("MALLOC_PERTURB_",)
    DRIVER_CREATED = ("/", "/lost+found")
    ENTRY_VALUES = ("statx", "flags", "fiemap")
    KERNEL_PROBLEMS = "EXT4-fs error"
    def view_options(self, mount):   # nodiscard stands for the option of a volume with a device left out
        return ["ro", "noload"] + [o for o in mount if o.startswith("journal_path=")] + ["nodiscard"] * bool(self.missing)
    def reader_options(self, mount):
        return super().reader_options(mount) + ["nodiscard"] * bool(self.missing)
    def dump_commands(self, el, disks, numbers):
        return [["dumpe2fs", d] for d in disks]
    def oracle(self, lines, facts, volume):
        label = facts["volume"].get("tmd:sb.label")
        return [] if volume["label"] == label else [{"path": "/", "fact": "label", "view": volume["label"], "dump": label}]
    def check(self, el, img, others, volume):
        log = ["-j", str(next(p for p, role in others if role == "log"))]
        runs = [el.run_tool([el.tool("e2fsck"), "-f", *flag, *log, img], shown=["e2fsck", "-f", *flag, img.name]) for flag in (["-n"], ["-y"], ["-n"])]
        first, _, last = (r["exit"] for r in runs)
        return {"runs": runs, "state": "clean" if first == 0 else "fixed" if last == 0 else "report-only", "repaired": first != 0}
FORMAT = Tmd()
'''
TALLY_TMD = r'''
import re, subprocess
import fixturelib as fl
VOLUME_PREFIXES = ("tmd:sb.", "tmd:log.")
SIBLING_FACTS = True
VOCABULARY = [("tmd:sb.label", "text", "", "raw", ""), ("tmd:log.uuid", "text", "", "raw", ""), ("tmd:log.role", "text", "", "raw", ""), ("tmd:inode.size", "number", "", "raw", "")]
def facts(img, others):
    def run(*a):
        return subprocess.run([*a], env=fl.tool_env("tmd"), capture_output=True, text=True).stdout
    log, role = others[0]
    vol = {"tmd:sb.label": re.search(r"volume name:\s+(\S+)", run("dumpe2fs", "-h", str(img))).group(1),
           "tmd:log.uuid": re.search(r"UUID:\s+(\S+)", run("dumpe2fs", "-h", str(log))).group(1), "tmd:log.role": role}
    objects = []
    for path in ("/cases/TMD-VAL-FILE-001/subject", "/cases/TMD-VAL-BAD-001/subject"):
        size = re.search(r"Size: (\d+)", run("debugfs", "-R", f"stat {path}", str(img)))
        objects += [{"path": path, "tmd:inode.size": int(size.group(1))}] if size else []
    return {"volume": vol, "objects": objects, "errors": []}
'''
TJR = r'''
import formats
class Tjr(formats.Format):
    CONTENT_STREAM = 2
    PACKAGES = ("e2fsprogs",)
    MOUNT_TYPE = "ext4"
    DRIVER_CREATED = ("/", "/lost+found")
    KERNEL_PROBLEMS = "EXT4-fs error"
    def view_options(self, mount):
        return ["ro", "noload"]
    def replayed_options(self, facts, mount):
        return ["ro"] if facts["tjr:sb.dirty"] else None
    def oracle(self, lines, facts, volume):
        return []
    def dump_commands(self, el, disks, numbers):
        return [["dumpe2fs", d] for d in disks]
    def check(self, el, img, others, volume):
        runs = [el.run_tool([el.tool("e2fsck"), "-f", flag, img]) for flag in ("-y", "-n")]
        return {"runs": runs, "state": "fixed", "repaired": True}
FORMAT = Tjr()
'''
TALLY_TJR = r'''
import subprocess
import fixturelib as fl
VOLUME_PREFIXES = ("tjr:sb.",)
VOCABULARY = [("tjr:sb.dirty", "flag", "", "raw", "")]
def facts(img):
    out = subprocess.run(["dumpe2fs", "-h", str(img)], env=fl.tool_env("tjr"), capture_output=True, text=True).stdout
    return {"volume": {"tjr:sb.dirty": "needs_recovery" in out}, "objects": [], "errors": []}
'''
TOU = r'''
import formats
class Tou(formats.Format):
    PACKAGES = ("udftools",)
    MOUNT_TYPE = "udf"
    OBJECT_NUMBERS = False
    KERNEL_PROBLEMS = r"UDF-fs: (error|warning)|udf: (error|warning)"
    def dump_commands(self, el, disks, numbers):
        return [["udfinfo", d] for d in disks]
    def oracle(self, lines, facts, volume):
        return []
FORMAT = Tou()
'''
TALLY_TOU = r'''
import re, subprocess
import fixturelib as fl
VOLUME_PREFIXES = ("tou:vol.",)
VOCABULARY = [("tou:vol.files", "number", "", "raw", "")]
def facts(img):
    out = subprocess.run(["udfinfo", str(img)], env=fl.tool_env("tou"), capture_output=True, text=True).stdout
    return {"volume": {"tou:vol.files": int(re.search(r"numfiles=(\d+)", out).group(1))}, "objects": [], "errors": []}
'''
TVG = r'''
import subprocess
from pathlib import Path
import formats
class Tvg(formats.Format):
    PACKAGES = ("lvm2", "thin-provisioning-tools")
    NO_MOUNT = True
    CONTENT_STREAM = 2
    STEP_TOOLS = ("pvcreate", "vgcreate", "lvcreate", "lvconvert", "lvextend")
    KERNEL_PROBLEMS = r"device-mapper: (?!uevent|ioctl: [0-9])"
    IN_VM = ("dump", "check")
    VM_ENV = {"LVM_SYSTEM_DIR": str(Path(__file__).resolve().parent), "LVM_SUPPRESS_FD_WARNINGS": "1"}
    REGISTRY = {"tvg:loop_nodes": ("Volume: the VM has loop devices", "flag", "", "reader")}
    def open_commands(self, dev, mnt, mtype, options):
        return [["vgchange", "-qq", "-a", "y"]]
    def close_commands(self, dev, mnt):
        return [["vgchange", "-qq", "-a", "n"]]
    def report(self, *argv):
        return subprocess.run([*argv], capture_output=True, text=True, check=True).stdout.split()
    def view(self, vm, seed):
        size = lambda lv: int(self.report("blockdev", "--getsize64", f"/dev/grp/{lv}")[0])
        return ([{"path": f"/grp/{lv}", "type": "blockdev", "size": size(lv), "category": "ordinary",
                  "content": {**vm.content_of(f"/dev/grp/{lv}", size(lv)), **vm.ranges_of(f"/grp/{lv}", f"/dev/grp/{lv}", size(lv))}} for lv in ("seg-001", "wide")],
                {"label": "grp", "uuid": None, "tvg:pvs": len(self.report("pvs", "--noheadings", "-o", "pv_name")),
                 "tvg:loop_nodes": Path("/dev/loop-control").exists() and Path("/dev/loop0").is_block_device()})
    def case_lines(self, lines, case, folder):
        return [x for x in lines if x["path"] == ("/grp/seg-001" if case == "TVG-VAL-SEG-001" else "/grp/wide")]
    def read_case(self, vm, case):
        return "reads-as-valid" if self.report("lvs", "--noheadings", "-o", "stripes", "grp/wide") == ["5"] else "refuses"
    def dump_commands(self, el, disks, numbers):
        return [["pvck", "--dump", "headers", d] for d in disks]
    def check(self, el, img, others, volume):   # vgck, then the metadata rewritten on the active group, then vgck again; the pools' metadata
        el.open_volume([], logged=False)
        runs = [el.run_tool(a) for a in (["vgck", "grp"], ["vgck", "--updatemetadata", "grp"], ["vgck", "grp"])]
        bad = [bool(r["exit"]) or any("checksum" in x for x in r["output"]) for r in runs]
        el.close_volume(logged=False)
        for tool, lv in (("thin_check", "pool_tmeta"), ("cache_check", "fast_cpool_cmeta")):
            subprocess.run(["lvchange", "-qq", "-y", "-a", "y", f"grp/{lv}"], check=True, capture_output=True)
            runs.append(el.run_tool([tool, f"/dev/mapper/grp-{lv}"]))
        state = "clean" if not bad[0] else "report-only" if bad[2] else "fixed"
        return {"runs": runs, "state": state, "repaired": bad[0], "states": {"group": state, "pool": "clean", "raid": None}}
    def oracle(self, lines, facts, volume):
        n = facts["volume"]["tvg:label.count"]
        return [] if volume["tvg:pvs"] == n else [{"path": "/", "fact": "physical volumes", "view": volume["tvg:pvs"], "dump": n}]
FORMAT = Tvg()
'''
TFT = r'''
import formats
class Tft(formats.Format):
    CONTENT_STREAM = 2
    PACKAGES = ("dosfstools", "mtools")
    MOUNT_TYPE = "vfat"
    OBJECT_NUMBERS = False   # inode numbers are a counter of the mount
    KERNEL_PROBLEMS = r"FAT-fs \(\S+\): (error|Filesystem has been set read-only)"
    def case_folder(self, case, mtype):
        return "".join(case.split("-")[2:]).lower() if mtype == "msdos" else case
    def dump_commands(self, el, disks, numbers):
        return [["minfo", "-i", disks[0], "::"], ["mdir", "-/", "-b", "-i", disks[0], "::"]]
    def oracle(self, lines, facts, volume):
        size = {o["path"]: o["tft:file.size"] for o in facts["objects"]}
        return [{"path": x["path"], "fact": "size", "view": x["size"], "dump": size.get(x["path"])} for x in lines
                if x["type"] == "file" and size.get(x["path"]) != x["size"]]
    def check(self, el, img, others, volume):
        run = el.run_tool([el.tool("fsck.fat"), "-a", img], shown=["fsck.fat", "-a", img.name])
        return {"runs": [run], "state": {0: "clean", 1: "fixed"}.get(run["exit"], "abort"), "repaired": run["exit"] == 1}
FORMAT = Tft()
'''
TALLY_TFT = r'''
import subprocess
import fixturelib as fl
VOLUME_PREFIXES = ("tft:vol.",)
VOCABULARY = [("tft:file.size", "number", "", "raw", "")]
def facts(img):
    run = lambda *a: subprocess.run([*a], env=fl.tool_env("tft"), capture_output=True, check=True).stdout
    names = [x[2:].strip() for x in run("mdir", "-/", "-b", "-i", str(img), "::").decode().splitlines() if x.startswith("::") and not x.strip().endswith("/")]
    return {"volume": {}, "objects": [{"path": n.lower(), "tft:file.size": len(run("mcopy", "-n", "-i", str(img), "::" + n, "-"))} for n in names], "errors": []}
'''
LVM_CONF = '''devices { use_devicesfile=0 obtain_device_list_from_udev=0 filter=["a|^/dev/vd|","r|.*|"] }
activation { udev_sync=0 udev_rules=0 monitoring=0 }
backup { backup=0 archive=0 }
global { locking_dir="/run" }
'''
TALLY_TVG = r'''
import re
VOLUME_PREFIXES = ("tvg:label.",)
SIBLING_FACTS = True
WRONG_CHECKSUMS = ("tvg:label.mda_bad",)
VOCABULARY = [("tvg:label.count", "number", "", "raw", ""), ("tvg:label.mda_bad", "list", "", "raw", ""), ("tvg:seg.start", "number", "", "raw", "")]
def facts(img, others):
    def label(p):
        with open(p, "rb") as f:
            return f.read(1024)[512:520] == b"LABELONE"
    def unsummed(p):   # the design writes zeros over a metadata area's checksum
        with open(p, "rb") as f:
            return f.read(4100)[4096:] == bytes(4)
    disks = [img] + [p for p, _ in others]
    return {"volume": {"tvg:label.count": sum(map(label, disks)), "tvg:label.mda_bad": [f"disk {n}" for n, p in enumerate(disks) if unsummed(p)]}, "objects": segments(img), "errors": []}
def segments(img):   # one object per segment of a volume, from the newest metadata text of the first disk
    with open(img, "rb") as f:
        texts = f.read(1 << 20).split(b"\0")
    text = max((t for t in texts if b"logical_volumes {" in t), key=lambda t: int(re.search(rb"seqno = (\d+)", t).group(1))).decode()
    out, lv = [], None
    for name, start in re.findall(r"^\s*(\S+) \{$|^\s*start_extent = (\d+)", text[text.index("logical_volumes {"):], re.M):
        if start:
            n = sum(o["path"].split("#")[0] == f"/grp/{lv}" for o in out)
            out.append({"path": f"/grp/{lv}" + (f"#{n + 1}" if n else ""), "tvg:seg.start": int(start)})
        elif not re.fullmatch(r"segment\d+", name):
            lv = name
    return out
def own_paths(case, objects):
    return [o["path"] for o in objects if view_path(o["path"]) == "/grp/" + case[4:].lower()]
def view_path(path):
    return path.split("#")[0]
'''
DESIGNS = {"tsq": {
    "slug": "tsq-zstd-tree", "purpose": "test", "configuration": {"size": "none", "format": ["mksquashfs", "$SRC", "$IMG", "-comp", "gzip", "-noappend", "-no-progress", "-all-root"]},
    "source": [{"argv": ["mkdir", "-p", "$SRC/cases/TSQ-VAL-FILE-001"]},
               {"case": ["TSQ-VAL-FILE-001"], "argv": ["$CONTENT", "write", "$SRC/cases/TSQ-VAL-FILE-001/subject", "--seed", "$SEED", "--identity", "/x", "--size", "70000"]},
               {"argv": ["truncate", "-s", "3M", "$SRC/hole"]}, {"argv": ["mkdir", "$SRC/more"]}, {"argv": ["touch", "$SRC/more/late"]}],
    "steps": [{"where": "host", "argv": ["mksquashfs", "$SRC/more", "$IMG", "-no-progress", "-all-root"]}]},
 "tmd": {
    "slug": "tmd-log-two", "purpose": "test", "writers": {"e2fsprogs": "1.43.3"}, "configuration": {
        "size": "8M", "devices": [{"role": "log", "size": "8M", "format": ["mke2fs", "-q", "-F", "-O", "journal_dev", "-b", "4096"]},
                                   {"role": "spare", "size": "2M", "missing": True}],
        "format": ["mkfs.ext4", "-q", "-F", "-b", "4096", "-J", "device=@LOOP@"], "mount": ["journal_path=/dev/vdb"], "format_env": {"MALLOC_PERTURB_": "85"}},
    "steps": [{"argv": ["mkdir", "-p", "$MOUNT/cases/TMD-VAL-FILE-001", "$MOUNT/cases/TMD-VAL-LABEL-001", "$MOUNT/cases/TMD-VAL-BAD-001"]},
              {"case": ["TMD-VAL-BAD-001"], "argv": ["$CONTENT", "write", "$MOUNT/cases/TMD-VAL-BAD-001/subject", "--seed", "$SEED", "--identity", "/y", "--size", "6000"]},
              {"case": ["TMD-VAL-FILE-001"], "argv": ["$CONTENT", "write", "$MOUNT/cases/TMD-VAL-FILE-001/subject", "--seed", "$SEED", "--identity", "/x", "--size", "5000"]},
              {"case": ["TMD-VAL-LABEL-001"], "argv": ["e2label", "$DEV", "twodisks"]},
              {"where": "host", "argv": ["e2label", "$IMG", "twodisks"]},
              {"where": "host", "case": ["TMD-VAL-BAD-001"], "argv": ["debugfs", "-w", "-R", "set_inode_field /cases/TMD-VAL-BAD-001/subject block[0] 0", "$IMG"]}]},
 "tvg": {
    "slug": "tvg-five-striped", "purpose": "test", "configuration": {"size": "32M", "devices": [{"role": "pv", "size": "32M"}] * 4},
    "steps": [{"argv": ["pvcreate", "-qq", "$DEV", "$DEV1", "$DEV2", "$DEV3", "$DEV4"]},
              {"argv": ["vgcreate", "-qq", "grp", "$DEV", "$DEV1", "$DEV2", "$DEV3", "$DEV4"]},
              {"case": ["TVG-VAL-GROUP-001"], "argv": ["lvcreate", "-qq", "-i", "5", "-l", "5", "-n", "wide", "grp"]},
              {"case": ["TVG-VAL-SEG-001"], "argv": ["lvcreate", "-qq", "-l", "1", "-n", "seg-001", "grp", "$DEV"]},
              {"case": ["TVG-VAL-SEG-001"], "argv": ["lvextend", "-qq", "-l", "+1", "grp/seg-001", "$DEV1"]},
              {"case": ["TVG-VAL-SEG-001"], "argv": ["$CONTENT", "write", "/dev/grp/seg-001", "--seed", "$SEED", "--identity", "/grp/seg-001", "--size", str(8 << 20)]},
              {"argv": ["lvcreate", "-qq", "--type", "thin-pool", "-l", "2", "-n", "pool", "grp"]},
              {"argv": ["lvcreate", "-qq", "-l", "2", "-n", "slow", "grp"]},
              {"argv": ["lvcreate", "-qq", "--type", "cache-pool", "-l", "2", "-n", "fast", "grp"]},
              {"argv": ["lvconvert", "-qq", "-y", "--type", "cache", "--cachepool", "grp/fast", "grp/slow"]},
              {"where": "host", "argv": ["$POKE", "$IMG2", "4096", "00000000"]}]}}
DESIGNS["tft"] = {
    "slug": "tft-msdos-names", "purpose": "test", "configuration": {"size": "4097K", "exact_size": True, "format": ["mkfs.fat", "-F", "12", "-i", "12345678"], "mount_type": "msdos"},
    "steps": [{"argv": ["mkdir", "-p", "$MOUNT/cases/TFT-VAL-NAME-001", "$MOUNT/cases/TFT-VAL-NAME-002"]},
              {"case": ["TFT-VAL-NAME-001"], "argv": ["$CONTENT", "write", "$MOUNT/cases/TFT-VAL-NAME-001/subject", "--seed", "$SEED", "--identity", "/x", "--size", "100"]},
              {"case": ["TFT-VAL-NAME-002"], "argv": ["$CONTENT", "write", "$MOUNT/cases/TFT-VAL-NAME-002/subject", "--seed", "$SEED", "--identity", "/y", "--size", "200"]}]}
DESIGNS["tjr"] = {
    "slug": "tjr-cut-log", "purpose": "test", "configuration": {"size": "16M", "exact_size": True, "format": ["mkfs.ext4", "-q", "-F", "-b", "4096"], "mount": ["commit=600"]},
    "steps": [{"argv": ["mkdir", "-p", "$MOUNT/cases/TJR-VAL-LOG-001", "$MOUNT/raw\udce9"]},
              {"case": ["TJR-VAL-LOG-001"], "argv": ["$CONTENT", "write", "$MOUNT/cases/TJR-VAL-LOG-001/subject", "--seed", "$SEED", "--identity", "/x", "--size", "5000"]},
              {"argv": ["sync", "$MOUNT/cases/TJR-VAL-LOG-001/subject"]},
              {"crash": "poweroff", "case": ["TJR-VAL-LOG-001"]}]}
DESIGNS["tou"] = {   # three boots: 2.6.12 (IDE disks), the pinned kernel, 2.6.37 (virtio) cut off
    "slug": "tou-old-kernels", "purpose": "test", "configuration": {"size": "16M", "exact_size": True, "format": ["mkudffs", "--blocksize=2048", "--media-type=hd", "--udfrev=0x0201"], "mount": ["bs=2048"]},
    "steps": [{"kernel": "2.6.12", "argv": ["mkdir", "$MOUNT/cases/TOU-VAL-OLD-001"]},
              {"kernel": "2.6.12", "case": ["TOU-VAL-OLD-001"], "argv": ["fill", "$MOUNT/cases/TOU-VAL-OLD-001/subject", "5000", "a"]},
              {"kernel": "2.6.12", "case": ["TOU-VAL-OLD-001"], "argv": ["utime", "$MOUNT/cases/TOU-VAL-OLD-001/subject", "86400"]},
              {"argv": ["mkdir", "$MOUNT/cases/TOU-VAL-OLD-002"]},
              {"case": ["TOU-VAL-OLD-002"], "argv": ["$CONTENT", "write", "$MOUNT/cases/TOU-VAL-OLD-002/subject", "--seed", "$SEED", "--identity", "/x", "--size", "300"]},
              {"kernel": "2.6.37", "case": ["TOU-VAL-OLD-002"], "argv": ["append", "$MOUNT/cases/TOU-VAL-OLD-002/subject", "10", "z"]},
              {"kernel": "2.6.37", "argv": ["fsync", "$MOUNT/cases/TOU-VAL-OLD-002/subject"]},
              {"kernel": "2.6.37", "crash": "poweroff", "case": ["TOU-VAL-OLD-002"]}]}
RULES = {"tou": {"TOU-VAL-OLD-001": "tou:vol.files>=1", "TOU-VAL-OLD-002": "tou:vol.files>=1"},
         "tjr": {"TJR-VAL-LOG-001": "tjr:sb.dirty=true"},
         "tsq": {"TSQ-VAL-FILE-001": "tsq:sb.compression=gzip & tsq:entry.type=file & tsq:entry.size=70000"},
         "tmd": {"TMD-VAL-FILE-001": "tmd:log.role=log & tmd:inode.size=5000", "TMD-VAL-LABEL-001": "tmd:sb.label=twodisks",
                 "TMD-VAL-BAD-001": "tmd:inode.size=6000"},
         "tvg": {"TVG-VAL-GROUP-001": "tvg:label.count=5", "TVG-VAL-SEG-001": "tvg:seg.start>=1"},
         "tft": {"TFT-VAL-NAME-001": "tft:file.size=100", "TFT-VAL-NAME-002": "tft:file.size=200"}}
TRO = r'''
import formats
class Tro(formats.Format):
    PACKAGES = ("dosfstools", "mtools")
    MOUNT_TYPE = "ext4"
    KERNEL_PROBLEMS = "EXT4-fs error|EXT4-fs .*[Cc]ouldn't mount|FAT-fs .*error"
    def read_case(self, vm, case):
        import fcntl, os, struct
        if case == "TRO-VAL-SLOW-001":
            import time
            time.sleep(30)
        word = vm.read_subject(case)
        if case == "TRO-VAL-SHUT-001":   # FS_IOC_SHUTDOWN after the read: ext4 shows it as an option, XFS in the kernel log
            fd = os.open(vm.MNT, os.O_RDONLY)
            fcntl.ioctl(fd, 0x8004587D, struct.pack("I", 2))
            os.close(fd)
        return (word, ["uses-redundant-copy"]) if case == "TRO-VAL-ALSO-001" else word
FORMAT = Tro()
'''
TRO_RUN = r'''
import json, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, "tools/corpus/phase2")
import envlib as el
el.use("tro")
top = Path(sys.argv[1])
tree = top / "tree"
for c in ("TRO-VAL-GOOD-001", "TRO-VAL-BAD-001", "TRO-VAL-SHUT-001", "TRO-VAL-ALSO-001"):
    (tree / "cases" / c).mkdir(parents=True)
    (tree / "cases" / c / "subject").write_bytes(b"x" * 5000)
(tree / "cases/TRO-VAL-BAD-001/near/deep").mkdir(parents=True)
(tree / "cases/TRO-VAL-BAD-001/near/deep/file").write_bytes(b"x" * 5000)
near = ("set_inode_field /cases/TRO-VAL-BAD-001/near/deep/file block[0] 0",)
run = lambda *a: subprocess.run([str(x) for x in a], check=True, capture_output=True, env=el.tool_env())
bad = ("set_inode_field /cases/TRO-VAL-BAD-001/subject block[0] 0",)
out, seen = {}, {}
for name, edits, mtype, opts in (("rw", (), "ext4", ""), ("asked-ro", (), "ext4", "ro"), ("refuses-rw", ("ssv feature_ro_compat 0x40000003",), "ext4", ""),
                                 ("sets-ro", ("feature read-only",), "ext4", ""), ("sets-ro-bad", ("feature read-only", *bad), "ext4", ""),
                                 ("falls-back", None, "udf", ""), ("goes-ro", None, "vfat", "errors=remount-ro"),
                                 ("emergency-ro", bad, "ext4", "errors=remount-ro"), ("shut-ext4", (), "ext4", ""), ("shut-xfs", None, "xfs", ""),
                                 ("lists-subject", None, "xfs", ""),
                                 ("lists-other", ("unlink /cases/TRO-VAL-BAD-001/subject", "link <100> /cases/TRO-VAL-BAD-001/other"), "ext4", ""),
                                 ("no-subject", ("unlink /cases/TRO-VAL-BAD-001/subject",), "ext4", ""),
                                 ("near-bad", near, "ext4", ""), ("near-context", near, "ext4", "errors=remount-ro"), ("both-context", (*near, *bad), "ext4", ""),
                                 ("refuses-both", ("ssv feature_incompat 0x40000042",), "ext4", "")):
    img = top / f"{name}-img0.dd"
    if mtype == "vfat":   # the chain of the subject broken after its first cluster
        run("truncate", "-s", "16M", img)
        run("mkfs.fat", "-F", "16", "-s", "8", img)
        run("mcopy", "-s", "-i", img, tree / "cases", "::")
        at = subprocess.run(["mshowfat", "-i", str(img), "::/cases/TRO-VAL-BAD-001/subject"], check=True, capture_output=True, text=True, env=el.tool_env()).stdout
        with open(img, "r+b") as f:
            f.seek(14)
            reserved = int.from_bytes(f.read(2), "little")
            f.seek(reserved * 512 + 2 * int(re.search(r"<(\d+)", at)[1]))
            f.write(bytes(2))
    elif mtype == "xfs":
        proto = top / "proto"
        proto.write_text("x\n0 0\nd--755 0 0\ncases d--755 0 0\n" + "".join(f"{c} d--755 0 0\nsubject ---644 0 0 {tree}/cases/{c}/subject\n$\n"
                                                                            for c in ("TRO-VAL-GOOD-001", "TRO-VAL-BAD-001", "TRO-VAL-SHUT-001")) + "$\n$\n")
        run("truncate", "-s", "300M", img)
        xfsprogs = re.search(r"^xfsprogs\t.*?\t([^\t]*)", Path("/opt/corpus/env-xfs.tsv").read_text(), re.M)[1]
        run(xfsprogs + "/sbin/mkfs.xfs", "-q", "-p", proto, img)
        if name == "lists-subject":   # an inode with mode 0: the folder lists the name, and the driver finds nothing there (ENOENT)
            run(xfsprogs + "/sbin/xfs_db", "-x", "-c", "path /cases/TRO-VAL-BAD-001/subject", "-c", "write core.mode 0", img)
    elif edits is None:
        run("genisoimage", "-quiet", "-udf", "-allow-lowercase", "-l", "-o", img, tree)
    else:
        run("truncate", "-s", "8M", img)
        run("mkfs.ext4", "-q", "-F", "-b", "4096", "-O", "^metadata_csum,^has_journal", "-d", tree, img)
        for e in edits:
            run("debugfs", "-w", "-R", e, img)
    second = "TRO-VAL-SHUT-001" if name.startswith("shut") else "TRO-VAL-BAD-001"
    more = ["--case", "TRO-VAL-ALSO-001"] if name == "rw" else ["--context", '{"TRO-VAL-BAD-001": ["near"]}'] if "context" in name else []
    res = el.vm_job(img, ["read", "--type", mtype, "--opts", opts, "--case", "TRO-VAL-GOOD-001", "--case", second, *more], work=top, label=name)
    first, rest = el.read_write_lines(res["dmesg"])
    rest, context = el.context_lines(rest)
    if name.startswith(("near", "both")):
        seen[name] = [int(bool(el.kernel_problems(context))), [x for x in res["read"] if "BAD" in x]]
    out[name] = [res["volume_word"], res["words"]["TRO-VAL-GOOD-001"], res["words"][second], res["also"], bool(res["read_write"]),
                 int(bool(el.kernel_problems(first))), int(bool(el.kernel_problems(rest)))]
try:
    seen["slow"] = el.vm_job(top / "rw-img0.dd", ["read", "--case", "TRO-VAL-SLOW-001", "--case-limit", "1"], work=top, label="slow")["words"]["TRO-VAL-SLOW-001"]
except el.Fatal as e:
    seen["slow"] = str(e)
print(json.dumps([out, seen]))
'''
TBA = r'''
import formats
class Tba(formats.Format):
    PACKAGES = ("e2fsprogs",)
    MOUNT_TYPE = "ext4"
    KERNEL_PROBLEMS = "EXT4-fs error"
    def read_case(self, vm, case):   # what the volume's label asks for; most only in a batch, where /job/in exists
        import os, subprocess, time
        from pathlib import Path
        does, batch = subprocess.check_output(["blkid", "-o", "value", "-s", "LABEL", vm.DEV], text=True).strip(), os.path.isdir("/job/in")
        word = vm.read_subject(case)
        say = lambda text: Path("/dev/kmsg").write_text(text)
        if does == "hangs" or (does == "hangs-once" and batch):
            time.sleep(1000)
        elif does == "oops" and batch:
            Path("/proc/sysrq-trigger").write_text("c")
        elif does == "taints" and batch:
            Path("/proc/sys/kernel/tainted").write_text("512")
        elif does == "late" and batch:
            subprocess.Popen(["sh", "-c", "sleep 0.05; while ! dmesg | grep -q 'job ends'; do sleep 0.01; done; echo 'EXT4-fs error: late' > /dev/kmsg"])
        elif does == "leaves":
            subprocess.run(["mount", "-t", "tmpfs", "none", "/mnt"])
            subprocess.run(["dmsetup", "create", "left", "--table", "0 8 error"])
        elif does == "chatty":
            for n in range(9):
                say(f"EXT4-fs error: line {n}")
        elif does == "flood" and batch:   # more than any limit lets through, also /dev/kmsg's own
            with open("/dev/kmsg", "w") as f:
                for n in range(150):
                    f.write(f"EXT4-fs error: flood {n}\n")
                    f.flush()
        return word
FORMAT = Tba()
'''
TBA_RUN = r'''
import json, os, shutil, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, "tools/corpus/phase2")
import batch, envlib as el
el.use("tba")
top = Path(sys.argv[1])
(top / "tree/cases/TBA-VAL-A-001").mkdir(parents=True)
(top / "tree/cases/TBA-VAL-A-001/subject").write_bytes(b"x" * 5000)
names = ["good-1", "oops", "good-2", "hangs-once", "good-3", "taints", "good-4", "late", "good-5", "leaves", "good-6", "chatty", "chatty-2", "flood", "hangs", "good-7"]
for name in names:
    img = top / f"{name}-img0.dd"
    subprocess.run(["truncate", "-s", "8M", img], check=True)
    subprocess.run(["mkfs.ext4", "-q", "-F", "-L", name.rstrip("-12345678"), "-U", "5f3b1c2a-0d4e-4a6b-9c11-0000000000a1", "-d", top / "tree", img], check=True, capture_output=True, env=el.tool_env())
def look(name):
    try:
        res = el.vm_job(top / f"{name}-img0.dd", ["read", "--opts", "", "--case", "TBA-VAL-A-001"], work=top, label=name)
        return [res["words"], res["volume_word"], [x.split("] ", 1)[1] for x in el.kernel_problems(res["dmesg"])]]
    except el.Fatal as e:
        return str(e)
fresh = lambda: [shutil.copyfile(top / f"{n}-img0.dd", top / f"{n}.keep") for n in names]
fresh()
with batch.Server() as s:
    new = {n: look(n) for n in names}
    late = batch.settled()
for n in names:
    shutil.copyfile(top / f"{n}.keep", top / f"{n}-img0.dd")
old = {n: look(n) for n in names if n != "hangs"}
print(json.dumps({"new": new, "old": old, "late": late, **s.counts}))
'''
failures = 0


def tba_batch(tree, top):
    """A batch in which some volumes break the VM: every other one gives what it gives alone."""
    skill = tree / ".claude/skills/corpus-tba/scripts"
    skill.mkdir(parents=True)
    (skill / "phase2.py").write_text(TBA)
    (top / "tba").mkdir()
    r = subprocess.run([sys.executable, "-c", TBA_RUN, str(top / "tba")], cwd=tree, env=dict(os.environ, CORPUS_ENV="/opt/corpus/env.tsv", CORPUS_VM_LIMIT="15"),
                       capture_output=True, text=True)
    print("     " + r.stderr.strip().replace("\n", "\n     "))
    got = json.loads(r.stdout.splitlines()[-1]) if r.returncode == 0 else {"new": {}, "old": {}, "late": None, "jobs": 0, "boots": 0, "again": 0}
    check("did not come back at the access of /cases/TBA-VAL-A-001" in str(got["new"].pop("hangs", "")), "tba: an image that hangs alone too fails, and says where", got)
    flood = [got[k].pop("flood", None) for k in ("new", "old")]
    check(flood[0] and len(flood[0][2]) >= 150, "tba: a batch VM's kernel drops no line to a rate limit", flood[0] and len(flood[0][2]))
    check(got["old"] and got["new"] == got["old"], "tba: every other image gives what it gives alone", got)
    said = {x.split(":")[1].split("-img0")[0].strip(): x for x in r.stderr.splitlines() if "run again alone, " in x and "job(s)" not in x}
    check({"oops", "hangs-once", "taints", "late", "hangs"} <= set(said) <= {"oops", "hangs-once", "taints", "late", "hangs"},
          "tba: a crash, a hang, a taint and a late line are run again alone", said)
    check("good" not in "".join(said) and got["late"] == [], "tba: no other image is", (said, got["late"]))


DISK_COUNT = 58


def many_disks(tree, top):
    """More disks than the machine's own PCI slots take: each comes up under its name, in the order given."""
    disks = [top / "many" / f"d{n}.dd" for n in range(DISK_COUNT)]
    disks[0].parent.mkdir()
    for n, d in enumerate(disks):
        d.write_bytes(bytes([n]) * 4096)
    job = ("import sys; sys.path.insert(0, sys.argv[1]); import formats; "
           "got = [n for n in range(int(sys.argv[2])) if open('/dev/vd' + formats.disk_letters(n), 'rb').read(1) == bytes([n])]; print('disks', len(got))")
    subprocess.run(["sync"], check=True)
    r = subprocess.run(["sh", str(tree / VM_RUN), *[x for d in disks for x in ("--disk", str(d))], "--", "sh", "-c",
                        "mount -t devtmpfs dev /dev 2>/dev/null; exec python3 -c \"$0\" \"$1\" \"$2\"", job, str(tree / "tools/corpus/phase2"), str(DISK_COUNT)],
                       capture_output=True, text=True, timeout=600)
    check(f"disks {DISK_COUNT}" in r.stdout, f"{DISK_COUNT} disks in one VM, each under its name", r.stdout[-600:] + r.stderr[-600:])


def tro_words(tree, top):
    """The words of the reader run (vmjob.open_reader, read_only, shut_down): a boot for each volume."""
    skill = tree / ".claude/skills/corpus-tro/scripts"
    skill.mkdir(parents=True)
    (skill / "phase2.py").write_text(TRO)
    (top / "tro").mkdir()
    r = subprocess.run([sys.executable, "-c", TRO_RUN, str(top / "tro")], cwd=tree, env=dict(os.environ, CORPUS_ENV="/opt/corpus/env-fat.tsv"),
                       capture_output=True, text=True)
    got, seen = json.loads(r.stdout.splitlines()[-1]) if r.returncode == 0 else ({}, {})
    folder = ["/cases/TRO-VAL-BAD-001" + x for x in ("", "/near", "/near/deep", "/near/deep/file", "/subject")]
    check([seen.get(x) for x in ("near-bad", "near-context", "both-context")] == [[0, folder], [1, folder], [1, folder]],
          "tro: all of the case's folder is read, its context last, with its kernel lines", seen)
    check(seen.get("slow") == "error-on-access" and "once more with a quiet console" in r.stderr, "tro: a slow access gets a second, longer run, which ends with the word of a folder that is not there", (seen.get("slow"), r.stderr[-500:]))
    only, goes = "read-only-only", "goes-read-only"
    for name, want in {"rw": ["reads-as-valid"] * 3 + [{"TRO-VAL-ALSO-001": ["uses-redundant-copy"]}, False, 0, 0], "asked-ro": ["reads-as-valid"] * 3 + [{}, False, 0, 0],
                       "refuses-rw": [only] * 3 + [{}, True, 1, 0], "sets-ro": [only] * 3 + [{}, True, 0, 0],
                       "sets-ro-bad": [only, only, "error-on-access", {"TRO-VAL-BAD-001": [only]}, True, 0, 1],
                       "falls-back": [only] * 3 + [{}, True, 0, 0], **dict.fromkeys(("goes-ro", "emergency-ro"), [goes, goes, "error-on-access", {"TRO-VAL-BAD-001": [goes]}, False, 0, 1]),
                       **dict.fromkeys(("shut-ext4", "shut-xfs"), ["error-on-access"] * 3 + [{}, False, 0, 0]),
                       "lists-subject": ["reads-as-valid", "reads-as-valid", "error-on-access", {}, False, 0, 0],
                       "lists-other": ["reads-as-valid", "reads-as-valid", "error-on-access", {}, False, 0, 1],
                       "near-bad": ["reads-as-valid", "reads-as-valid", "error-on-access", {}, False, 0, 1],
                       "near-context": ["reads-as-valid"] * 3 + [{}, False, 0, 0],
                       "both-context": ["reads-as-valid", "reads-as-valid", "error-on-access", {}, False, 0, 1],
                       "no-subject": ["reads-as-valid"] * 3 + [{}, False, 0, 0],
                       "refuses-both": ["refuses"] * 3 + [{}, False, 1, 1]}.items():
        check(got.get(name) == want, f"tro: {name}", (got.get(name), want, r.stderr[-1500:]))


def check(cond, what, detail=""):
    global failures
    print(f"{'ok  ' if cond else 'FAIL'} {what}" + (f": {detail}" if detail and not cond else ""))
    failures += 0 if cond else 1


TSB = r'''
import formats
class Tsb(formats.Format):
    CONTENT_STREAM = 2
    PACKAGES = ("e2fsprogs",)
    MOUNT_TYPE = "ext4"
    HOST_TOOLS = ("debugfs",)
    DRIVER_CREATED = ("/", "/lost+found")
    KERNEL_PROBLEMS = "EXT4-fs error"
    def dump_commands(self, el, disks, numbers):
        return [["dumpe2fs", d] for d in disks]
    def oracle(self, lines, facts, volume):
        return []
FORMAT = Tsb()
'''
TALLY_TSB = r'''
import re, subprocess
import fixturelib as fl
VOLUME_PREFIXES = ("tsb:sb.",)
VOCABULARY = [("tsb:inode.size", "number", "", "raw", ""), ("tsb:inode.uid", "number", "", "raw", "")]
def facts(img):
    objects = []
    for path in ("/cases/TSB-VAL-A-001/subject", "/cases/TSB-VAL-B-001/subject"):
        said = subprocess.run(["debugfs", "-R", f"stat {path}", str(img)], env=fl.tool_env("tsb"), capture_output=True, text=True).stdout
        m = re.search(r"User:\s+(\d+).*?Size: (\d+)", said, re.S)
        objects += [{"path": path, "tsb:inode.uid": int(m[1]), "tsb:inode.size": int(m[2])}] if m else []
    return {"volume": {}, "objects": objects, "errors": []}
'''


def tsb_bases(tree, top):
    """Three designs, two of them on one shared base: built, observed one by one and in one batch, and replayed."""
    skill, cat = tree / ".claude/skills/corpus-tsb/scripts", tree / "catalog/tsb"
    for d in (skill, cat / "designs", tree / "images/tsb", top / "store/tsb"):
        d.mkdir(parents=True)
    (skill / "phase2.py").write_text(TSB)
    (tree / "tools/corpus/common/tally_tsb.py").write_text(TALLY_TSB)
    ids = {"tsb-edit-a": "TSB-VAL-A-001", "tsb-edit-b": "TSB-VAL-B-001", "tsb-edit-own": "TSB-VAL-A-001"}
    write = lambda c: {"argv": ["$CONTENT", "write", f"$MOUNT/cases/{c}/subject", "--seed", "$SEED", "--identity", f"/cases/{c}/subject", "--size", "9000"]}  # noqa: E731
    for slug, c in ids.items():
        (cat / "designs" / f"{slug}.json").write_text(json.dumps({
            "slug": slug, "purpose": "test", "shows": {c: "test"}, **({"seed": "tsb-edits"} if slug != "tsb-edit-own" else {}),
            "configuration": {"size": "8M", "format": ["mkfs.ext4", "-q", "-F", "-b", "4096", "-U", "5f3b1c2a-0d4e-4a6b-9c11-0000000000b1"]},
            "steps": [{"argv": ["mkdir", "$MOUNT/cases/TSB-VAL-A-001", "$MOUNT/cases/TSB-VAL-B-001"]}, write("TSB-VAL-A-001"), write("TSB-VAL-B-001"),
                      {"where": "host", "case": [c], "argv": ["debugfs", "-w", "-R", f"set_inode_field /cases/{c}/subject uid 77", "$IMG"]}]}))
    (cat / "cases.jsonl").write_text("".join(json.dumps({"id": c}) + "\n" for c in sorted(set(ids.values()))))
    (cat / "tally-rules.tsv").write_text("id\trule\tnote\n" + "".join(f"{c}\ttsb:inode.uid=77\t\n" for c in sorted(set(ids.values()))))
    env = dict(os.environ, CORPUS_ENV="/opt/corpus/env.tsv", CORPUS_IMAGE_STORE=str(top / "store"), CORPUS_WORK_ROOT=str(top))
    run = lambda *a: subprocess.run([*a], cwd=tree, env=env, capture_output=True, text=True)  # noqa: E731
    load = lambda p: json.loads((tree / p).read_text())  # noqa: E731
    for slug in ids:
        r = run("bash", "tools/corpus/phase2/build-design.sh", slug)
        check(f"replay {slug}:" in r.stdout and "tallies the same" in r.stdout and "NOT CLEAN: lint-fixture" in r.stdout, f"tsb: {slug} built, observed and replayed", r.stdout + r.stderr)
    bases = sorted(p.name for p in (top / "corpus-bases/tsb").iterdir() if p.is_dir())
    check(len(bases) == 2 and bases[1].startswith(bases[0] + "-replay-"), "tsb: one base for the two designs, and one for their replays", bases)
    logs = {s: load(f"images/tsb/{s}.build.json")["log"] for s in ids}
    argvs = {s: [[a.replace(s, "SLUG") for a in e["argv"]] for e in log if e["kind"] == "run"] for s, log in logs.items()}
    check(argvs["tsb-edit-a"][:-1] == argvs["tsb-edit-b"][:-1] and len(argvs["tsb-edit-a"]) == len(argvs["tsb-edit-own"]), "tsb: a log on a base has every step", argvs)
    seeds = {s: {r["seed"] for x in map(json.loads, (tree / f"images/tsb/{s}.view.jsonl").read_text().splitlines()) for r in (x.get("content") or {}).get("ranges", [])} for s in ids}
    check(seeds == {"tsb-edit-a": {"tsb-edits"}, "tsb-edit-b": {"tsb-edits"}, "tsb-edit-own": {"tsb-edit-own"}}, "tsb: the contents of a shared base are made from its seed", seeds)
    seen = lambda: {s: (json.dumps(load(f".corpus-work/tsb/observe/{s}.observation.json")["cases"]), (tree / f"images/tsb/{s}.view.jsonl").read_text(),  # noqa: E731
                        (tree / f"images/tsb/{s}.dump.txt").read_text(), json.dumps(load(f"images/tsb/{s}.tally.json"))) for s in ids}
    alone = seen()
    r = run(sys.executable, "tools/corpus/phase2/observe.py", *ids, "--work", str(top / "many"))
    check(r.returncode == 0 and r.stdout.count("observe tsb-edit") == 3 and "in 1 boot(s), 0 run again alone" in r.stderr and seen() == alone,
          "tsb: three fixtures observed in one boot give what each gave alone", r.stdout + r.stderr)
    r = run(sys.executable, "tools/corpus/phase2/observe.py", "tsb-edit-a", "tsb-none", "tsb-edit-b", "--work", str(top / "many"))
    check(r.returncode != 0 and r.stdout.count("observe tsb-edit") == 2, "tsb: one that fails does not stop the others", (r.returncode, r.stdout + r.stderr))


TRP_CHECK = r'''
    EDIT_TOOLS = "debugfs"
    def check(self, el, img, others, volume):
        run = el.run_tool([el.tool("e2fsck"), "-f", "-y", img], shown=["e2fsck", "-f", "-y", img.name])
        return {"runs": [run], "state": {0: "clean", 1: "fixed"}.get(run["exit"], "abort"), "repaired": run["exit"] == 1}
FORMAT'''


def trp_repairs(tree, top):
    """Volumes that the driver refuses (no journal inode) and e2fsck fixes; most of the edits also destroy something else: the checker word says what
    the repaired copy lacks."""
    skill, cat = tree / ".claude/skills/corpus-trp/scripts", tree / "catalog/trp"
    for d in (skill, cat / "designs", tree / "images/trp", top / "store/trp"):
        d.mkdir(parents=True)
    named = lambda text: text.replace("tsb", "trp").replace("TSB", "TRP").replace("Tsb", "Trp")  # noqa: E731
    (skill / "phase2.py").write_text(named(TSB).replace("\nFORMAT", TRP_CHECK))
    (tree / "tools/corpus/common/tally_trp.py").write_text(named(TALLY_TSB).replace('VOCABULARY = [', 'VOCABULARY = [("trp:sb.backup", "number", "", "raw", ""), ').replace(
        '{"volume": {}', '{"volume": {"trp:sb.backup": int("Journal backup" in subprocess.run(["dumpe2fs", "-h", str(img)], env=fl.tool_env("trp"), capture_output=True, text=True).stdout)}'))
    a, b = "/cases/TRP-VAL-A-001/subject", "/cases/TRP-VAL-B-001/subject"
    edits = {"trp-4k-same": [], "trp-4k-own": [], "trp-4k-lost": [f"unlink {b}", f"clri {b}"], "trp-4k-moved": [f"unlink {a}"], "trp-4k-bytes": [f"zap_block -f {a} -p 0x41 1"],
             "trp-4k-owner": [f"set_inode_field {b} gid 78"], "trp-4k-lost-own": [f"unlink {b}"]}
    edits["trp-4k-lost"].reverse()
    write = lambda p: {"argv": ["$CONTENT", "write", f"$MOUNT{p}", "--seed", "$SEED", "--identity", p, "--size", "9000"]}  # noqa: E731
    for slug, more in edits.items():
        (cat / "designs" / f"{slug}.json").write_text(json.dumps({
            "slug": slug, "purpose": "test", "refuses": True, "shows": {"TRP-VAL-A-001": "test"}, **({"seed": "trp-4k-edits"} if "own" not in slug.split("-") else {}),
            "configuration": {"size": "8M", "format": ["mkfs.ext4", "-q", "-F", "-b", "4096", "-U", "5f3b1c2a-0d4e-4a6b-9c11-0000000000b2"]},
            "steps": [{"argv": ["mkdir", "$MOUNT/cases/TRP-VAL-A-001", "$MOUNT/cases/TRP-VAL-B-001"]}, write(a), write(b),
                      *({"where": "host", "case": ["TRP-VAL-A-001"], "argv": ["debugfs", "-w", "-R", x, "$IMG"]} for x in [*more, "set_inode_field <8> block[0] 0", "set_super_value jnl_backup_type 0"])]}))
    (cat / "cases.jsonl").write_text(json.dumps({"id": "TRP-VAL-A-001"}) + "\n")
    (cat / "tally-rules.tsv").write_text("id\trule\tnote\nTRP-VAL-A-001\ttrp:sb.backup=0\t\n")
    env = dict(os.environ, CORPUS_ENV="/opt/corpus/env.tsv", CORPUS_IMAGE_STORE=str(top / "store"), CORPUS_WORK_ROOT=str(top))
    got, said = {}, {}
    for slug in edits:
        r = subprocess.run(["bash", "tools/corpus/phase2/build-design.sh", slug], cwd=tree, env=env, capture_output=True, text=True)
        f = tree / f".corpus-work/trp/observe/{slug}.observation.json"
        o = json.loads(f.read_text()) if f.is_file() else {"cases": {"TRP-VAL-A-001": {}}}
        got[slug], said[slug] = o.get("repair_reference") or {}, (o["cases"]["TRP-VAL-A-001"].get("reader"), o["cases"]["TRP-VAL-A-001"].get("checker"))
        if not f.is_file():
            print(r.stdout[-1500:] + r.stderr[-1500:])
    check(said == {s: ("refuses", "fix-no-loss" if s in ("trp-4k-same", "trp-4k-own") else "fix-discards-data") for s in edits}, "trp: the words of a refused volume's repair", (said, got))
    check({s: "shared base" in x.get("from", "") for s, x in got.items()} == {s: "own" not in s.split("-") for s in edits}, "trp: the base's own disks, or the log built again", got)
    has = lambda s, text: any(x.startswith(text) for x in got[s].get("lacks", []))  # noqa: E731
    check(has("trp-4k-lost", f"{b}: gone") and has("trp-4k-lost-own", f"{b}: moved to /lost+found/") and has("trp-4k-moved", f"{a}: moved to /lost+found/")
          and has("trp-4k-bytes", f"{a}: other content") and has("trp-4k-owner", f"{b}: other ") and not has("trp-4k-owner", a), "trp: what each repaired copy lacks", got)


def main():
    if os.name != "posix" or os.geteuid() != 0 or not all(
            Path("/opt/corpus", f).is_file() for f in ("env.tsv", "env-squashfs.tsv", "env-lvm.tsv", "env-fat.tsv")):
        print("test_e2e: needs WSL as root and what corpus-base-setup and corpus-host-setup install in /opt/corpus")
        return 2
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    top = Path(tempfile.mkdtemp(prefix="corpus-e2e-", dir="/root"))   # not /tmp: the VM has its own
    try:
        tree = top / "repo"
        for part in ("tools/corpus", ".claude/skills", "schemas"):
            shutil.copytree(REPO / part, tree / part, ignore=shutil.ignore_patterns("__pycache__"))
        if not only or "many" in only:
            many_disks(tree, top)
        if not only or "tro" in only:
            tro_words(tree, top)
        if not only or "tba" in only:
            tba_batch(tree, top)
        if not only or "tsb" in only:
            tsb_bases(tree, top)
        if not only or "trp" in only:
            trp_repairs(tree, top)
        for fs, plugin, tally, env_file in (("tsq", TSQ, TALLY_TSQ, "env-squashfs.tsv"), ("tmd", TMD, TALLY_TMD, "env.tsv"),
                                            ("tvg", TVG, TALLY_TVG, "env-lvm.tsv"), ("tft", TFT, TALLY_TFT, "env-fat.tsv"), ("tjr", TJR, TALLY_TJR, "env.tsv"), ("tou", TOU, TALLY_TOU, "env-udf.tsv")):
            if only and fs not in only:
                continue
            if fs == "tou" and not (tree / ".claude/skills/corpus-host-setup/scripts/oldjob.c").is_file():
                print("skip tou: no old-vm.sh with oldjob.c in corpus-host-setup")
                continue
            design = {**DESIGNS[fs], "shows": dict.fromkeys(RULES[fs], "test")}
            slug = design["slug"]
            skill, cat = tree / ".claude/skills" / f"corpus-{fs}" / "scripts", tree / "catalog" / fs
            for d in (skill, cat / "designs", tree / "images" / fs, top / "store" / fs):
                d.mkdir(parents=True)
            (skill / "phase2.py").write_text(plugin)
            (skill / "lvm.conf").write_text(LVM_CONF)
            (tree / "tools/corpus/common" / f"tally_{fs}.py").write_text(tally)
            (cat / "designs" / f"{slug}.json").write_text(json.dumps(design))
            (cat / "cases.jsonl").write_text("".join(json.dumps({"id": c}) + "\n" for c in RULES[fs]))
            (cat / "tally-rules.tsv").write_text("id\trule\tnote\n" + "".join(f"{c}\t{r}\t\n" for c, r in RULES[fs].items()))
            env = dict(os.environ, CORPUS_ENV=f"/opt/corpus/{env_file}", CORPUS_IMAGE_STORE=str(top / "store"),
                       CORPUS_WORK_ROOT=str(top))
            env.pop("CORPUS_PLUGINS", None)
            run = lambda *a: subprocess.run([sys.executable, *a], cwd=tree, env=env, capture_output=True, text=True)  # noqa: E731
            if fs == "tft":   # first a plug-in that does not say what msdos does to a case's folder
                (skill / "phase2.py").write_text(plugin.replace("def case_folder", "def no_case_folder"))
                run("tools/corpus/common/new-fixture.py", fs, slug)
                r = run("tools/corpus/phase2/build.py", slug, "--work", str(top / "cut"))
                check(r.returncode == 1 and "under another name" in r.stdout, "tft: names the driver cuts fail the build", r.stdout + r.stderr)
                (skill / "phase2.py").write_text(plugin)
            if fs == "tmd":   # TMD-VAL-BAD-001's rule is the size, which its edit does not change
                run("tools/corpus/common/new-fixture.py", fs, slug)
                r = run("tools/corpus/phase2/build.py", slug, "--work", str(top / "cut"))
                check(r.returncode == 1 and "TMD-VAL-BAD-001 at /cases/TMD-VAL-BAD-001/subject" in r.stdout, "tmd: a rule that holds before the edit fails the build", r.stdout + r.stderr)
                (cat / "rule-ok.tsv").write_text("check\tid\treason\nheld-before\tTMD-VAL-BAD-001\tthe tally does not read the extent header\n")
            r = subprocess.run(["bash", "tools/corpus/phase2/build-design.sh", slug], cwd=tree, env=env, capture_output=True, text=True)
            r_build = r
            print("     " + r.stdout.strip().replace("\n", "\n     ") + (("\n" + r.stderr.strip()) if r.stderr.strip() else ""))
            check(f"replay {slug}:" in r.stdout and "tallies the same" in r.stdout, f"{fs}: built, tallied, observed and replayed")
            if failures:
                continue
            check(r.returncode == 1 and "lint-fixture reports problems" in r.stdout.split("NOT CLEAN: ")[-1] and "rules-missing" in r.stdout
                  and ("the observation shows what" in r.stdout) == (fs in ("tmd", "tou")),   # tou: UDF warns of each place without an anchor
                  f"{fs}: a lint problem fails the build", r.returncode)
            load = lambda p: json.loads(p.read_text())  # noqa: E731
            man, tal, obs = load(tree / f"images/{fs}/{slug}.manifest.json"), load(tree / f"images/{fs}/{slug}.tally.json"), \
                load(tree / f".corpus-work/{fs}/observe/{slug}.observation.json")
            check((obs.get("checker_state") is None) == ("checker_run" not in obs), f"{fs}: the state of the checker run")
            view = [json.loads(x) for x in (tree / f"images/{fs}/{slug}.view.jsonl").read_text().splitlines()[1:]]
            files = [x for x in view if x["type"] == "file" and x.get("content")]
            kinds = {(r["kind"], r.get("stream")) for x in files for r in x["content"].get("ranges", [])}
            check(("content" not in obs and all("ranges" in x["content"] for x in files) and ("content", 2) in kinds) if fs in RANGED else not kinds, f"{fs}: what every byte of a file is",
                  [obs.get("content"), kinds])
            check(obs["disagreements"] == [] and all(tal["cases"][c]["count"] == (2 if c == "TVG-VAL-SEG-001" else 1) for c in RULES[fs]), f"{fs}: every case held, no disagreement")
            volume = json.loads((tree / f"images/{fs}/{slug}.view.jsonl").read_text().splitlines()[0])["volume"]
            kernels = {a[a.index("--kernel") + 1] for e in load(tree / f"images/{fs}/{slug}.build.json")["log"] for a in [e.get("argv") or []]
                       if "--kernel" in a}
            check(kernels == {"tsq": set(), "tmd": {"7.3"}, "tjr": {"7.3"}, "tou": {"7.3-all", "2.6.12-all", "2.6.37-all"}}.get(fs, {"7.3-all"}), f"{fs}: the environment file's kernel", kernels)
            words = {(c.get("reader"), c.get("checker")) for c in obs["cases"].values()}
            log = (top / f"corpus-observe-{slug}/{slug}/vm-view.dmesg.log").read_text().split("corpus-job: ")
            check(len(log) == 2 and "Linux version" in log[0], f"{fs}: the kernel log says where the job starts")
            check(obs.get("volume") == ({k: volume[k] for k in ("bytes", "tsq:mount_options")} if fs == "tsq" else None) and ("volume" in obs) == (fs == "tsq"),
                  f"{fs}: the observation has the volume keys the format names, if any", obs.get("volume"))
            if fs == "tmd":
                check([e["role"] for e in man["images"]] == ["image", "log"] and man["missing_devices"] == [{"device": 2, "role": "spare"}]
                      and "nodiscard" in man["views"][0]["mount"] and not list((top / "store" / fs).glob(f"{slug}-img2.*"))
                      and "missing-devices" not in r_build.stdout, "tmd: a device left out is not stored, the manifest names it, and the view's options know it", man)
            if fs == "tsq":
                check(words == {("reads-as-valid", None)} and "checker_run" not in obs, "tsq: a reader word and no checker word", words)
                check([x["exit"] for x in obs["other_readers"]] == [0], "tsq: the other reader's run is kept")
                check("/late" in (tree / f"images/{fs}/{slug}.view.jsonl").read_text(), "tsq: a host step takes files from the source tree")
                rec = tree / f"images/{fs}/{slug}.build.json"
                kept = rec.read_text()
                check("elsewhere" not in r.stdout, "tsq: a case held by its own subject", r.stdout)
                rec.write_text(kept.replace('"TSQ-VAL-FILE-001"', '"TSQ-VAL-FILE-001", "TSQ-VAL-FILE-002"', 1))
                r = subprocess.run([sys.executable, "tools/corpus/phase2/observe.py", slug, "--work", str(top / "again")], cwd=tree, env=env,
                                   capture_output=True, text=True)
                check(r.returncode == 1 and "no /cases/<ID> for TSQ-VAL-FILE-002" in r.stdout, "tsq: a case without its folder is our error", r.stdout + r.stderr)
                (skill / "phase2.py").write_text(plugin + "FORMAT.CASE_FOLDERS = False\n")
                r = run("tools/corpus/phase2/observe.py", slug, "--work", str(top / "again"))
                again = load(tree / f".corpus-work/{fs}/observe/{slug}.observation.json")["cases"] if r.returncode == 0 else {}
                check(again.get("TSQ-VAL-FILE-002", {}).get("reader") == "reads-as-valid", "tsq: a state of the volume has the mount's word", r.stdout + r.stderr)
                (skill / "phase2.py").write_text(plugin)
                rec.write_text(kept.replace('"log": [', '"log": [{"timestamp": "2026-01-01T00:00:00.000Z", "on": "linux-host", "kind": "note", "text": "mount: -o nosuchoption"},', 1))
                r = run("tools/corpus/phase2/observe.py", slug, "--work", str(top / "again"))
                check(r.returncode == 1 and "says nothing about the volume" in r.stdout and "nosuchoption" in r.stdout,
                      "tsq: an option the driver does not know is no refusal", r.stdout + r.stderr)
                rec.write_text(kept)
                rows = (tree / f".corpus-work/{fs}/observe/{slug}.registry.md").read_text()
                (cat / "rules.md").write_text("# tsq\n\n## 8. Scoped view keys\n\n| Key | Meaning | Kind | Encoding | Source |\n|---|---|---|---|---|\n" + rows)
                unsaid = cat / "designs" / "tsq-new.json"
                unsaid.write_text(json.dumps(dict(design, slug="tsq-new", shows={"TSQ-VAL-FILE-001": " "})))
                r = subprocess.run(["bash", "tools/corpus/phase2/build-design.sh", "tsq-new"], cwd=tree, env=env, capture_output=True, text=True)
                check(r.returncode == 1 and 'NOT CLEAN: "shows" has no line for' in r.stdout and "TSQ-VAL-FILE-001" in r.stdout and not list((tree / f"images/{fs}").glob("tsq-new*")),
                      "tsq: a new design that does not say what a wrong reader returns is not built", r.stdout + r.stderr)
                unsaid.unlink()
                design_run = lambda: subprocess.run(["bash", "tools/corpus/phase2/build-design.sh", slug], cwd=tree, env=env, capture_output=True, text=True)  # noqa: E731
                r = design_run()
                check(r.returncode == 0 and "fill-left" in r.stdout and "NOT CLEAN" not in r.stdout, "tsq: only the readme's purpose left is a clean build", r.stdout + r.stderr)
                rules = (cat / "tally-rules.tsv").read_text()
                (cat / "tally-rules.tsv").write_text(rules.replace("70000", "70001"))
                r = design_run()
                check(r.returncode == 1 and "NOT CLEAN: the tally misses aimed cases after 2 builds: " in r.stdout and "TSQ-VAL-FILE-001" in r.stdout.split("NOT CLEAN")[1] and "replay " in r.stdout
                      and "build 3 of 3" not in r.stdout, "tsq: two builds that miss the same case fail the build", r.stdout + r.stderr)
                check(not any(e.get("on") == "build-vm" for e in load(tree / f"images/{fs}/{slug}.build.json")["log"]), "tsq: no VM in the build")
                check(len(load(tree / f"images/{fs}/{slug}.build.json").get("design", "")) == 64, "tsq: the build record has the design's hash")
            elif fs == "tvg":
                check([e["role"] for e in man["images"]] == ["image"] + ["pv"] * 4 and words == {("reads-as-valid", "fix-no-loss")},
                      "tvg: opened, viewed and read without a mount", words)
                ranges = {json.loads(x)["path"]: json.loads(x)["content"].get("ranges") for x in (tree / f"images/{fs}/{slug}.view.jsonl").read_text().splitlines()[1:]}
                check([(x["kind"], x["length"], x.get("identity")) for x in ranges["/grp/seg-001"] or []] == [("content", 8 << 20, "/grp/seg-001")]
                      and [x["kind"] for x in ranges["/grp/wide"] or []] == ["zero"] and "content" not in obs, "tvg: what every byte of a volume is", (ranges, obs.get("content")))
                check(volume["tvg:pvs"] == 5 and volume["tvg:loop_nodes"], "tvg: the VM has a node for the fifth disk, and loop devices", volume)
                check([("checksum" in " ".join(x["output"])) for x in obs["checker_run"]][:3:2] == [True, False] and obs["kernel_log"]["check"] == [],
                      "tvg: a repair of the active group in the VM, between two checks", obs["checker_run"])
                check([(x["argv"][0], x["exit"]) for x in obs["checker_run"][3:]] == [("thin_check", 0), ("cache_check", 0)],
                      "tvg: thin_check and cache_check on the pools' metadata in the VM", obs["checker_run"][3:])
                check(obs.get("checker_state") == "fixed" and "unchecked" not in obs["cases"]["TVG-VAL-GROUP-001"], "tvg: a case with the whole run's state")
                for state, want in (("clean", "no-change"), (None, None)):
                    (skill / "phase2.py").write_text(plugin + f"Tvg.case_state = lambda self, case, checked: checked['states']['{'pool' if state else 'raid'}']\n")
                    r = run("tools/corpus/phase2/observe.py", slug, "--work", str(top / "again"))
                    again = load(tree / f".corpus-work/{fs}/observe/{slug}.observation.json") if r.returncode == 0 else {"cases": {c: {} for c in RULES[fs]}}
                    one = again["cases"]["TVG-VAL-GROUP-001"]
                    check((one.get("checker"), one.get("unchecked"), again.get("checker_state")) == (want, state is None or None, "fixed") and "checker fixed" in r.stdout,
                          f"tvg: the state of the case's layer from the VM ({state}), the whole run's kept", r.stdout + r.stderr)
                (skill / "phase2.py").write_text(plugin)
                check(tal["cases"]["TVG-VAL-SEG-001"] == dict(tal["cases"]["TVG-VAL-SEG-001"], at="/grp/seg-001#2", count=2) and "case-at" not in r_build.stdout,
                      "tvg: a volume's second segment is an object of its own, which lint finds, and the case's own goes before LVM's spare", tal["cases"])
                far = run("tools/corpus/common/tally.py", "elsewhere", slug)
                check(far.returncode == 0 and "0 case(s)" in far.stdout and "of 1 looked at" in far.stdout, "tvg: a case's own volume by the tally part", far.stdout + far.stderr)
                sums = f"{slug}-img0.vhdx: wrong checksum: tvg:label.mda_bad disk 2"
                check(sums in r_build.stdout and f"checksums {slug}: 1 wrong" in r_build.stdout.split("NOT CLEAN: ")[1], "tvg: a checksum the edit left wrong ends the build not clean", r_build.stdout)
                (cat / "designs" / f"{slug}.json").write_text(json.dumps(dict(design, accepted=[{"text": "mda_bad disk 2", "reason": "the point of the fixture"}])))
                far = run("tools/corpus/common/tally.py", "checksums", slug)
                check(far.returncode == 0 and "0 wrong" in far.stdout and "1 accepted" in far.stdout, "tvg: the design accepts it", far.stdout + far.stderr)
                check("mda_header_1" in (tree / f"images/{fs}/{slug}.dump.txt").read_text(), "tvg: the dump is made in the VM")
            elif fs == "tou":
                check("elsewhere tou-old-kernels: not checked" in r.stdout, "tou: no objects in the tally: the build says that nothing was looked at", r.stdout)
                lines = {x["path"]: x for x in map(json.loads, (tree / f"images/{fs}/{slug}.view.jsonl").read_text().splitlines()[1:])}
                one, two = lines["/cases/TOU-VAL-OLD-001/subject"], lines["/cases/TOU-VAL-OLD-002/subject"]
                check((one["size"], one["mtime"][:10], two["size"]) == (5000, "1970-01-02", 310) and words == {("reads-as-valid", None)},
                      "tou: what three kernels wrote is read back", (one, two, words))
                log = load(tree / f"images/{fs}/{slug}.build.json")["log"]
                ops = [e["argv"] for e in log if e["on"] == "build-vm" and e["kind"] == "run"]
                check(["mount", "-t", "udf", "-o", "bs=2048", "/dev/hda", "$MOUNT"] in ops and ["fill", "$MOUNT/cases/TOU-VAL-OLD-001/subject", "5000", "a"] in ops
                      and ops[-1] == ["poweroff"] and any(e.get("cases_introduced") == ["TOU-VAL-OLD-001"] and e["on"] == "build-vm" for e in log),
                      "tou: each operation is a step of the log", ops)
                jobs = [sorted(f.read_text() for f in (top / f"corpus-{x}-{slug}/{slug}").glob("*.oldjob")) for x in ("build", "replay")]
                check(jobs[0] == jobs[1] and len(jobs[0]) == 2, "tou: the replay runs the same jobs", jobs)
                des = cat / "designs" / f"{slug}.json"
                for steps, said in (([{"kernel": "2.6.12", "argv": ["$CONTENT", "write", "$MOUNT/x"]}], "no operation '$CONTENT'"),
                                    ([{"kernel": "2.6.12", "argv": ["rm", "$MOUNT/nothing"]}], "operation 2 `rm /m/nothing`: No such file or directory")):
                    des.write_text(json.dumps(dict(design, steps=steps)))
                    run("tools/corpus/common/new-fixture.py", fs, slug, "--rebuild")
                    r = run("tools/corpus/phase2/build.py", slug, "--packing", str(des), "--work", str(top / "bad"))
                    check(r.returncode == 1 and said in r.stdout, f"tou: {said}", r.stdout + r.stderr)
                des.write_text(json.dumps(dict(design, writers={"linux": "2.6.12"}, steps=[{"case": ["TOU-VAL-OLD-001"], "argv": ["fill", "$MOUNT/cases/f", "9", "a"]}])))
                run("tools/corpus/common/new-fixture.py", fs, slug, "--rebuild")
                r = run("tools/corpus/phase2/build.py", slug, "--packing", str(des), "--work", str(top / "all-old"))
                rec = load(tree / f"images/{fs}/{slug}.build.json")
                used = [e["argv"][e["argv"].index("--kernel") + 1] for e in rec["log"] if "--kernel" in (e.get("argv") or [])]
                check(r.returncode == 0 and used == ["2.6.12-all"] * 2 and any(d["name"] == "linux" and d["version"].startswith("2.6.12") for d in rec["dependencies"]),
                      "tou: a 2.6 kernel as the design's writer makes every boot", (used, r.stdout + r.stderr))
                # a volume whose space table 2.6.12 rewrites in a form it cannot use at a second mount
                one = {**design["configuration"], "one_boot": True, "format": ["mkudffs", "--u8", "--vid=caf\udce9", *design["configuration"]["format"][1:], "--space=unalloctable"]}
                des.write_text(json.dumps(dict(design, writers={"linux": "2.6.12"}, configuration=one, steps=[
                    {"argv": ["mkdir", "$MOUNT/cases/TOU-VAL-OLD-001"]}, {"case": ["TOU-VAL-OLD-001"], "argv": ["fill", "$MOUNT/cases/TOU-VAL-OLD-001/subject", "6144", "a"]}])))
                run("tools/corpus/common/new-fixture.py", fs, slug, "--rebuild")
                r = [run("tools/corpus/phase2/build.py", slug, "--packing", str(des), "--work", str(top / "one-boot")), run("tools/corpus/common/tally.py", "fixture", slug),
                     run("tools/corpus/common/replay.py", slug, "--work", str(top / "one-boot-replay"))]
                rec = load(tree / f"images/{fs}/{slug}.build.json")
                used = [e["argv"][e["argv"].index("--kernel") + 1] for e in rec["log"] if "--kernel" in (e.get("argv") or [])]
                ops = [e["argv"] for e in rec["log"] if e["on"] == "build-vm" and e["kind"] == "run"]
                check(not any(x.returncode for x in r) and used == ["2.6.12-all"] and ops[1:3] == [["mkdir", "$MOUNT/cases"], ["mkdir", "$MOUNT/cases/TOU-VAL-OLD-001"]]
                      and any(d["name"] == "linux" and d["version"].startswith("2.6.12") for d in rec["dependencies"]),
                      "tou: /cases and the steps in one boot, built and replayed", (used, ops, [x.stdout + x.stderr for x in r]))
                made = next(e for e in rec["log"] if "--u8" in (e.get("argv") or []))
                disks = [(top / f"{x}/{slug}/{slug}-img0.dd").read_bytes().count(b"\x08caf\xe9\0") for x in ("one-boot", "one-boot-replay")]
                check("--vid=caf\ufffd" in made["argv"] and [bytes.fromhex(x) for x in made["argv_raw"].values()] == [b"--vid=caf\xe9"] and disks[0] == disks[1] > 0,
                      "tou: an argument that is not UTF-8 in the log, on the disk and in the replay", (made, disks))
                des.write_text(json.dumps(dict(design, configuration=one, steps=[{"where": "host", "argv": ["true"]}])))
                run("tools/corpus/common/new-fixture.py", fs, slug, "--rebuild")
                r = run("tools/corpus/phase2/build.py", slug, "--packing", str(des), "--work", str(top / "one-boot"))
                check(r.returncode == 1 and "one_boot" in r.stdout, "tou: one boot needs a VM step first", r.stdout + r.stderr)
            elif fs == "tjr":
                text = (tree / f"images/{fs}" / man["views"][0]["file"]).read_text()
                check([v["mount"] for v in man["views"]] == [["ro"]] and "/cases/TJR-VAL-LOG-001/subject" in text, "tjr: a file only the log holds is in the view", (man["views"], text))
                check(words == {("reads-as-valid", "fix-no-loss")} and "replayed" in obs["kernel_log"], "tjr: the case is judged after the replay", (obs["cases"], obs.get("repair_reference")))
                made = next(e for e in load(tree / f"images/{fs}/{slug}.build.json")["log"] if e.get("argv_raw"))
                again = [a for f in (top / f"corpus-replay-{slug}/{slug}").glob("replay-*.jsonl") for x in f.read_text().splitlines() for a in json.loads(x)["argv"]]
                names = [json.loads(x).get("name_raw") for x in (tree / f"images/{fs}/{slug}.view.jsonl").read_text().splitlines()]
                check(made["on"] == "build-vm" and made["argv_raw"] == {"3": b"$MOUNT/raw\xe9".hex()} and any(x.endswith("raw\udce9") for x in again) and b"raw\xe9".hex() in names,
                      "tjr: a name that is not UTF-8 in a VM step", (made, again, names))
                # the design may say what a file holds once the log is replayed
                des, path, zeros = cat / "designs" / f"{slug}.json", "/cases/TJR-VAL-LOG-001/subject", [{"offset": 0, "length": 5000, "kind": "zero"}]
                text = [{"offset": 0, "length": 5000, "kind": "content", "identity": "/x"}]
                for ranges, want in ((text, None), (zeros, f"content of {path} at 0: "), (None, f"content of {path}: the design says that there is no such file")):
                    des.write_text(json.dumps(dict(design, content={path: ranges})))
                    r = run("tools/corpus/phase2/observe.py", slug, "--work", str(top / "again"))
                    odd = load(tree / f".corpus-work/{fs}/observe/{slug}.observation.json").get("content") or []
                    check(r.returncode == 0 and (any(x.startswith(want) for x in odd) if want else not odd), f"tjr: contents after the replay ({want})", (odd, r.stdout + r.stderr))
                # a replay that the driver refuses: nothing of the volume as it lies is compared with what the log gives
                des.write_text(json.dumps(dict(design, content={path: zeros}, refuses=True)))
                (skill / "phase2.py").write_text(plugin.replace('return ["ro"] if', 'return ["ro", "data=journal", "delalloc"] if') + "Tjr.check = lambda *a: None\n")   # no repair to compare
                r = run("tools/corpus/phase2/observe.py", slug, "--work", str(top / "again"))
                odd = load(tree / f".corpus-work/{fs}/observe/{slug}.observation.json").get("content")
                check(r.returncode == 0 and "the driver refuses it" in r.stdout and not odd, "tjr: a refused replay has no content problems", (odd, r.stdout + r.stderr))
                des.write_text(json.dumps(design))
                (skill / "phase2.py").write_text(plugin.replace('return ["ro"] if', 'return ["ro", "noload"] if'))
                r = run("tools/corpus/phase2/observe.py", slug, "--work", str(top / "again"))
                check(r.returncode == 1 and "which replay nothing" in r.stdout, "tjr: the options of view_options are no replay", r.stdout + r.stderr)
                for change, want in ((("facts[", "None and facts["), "boot of the reader run"), (('"ro", "noload"]', '"ro"]'), "boot of the view of the volume as it lies"), (("", ""), "")):
                    text = plugin.replace('return ["ro"] if facts[', 'return None if facts[') if "reader" in want else plugin.replace(*change)
                    (skill / "phase2.py").write_text(text + 'Tjr.REPLAY_LINES = "recovery complete"\n')
                    r = run("tools/corpus/phase2/observe.py", slug, "--work", str(top / "again"))
                    check((r.returncode == 1 and want in r.stdout) if want else r.returncode == 0, f"tjr: a log replay in the {want or 'boots that name it'}", r.stdout + r.stderr)
            elif fs == "tft":
                lines = [json.loads(x) for x in (tree / f"images/{fs}/{slug}.view.jsonl").read_text().splitlines()[1:]]
                check(words == {("reads-as-valid", "no-change")} and not any("object" in x for x in lines)
                      and {x["path"]: x["size"] for x in lines if x["type"] == "file"} == {"/cases/name001/subject": 100, "/cases/name002/subject": 200}
                      and tal["cases"]["TFT-VAL-NAME-002"]["at"] == "/cases/name002/subject", "tft: each case in its own folder, no object numbers", (words, lines))
                rec, des = tree / f"images/{fs}/{slug}.build.json", cat / "designs" / f"{slug}.json"
                notes = [e["text"] for e in load(rec)["log"] if e["kind"] == "note" and e["text"].startswith("disk cache: ")]
                check(len(notes) == 2 and f"{slug}-img0.dd has 4195328 bytes" in notes[0], "tft: a disk of an odd size is written, and each boot's note says how", notes)
                rec.write_text(rec.read_text().replace('"msdos"', '"ext4"'))   # a driver that refuses the volume
                r = run("tools/corpus/phase2/observe.py", slug, "--work", str(top / "again"))
                check(r.returncode == 1 and "the driver refuses the volume" in r.stdout and "TFT-VAL-NAME-001, TFT-VAL-NAME-002" in r.stdout,
                      "tft: a refusal nobody expects stops observe", r.stdout + r.stderr)
                des.write_text(json.dumps(dict(design, refuses=True)))
                r = run("tools/corpus/phase2/observe.py", slug, "--work", str(top / "again"))
                again = load(tree / f".corpus-work/{fs}/observe/{slug}.observation.json")["cases"]
                check(r.returncode == 0 and "refuses the view (expected), the driver refuses the reader run (expected)" in r.stdout
                      and {c["reader"] for c in again.values()} == {"refuses"}, "tft: an expected one is said in the summary line", r.stdout + r.stderr)
                rec.write_text(rec.read_text().replace('"ext4"', '"msdos"'))
                des.write_text(json.dumps(dict(design, context={"TFT-VAL-NAME-001": {"near": "to compare with"}})))
                r = run("tools/corpus/phase2/observe.py", slug, "--work", str(top / "again"))
                check(r.returncode == 1 and "names what the volume does not have: TFT-VAL-NAME-001: near" in r.stdout, "tft: context that is not there stops observe", r.stdout + r.stderr)
                des.write_text(json.dumps(design))
                (skill / "phase2.py").write_text(plugin + "Tft.read_case = lambda self, vm, case: 'reads-as-valid'\n")
                r = run("tools/corpus/phase2/observe.py", slug, "--work", str(top / "again")), run("tools/corpus/phase2/observe.py", slug, "--unexpected")
                check(r[0].returncode == 0 and r[1].returncode == 1 and "not read: 2 object(s) of TFT-VAL-NAME-001, the first /cases/name001" in r[1].stdout,
                      "tft: what the reader run does not read ends the build not clean", [x.stdout + x.stderr for x in r])
                (skill / "phase2.py").write_text(plugin)
                des.write_text(json.dumps(dict(design, steps=design["steps"] + [{"argv": ["$CONTENT", "write", "$MOUNT/cases/f", "--seed", "$SEED", "--identity", "/z", "--size", "9000000"]}])))
                run("tools/corpus/common/new-fixture.py", fs, slug, "--rebuild")
                r = run("tools/corpus/phase2/build.py", slug, "--packing", str(des), "--work", str(top / "full"))
                check(r.returncode == 1 and "exact_size" in r.stdout and "restarting" not in rec.read_text(), "tft: a full disk of an exact size is not doubled", r.stdout + r.stderr)
            else:
                check([e["role"] for e in man["images"]] == ["image", "log"], "tmd: the second disk's role is the design's")
                each = {k: (v["reader"], v["checker"]) for k, v in obs["cases"].items()}
                check(each == {"TMD-VAL-BAD-001": ("error-on-access", "fix-discards-data"), "TMD-VAL-FILE-001": ("reads-as-valid", "fix-no-loss"),
                               "TMD-VAL-LABEL-001": ("reads-as-valid", "fix-no-loss")} and len(obs["checker_run"]) == 3
                      and obs["kernel_log"]["reader"] and list(obs["kernel_log"]["reader_alone"]) == ["TMD-VAL-BAD-001"],
                      "tmd: one case's kernel error is not the others', a verdict from three checker runs", (each, obs["kernel_log"]))
                check(f"checksums {slug}: not checked" in r.stdout, "tmd: a tally part that names no wrong checksum: said", r.stdout)
                rec = load(tree / f"images/{fs}/{slug}.build.json")
                check([e["argv"][:-1].count("MALLOC_PERTURB_=85") for e in rec["log"] if e["kind"] == "run" and "mkfs.ext4" in " ".join(e["argv"])] == [1], "tmd: the variable of the format command is in the log")
                labels = [e["argv"][0] for e in rec["log"] if e["kind"] == "run" and e["argv"][0].endswith("e2label")]
                check(len(labels) == 2 and all("1.43.3" in x for x in labels) and rec["dependencies"][0]["version"] == "1.43.3"
                      and man["dependencies"][0]["version"] != "1.43.3", "tmd: the older writer ran in the VM and on the host", labels)
                check("kernel (view)" in r.stdout and "kernel (reader, TMD-VAL-BAD-001)" in r.stdout and "checked" not in obs["kernel_log"],
                      "tmd: kernel lines nobody expects end the build not clean", r.stdout)
                (skill / "phase2.py").write_text(plugin + "Tmd.check = lambda self, el, img, others, volume: {'runs': [el.run_tool(['e2label', img])], "
                                                 "'state': 'report-only', 'repaired': False}\n")
                des = cat / "designs" / f"{slug}.json"
                des.write_text(json.dumps(dict(design, stale={"/cases/TMD-VAL-FILE-001/subject": "old text"})))
                r = run("tools/corpus/phase2/observe.py", slug, "--work", str(top / "again")), run("tools/corpus/phase2/observe.py", slug, "--unexpected")
                check(r[0].returncode == 0 and "stale data: /cases/TMD-VAL-FILE-001/subject: under what no read returns, old text should lie: it has no such block" in r[1].stdout,
                      "tmd: a file without old data where the design says it has", [x.stdout + x.stderr for x in r])
                des.write_text(json.dumps(design))
                look = lambda: (run("tools/corpus/phase2/observe.py", slug, "--work", str(top / "again")), run("tools/corpus/phase2/observe.py", slug, "--unexpected"))  # noqa: E731
                r, odd = look()
                check(r.returncode == 0 and "unexpected" in r.stdout and odd.returncode == 1 and "kernel (checked): " in odd.stdout,
                      "tmd: the kernel lines of the view after the repair count too", (r.stdout + r.stderr, odd.stdout + odd.stderr))
                (cat / "cases.jsonl").write_text("".join(json.dumps({"id": c, "expected": {"result": "error-on-access" if "BAD" in c else "reads-as-valid"}}) + "\n"
                                                         for c in RULES[fs]))
                r, odd = look()
                check(r.returncode == 0 and "unexpected" not in r.stdout and (odd.returncode, odd.stdout) == (0, ""),
                      "tmd: the case whose record says so expects them", (r.stdout + r.stderr, odd.stdout + odd.stderr))
                (skill / "phase2.py").write_text(plugin)
    finally:
        if "--keep" in sys.argv:
            print(f"kept: {top}")
        else:
            shutil.rmtree(top)
    print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
