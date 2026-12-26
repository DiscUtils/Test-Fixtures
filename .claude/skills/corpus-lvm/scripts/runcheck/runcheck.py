#!/usr/bin/env python3
"""Apply the breaks of LVM2 invariants to copies of base images, run reader and checker before and after, record what each did.

  (WSL, root)  nice -n 19 python3 runcheck.py DATA.jsonl... --out DIR [--bases bases.json] [--tools DIR] [--work DIR]
               [--only ID[.n],...] [--timeout 90] [--keep]
  python3 runcheck.py --selftest            checks the pure functions (no VM)
Writes DIR/<data stem>.results.jsonl, DIR/base.jsonl, DIR/diff.tsv. Exit 1: an experiment or base did not run; 2: usage.
Needs vm-run.sh (kernel 7.3-all), the corpus tools under /opt/corpus, and --tools (a checkout of corpus-lvm, default this one: lvmedit.py,
lvmdisk.py, lvmctl.py), which is only read. Python 3.9+, standard library only. See README.md."""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import struct
import subprocess as sp
import sys
import time
import zlib
from array import array
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = str(HERE.parents[4]) if len(HERE.parents) > 4 else ""
VM = "/opt/corpus/vm/vm-run.sh"
LOCK = "/var/tmp/lvm-vm.lock"
L = "/opt/corpus/tools/lvm2-2.03.44/sbin"
TP = "/opt/corpus/tools/thin-provisioning-tools-1.3.5/bin"
VD = "/opt/corpus/tools/vdo-8.3.2.1/bin"
E = "/opt/corpus/e2fsprogs-1.47.4/sbin"
MNT = "/run/m"
CAP = 1500
READ_CAP = 256 << 20
AREA_CHECK = {"label": "pvck", "mda": "pvck", "text": "vgck", "seg": "vgck", "lv": "vgck", "thin": "thin", "cache": "cache", "vdo": "vdo"}
CONF = """devices { use_devicesfile=0 obtain_device_list_from_udev=0 scan_lvs=0 hints="none" filter=["a|^/dev/loop|","r|.*|"] global_filter=["a|^/dev/loop|","r|.*|"] }
activation { udev_sync=0 udev_rules=0 monitoring=0 }
backup { backup=0 archive=0 }
global { locking_dir="/run/lock/lvm" }
"""


def sh(argv, timeout=60, env=None):
    """(rc, output); rc is "timeout" when it did not finish. The whole process group is killed."""
    p = sp.Popen(argv, stdout=sp.PIPE, stderr=sp.STDOUT, env=env, start_new_session=True, errors="replace")
    try:
        o = p.communicate(timeout=timeout)[0]
        return p.returncode, o
    except sp.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        try:
            o = p.communicate(timeout=15)[0]
        except sp.TimeoutExpired:
            o = ""   # unkillable (D state)
        return "timeout", o


def extents(f, size):
    pos = 0
    while pos < size:
        try:
            a = os.lseek(f, pos, os.SEEK_DATA)
        except OSError:
            return
        b = os.lseek(f, a, os.SEEK_HOLE)
        yield a, b
        pos = b


def chunks(path, step=65536):
    """{chunk index} that hold data."""
    f = os.open(path, os.O_RDONLY)
    try:
        return {i for a, b in extents(f, os.fstat(f).st_size) for i in range(a // step, (b - 1) // step + 1)}
    finally:
        os.close(f)


def digest(path, step=65536):
    """A hash of a sparse file's content: its non-zero chunks and their places."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for i in sorted(chunks(path)):
            f.seek(i * step)
            b = f.read(step)
            if b.count(0) != len(b):
                h.update(struct.pack("<Q", i) + b)
    return h.hexdigest()


def differences(a, b, step=65536, cap=40):
    """[[offset, length, new bytes hex (first 32)]] where b differs from a; the last entry says how many more."""
    out, more = [], 0
    with open(a, "rb") as fa, open(b, "rb") as fb:
        for i in sorted(chunks(a) | chunks(b)):
            fa.seek(i * step)
            fb.seek(i * step)
            x, y = fa.read(step), fb.read(step)
            if x == y:
                continue
            at = 0
            for s in range(0, len(x), 512):
                if x[s:s + 512] == y[s:s + 512]:
                    continue
                d = [k for k in range(s, min(s + 512, len(x))) if x[k] != y[k]]
                if len(out) >= cap:
                    more += 1
                    continue
                at = d[0]
                out.append([i * step + at, d[-1] - at + 1, y[at:min(d[-1] + 1, at + 32)].hex()])
    return out + ([["more sectors", more]] if more else [])


def norm(line):
    line = re.sub(r"^\[\s*[\d.]+\]\s*", "", line)
    return re.sub(r"0x[0-9a-fA-F]+|\d+", "N", line).strip()


# ---- guest -----------------------------------------------------------------------------------------------------------------------

def guest_env(conf=""):
    d = "/run/lvmcfg"
    os.makedirs(d, exist_ok=True)
    os.makedirs("/run/lock/lvm", exist_ok=True)
    shutil.rmtree("/run/lvm", ignore_errors=True)
    keys = [x for x in conf.splitlines() if x.startswith("global/")]   # merged into the one global section
    rest = "\n".join(x for x in conf.splitlines() if x not in keys)
    text = CONF.replace('global { ', "global { " + "".join(x[7:] + " " for x in keys))
    Path(d, "lvm.conf").write_text(text + rest + "\n")
    return {**os.environ, "LVM_SYSTEM_DIR": d, "PATH": f"{L}:{TP}:{VD}:{E}:" + os.environ.get("PATH", "/usr/sbin:/usr/bin:/sbin:/bin"),
            "L": L, "TP": TP, "VD": VD, "E": E}


def attach_loops(files, sector=None):
    out = []
    for i, f in enumerate(files):
        rc, o = sh(["losetup", *(["-b", str(sector)] if sector else []), f"/dev/loop{i}", str(f)])
        if rc != 0:
            raise RuntimeError(f"losetup {f}: {o}")
        out.append(f"/dev/loop{i}")
    return out


def teardown(env):
    """Remove every dm device and loop; False when something stays."""
    sh([f"{L}/vgchange", "-qq", "-an"], 30, env)
    for _ in range(10):
        rc, o = sh([f"{L}/dmsetup", "ls"], 20, env)
        names = [x.split()[0] for x in o.splitlines() if x and not x.startswith("No devices")]
        if not names:
            break
        for n in names:
            sh([f"{L}/dmsetup", "remove", "--noudevsync", n], 20, env)
    else:
        return False
    for d in Path("/dev").iterdir():   # a VG folder left by a failed job: "/dev/vg: already exists" in the next one
        if d.is_dir() and not d.is_symlink():
            links = list(d.iterdir())
            if links and all(x.is_symlink() and not x.exists() for x in links):
                shutil.rmtree(d, ignore_errors=True)
    sh(["losetup", "-D"], 20)
    return not sh(["losetup", "-a"], 20)[1].strip()


def klog():
    warn = sh(["dmesg", "-l", "emerg,alert,crit,err,warn"])[1].splitlines()
    full = sh(["dmesg"])[1].splitlines()
    sh(["dmesg", "-C"])
    short = lambda xs: [re.sub(r"^\[\s*[\d.]+\]\s*", "", x)[:300] for x in xs][:30]
    return short(warn), short(full)


def dm_state(env):
    return {"status": sh([f"{L}/dmsetup", "status"], 30, env)[1].splitlines()[:60],
            "ro": sorted(Path(p, "dm/name").read_text().strip() for p in Path("/sys/block").glob("dm-*") if Path(p, "ro").read_text().strip() == "1")}


def read_lv(dev, ref, keep):
    """Read a device in 4096-byte units into a CRC list (saved to keep); compare with ref's."""
    res = {"dev": dev}
    crcs = array("I")
    sh(["sh", "-c", "sync; echo 3 >/proc/sys/vm/drop_caches"])
    try:
        fd = os.open(dev, os.O_RDONLY)
    except OSError as x:
        return {**res, "errno": x.errno, "error": str(x), "at": 0}
    try:
        size = min(os.lseek(fd, 0, os.SEEK_END), READ_CAP)
        res["bytes"] = size
        step, off = 1 << 20, 0
        while off < size:
            try:
                b = os.pread(fd, min(step, size - off), off)
            except OSError as x:
                if step > 4096:
                    step = 4096
                    continue
                res.update(errno=x.errno, error=str(x), at=off)
                break
            if not b:
                break
            crcs.extend(zlib.crc32(b[i:i + 4096]) for i in range(0, len(b), 4096))
            off += len(b)
    finally:
        os.close(fd)
    res["sha"] = hashlib.sha256(crcs.tobytes()).hexdigest()[:16]
    keep.write_bytes(crcs.tobytes())
    if ref and ref.exists():
        old = array("I", ref.read_bytes())
        first = next((i for i, (a, b) in enumerate(zip(old, crcs)) if a != b), None)
        if first is None and len(old) != len(crcs):
            first = min(len(old), len(crcs))
        res["first_diff"] = None if first is None else first * 4096
    return res


def write_lv(dev, off):
    data = (b"runcheck-write\n" * 300)[:4096]
    try:
        fd = os.open(dev, os.O_RDWR)
        try:
            os.pwrite(fd, data, off)
            os.fsync(fd)
        finally:
            os.close(fd)
        sh(["sh", "-c", "echo 3 >/proc/sys/vm/drop_caches"])
        fd = os.open(dev, os.O_RDONLY)
        try:
            return {"dev": dev, "readback_ok": os.pread(fd, 4096, off) == data}
        finally:
            os.close(fd)
    except OSError as x:
        return {"dev": dev, "errno": x.errno, "error": str(x)}


def lv_list(env):
    rc, o = sh([f"{L}/lvs", "-a", "--noheadings", "--separator", "|", "-o", "vg_name,lv_name,lv_attr,segtype"], 60, env)
    return [x.strip().split("|") for x in o.splitlines() if x.count("|") == 3]


def check(kind, job, env, loops):
    """The read-only check that owns the layer: [(command line, rc, output)]."""
    lvs = lv_list(env) or job["base_lvs"]
    sh([f"{L}/vgchange", "-qq", "-an"], 30, env)
    out = []

    def run(*a):
        rc, o = sh(list(a), 60, env)
        out.append({"cmd": " ".join(Path(a[0]).name if x == a[0] else x for x in a), "rc": rc, "out": o[:CAP]})
        return rc

    if kind == "pvck":
        for d in loops:
            run(f"{L}/pvck", d)
    elif kind == "vgck":
        for vg in sorted({x[0] for x in job["base_lvs"]}):
            run(f"{L}/vgck", vg)
    elif kind in ("thin", "cache", "vdo"):
        suffix = {"thin": "_tmeta", "cache": "_cmeta", "vdo": "_vdata"}[kind]
        tool = {"thin": f"{TP}/thin_check", "cache": f"{TP}/cache_check", "vdo": f"{VD}/vdoaudit"}[kind]
        for vg, lv, *_ in [x for x in lvs if x[1].strip("[]").endswith(suffix)]:
            name = f"{vg}/{lv.strip('[]')}"
            if run(f"{L}/lvchange", "-y", "-ay", name) == 0:
                out.pop()
                run(tool, f"/dev/{name}")
                sh([f"{L}/lvchange", "-qq", "-an", name], 30, env)
        if not out:
            out.append({"cmd": "none", "rc": "no-lv", "out": f"no *{suffix} LV found"})
    return out


def step(s, job, env, loops, data):
    name, _, arg = s.partition(":")
    r = {"step": s}
    lv = arg or job["lv"]
    if name in ("read", "write") and not lv:
        return {**r, "skipped": "the base has no LV"}
    if name == "scan":
        r["rc"], r["out"] = sh(["sh", "-c", f"{L}/pvs; {L}/vgs; {L}/lvs -a -o vg_name,lv_name,lv_attr,segtype"], 60, env)
    elif name == "attach":
        argv = [f"{L}/lvchange", "-y", "-ay", "-K", arg] if arg else [f"{L}/vgchange", "-y", "-ay", "-K"]
        r["rc"], r["out"] = sh(argv, job["step_timeout"], env)
        time.sleep(1)
    elif name == "read":
        d = data / f"{job['key']}.{job['n']}"
        ref = data / f"{job['ref']}.{job['n']}" if job.get("ref") else None
        r["read"] = read_lv(f"/dev/{lv}", ref, d)
    elif name == "write":
        dev, _, off = lv.partition("@")
        r["write"] = write_lv(f"/dev/{dev}", int(off or "0", 0))
    elif name == "status":
        pass
    elif name == "deactivate":
        r["rc"], r["out"] = sh([f"{L}/vgchange", "-an"], 60, env)
    elif name == "check":
        kind, _, _ = arg.partition(":")
        kinds = [kind] if kind else job.get("tools") or [k for k in [AREA_CHECK.get(job["area"])] if k]
        r["kind"] = ",".join(kinds)
        r["runs"] = [x for k in kinds for x in check(k, job, env, loops)]
    elif name in ("sh", "repair"):
        r["rc"], r["out"] = sh(["sh", "-c", arg], job["step_timeout"], {**env, **{f"D{i + 1}": d for i, d in enumerate(loops)}})
    else:
        r["rc"], r["out"] = "bad-step", f"no action {name}"
    if "out" in r:
        r["out"] = r["out"][:CAP]
    r["klog_warn"], r["klog"] = klog()
    if name in ("attach", "read", "write", "status", "sh", "repair"):
        r["dm"] = dm_state(env)
    return r


def guest_job(plan_path, key):
    plan = json.loads(Path(plan_path).read_text())
    root = Path(plan_path).parent
    job = next(j for j in plan["jobs"] if j["key"] == key)
    env = guest_env(job.get("conf", ""))
    files = [root / f for f in job["disks"]]
    res = {"key": key}
    before = [digest(f) for f in files]
    loops = attach_loops(files, job.get("sector"))
    sh(["dmesg", "-C"])
    if job["kind"] == "base":
        rc, o = sh(["sh", "-ec", job["script"]], job["timeout"] - 10, {**env, **{f"D{i + 1}": d for i, d in enumerate(loops)}})
        res.update(rc=rc, out=o[-CAP:], lvs=lv_list(env))
    else:
        data = root / "results" / "data"
        steps = []
        out = root / "results" / f"{key}.json"
        for n, s in enumerate(job["steps"]):
            job["n"] = n
            steps.append(step(s, job, env, loops, data))
            out.with_suffix(".partial").write_text(json.dumps(steps))
            os.sync()
        res["steps"] = steps
    res["clean"] = teardown(env)
    res["disks_changed"] = [i for i, (f, b) in enumerate(zip(files, before)) if digest(f) != b]
    Path(root, "results", f"{key}.json").write_text(json.dumps(res))
    os.sync()


def guest(plan_path):
    plan = json.loads(Path(plan_path).read_text())
    root = Path(plan_path).parent
    res = root / "results"
    (res / "data").mkdir(parents=True, exist_ok=True)
    Path("/proc/sys/kernel/panic_on_oops").write_text("1")
    for job in plan["jobs"]:
        key = job["key"]
        if (res / f"{key}.json").exists() or (res / f"{key}.started").exists():
            continue
        (res / f"{key}.started").write_text("")
        os.sync()
        rc, o = sh([sys.executable, __file__, "--guest-job", plan_path, key], job["timeout"])
        dirty = False
        if not (res / f"{key}.json").exists():
            why = "hang (time limit)" if rc == "timeout" else f"job process ended {rc}"
            part = res / f"{key}.partial"
            (res / f"{key}.json").write_text(json.dumps({"key": key, "failed": why, "out": o[-CAP:], "klog": klog()[1],
                                                         "steps": json.loads(part.read_text()) if part.exists() else []}))
            dirty = True
        else:
            dirty = not json.loads((res / f"{key}.json").read_text()).get("clean", True)
        os.sync()
        print(f"done {key}{' (guest restarts)' if dirty else ''}", flush=True)
        if dirty:
            break


# ---- host ------------------------------------------------------------------------------------------------------------------------

class Carrier:
    def __init__(self, work):
        self.img, self.root = work / "carrier.img", work / "mnt"
        self.root.mkdir(parents=True, exist_ok=True)
        with open(self.img, "wb") as f:
            f.truncate(48 << 30)
        must(["mkfs.ext4", "-q", "-F", "-O", "^has_journal", str(self.img)])
        self.mounted = False

    def flush(self):
        """The VM reads and writes the file directly, the host through its cache: write that back and drop it at each change of side."""
        fd = os.open(self.img, os.O_RDWR)
        os.fsync(fd)
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        os.close(fd)

    def mount(self):
        if not self.mounted:
            self.flush()
            rc = sp.run(["e2fsck", "-fy", str(self.img)], stdout=sp.DEVNULL, stderr=sp.DEVNULL).returncode
            if rc > 2:
                raise RuntimeError(f"e2fsck of the carrier: {rc}")
            must(["mount", "-o", "loop", str(self.img), str(self.root)])
            self.mounted = True

    def umount(self):
        if self.mounted:
            must(["umount", str(self.root)])
            self.mounted = False
            self.flush()


def must(argv):
    p = sp.run(argv, stdout=sp.PIPE, stderr=sp.STDOUT, errors="replace")
    if p.returncode:
        raise RuntimeError(f"{' '.join(argv)}: {p.stdout}")
    return p.stdout


def boot(c, work, jobs, mem):
    """Run jobs in the VM until all have a result; a boot that dies costs the job it was in."""
    res = c.root / "results"
    while True:
        c.mount()
        todo = [j for j in jobs if not (res / f"{j['key']}.json").exists()]
        if not todo:
            return
        for j in todo:   # started and no result: the guest died in it
            if (res / f"{j['key']}.started").exists():
                part = res / f"{j['key']}.partial"
                (res / f"{j['key']}.json").write_text(json.dumps({"key": j["key"], "failed": "guest panic or hang (no result)",
                                                                 "steps": json.loads(part.read_text()) if part.exists() else [],
                                                                 "console": boot.console}))
        todo = [j for j in todo if not (res / f"{j['key']}.json").exists()]
        if not todo:
            return
        (c.root / "plan.json").write_text(json.dumps({"jobs": todo}))
        c.umount()
        job_dir = work / "jobdir"
        shutil.rmtree(job_dir, ignore_errors=True)
        argv = ["flock", LOCK, "timeout", "-k", "10", str(sum(j["timeout"] for j in todo) + 90), "nice", "-n", "19", VM, "--kernel",
                "7.3-all", "--mem", mem, "--smp", "2", "--keep-job", str(job_dir), "--disk", str(c.img), "--", "sh", "-c",
                f"mount -t devtmpfs dev /dev; mount -t ext4 /dev/vda {MNT} && python3 {MNT}/runcheck.py --guest {MNT}/plan.json; r=$?; sync; umount {MNT}; exit $r"]
        p = sp.run(argv, stdout=sp.PIPE, stderr=sp.STDOUT, errors="replace")
        con = job_dir / "console.log"
        boot.console = con.read_text(errors="replace")[-CAP:] if con.exists() else p.stdout[-CAP:]
        c.mount()
        if not any((res / f"{j['key']}.started").exists() for j in todo):
            raise RuntimeError(f"the VM ran no job (exit {p.returncode}): {p.stdout[-CAP:]} {boot.console}")


boot.console = ""


def editor_version(tools):
    """The editor's version for the results: the commit a pinned copy names in COMMIT, and the git blob of each file as it is."""
    v = {"commit": (tools / "COMMIT").read_text().strip() if (tools / "COMMIT").is_file() else "not pinned"}
    for f in (".claude/skills/corpus-lvm/scripts/lvmedit.py", "tools/corpus/common/lvmdisk.py"):
        b = (tools / f).read_bytes().replace(b"\r\n", b"\n")
        v[Path(f).name] = hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()
    return v


def host_edit(tools, disks, edits, stale):
    """Apply a data file's edits to the disks; returns (log lines, error or None)."""
    scripts = Path(tools, ".claude/skills/corpus-lvm/scripts")
    log, batch = [], []
    flag = ["--checksum", "stale" if stale else "recompute"]
    env = {**os.environ, "IMG": str(disks[0]), "PYTHONDONTWRITEBYTECODE": "1",
           **{f"IMG{i}": str(d) for i, d in enumerate(disks[1:], 1)}}

    fmt = dict(scripts=str(scripts), tools=str(Path(tools, "tools/corpus/common")))

    def lvmedit(items):
        p = sp.run([sys.executable, "-B", "-c", LVMEDIT.format(**fmt), *map(str, disks), "--", *items, *flag],
                   stdout=sp.PIPE, stderr=sp.STDOUT, errors="replace")
        log.extend(p.stdout.splitlines())
        return None if p.returncode == 0 else p.stdout.strip()[-CAP:]

    for e in [*edits, None]:
        if isinstance(e, str):
            batch.append(e)
            continue
        if batch:
            err = lvmedit(batch)
            batch = []
            if err:
                return log, err
        if e is None:
            break
        if "sh" in e:
            p = sp.run(["sh", "-ec", e["sh"]], env=env, stdout=sp.PIPE, stderr=sp.STDOUT, errors="replace")
            log.extend(p.stdout.splitlines())
            if p.returncode:
                return log, f"sh step exit {p.returncode}: {p.stdout[-CAP:]}"
        elif "py" in e:
            code = UNBUFFERED.format(**fmt) + PY_STEP
            p = sp.run([sys.executable, "-B", "-c", code, e["py"], "stale" if stale else "recompute", *map(str, disks)],
                       stdout=sp.PIPE, stderr=sp.STDOUT, errors="replace")
            log.extend(p.stdout.splitlines())
            if p.returncode:
                return log, f"py step failed: {p.stdout[-CAP:]}"
        else:
            return log, f"unknown edit {e}"
    return log, None


# lvmdisk.Disk reads through a buffered handle while lvmedit writes through another, so a checksum made right after a write was
# computed from the old bytes (seen: the mda header checksum after a text edit). Read unbuffered instead; the files are not changed.
UNBUFFERED = """
import builtins, sys
sys.path[:0] = [{scripts!r}, {tools!r}]
import lvmdisk as ld
ld.open = lambda p, m="r", *a, **k: builtins.open(p, m, buffering=0)
import lvmedit
"""

LVMEDIT = UNBUFFERED + """
sys.exit(lvmedit.main(sys.argv[1:]))
"""

PY_STEP = """
import struct
code, mode, *paths = sys.argv[1:]
ed = lvmedit.Editor(paths, mode == "stale")
def lv(name):
    ed.load()
    return ed.lv(name)
def edit(s):
    ed.edit(s)
def stack():
    ed.load()
    return ed.stack
exec(code, dict(lv=lv, edit=edit, stack=stack, disks=paths, struct=struct, ld=ld))
"""


def paths_of(expect):
    return [x["path"] for x in (expect or {}).get("reader", [])]


def default_steps(d):
    steps = ["scan", "attach", "status", "read"]
    if "write" in paths_of(d.get("expect")):
        steps.append("write")
    return steps + ["check"]


def size_of(text):
    m = re.fullmatch(r"(\d+)([KMG]?)", text)
    return int(m[1]) << {"": 0, "K": 10, "M": 20, "G": 30}[m[2]]


def new_messages(r, b):
    """Messages of step r that the base's step b does not have."""
    def msgs(s):
        out = list(s.get("klog_warn", []))
        out += [x for x in s.get("out", "").splitlines() if x.strip()]
        for x in s.get("runs", []):
            out += [y for y in x["out"].splitlines() if y.strip()]
        return out
    have = {norm(x) for x in msgs(b)}
    return [x.strip() for x in msgs(r) if norm(x) not in have]


RO = re.compile(r"needs_check|\bro\b|out_of_data_space|\bFail\b")
BAD = re.compile(r"warn|error|fail|invalid|corrupt|mismatch|bad|unable|cannot|can't|couldn't|not found|inconsistent|skipping|ignor", re.I)


def ro_words(s):
    return {(x.split(":")[0], w) for x in s.get("dm", {}).get("status", []) for w in RO.findall(x)} | set(s.get("dm", {}).get("ro", []))


def suggest_reader(path, run, base):
    """A lead only: record-format section 7's word as the observations suggest it."""
    pairs = list(zip(run, base))
    att = [(r, b) for r, b in pairs if r["step"].startswith("attach")]
    refused = any(r.get("rc") != 0 and b.get("rc") == 0 for r, b in att) or any(
        {x.split(":")[0] for x in b.get("dm", {}).get("status", [])} - {x.split(":")[0] for x in r.get("dm", {}).get("status", [])}
        for r, b in att)
    msgs = [m for r, b in pairs if not r["step"].startswith("check") for m in new_messages(r, b) if BAD.search(m)]
    readonly = any(ro_words(r) - ro_words(b) for r, b in pairs)
    diff = next((r["read"]["first_diff"] for r, _ in pairs if r.get("read", {}).get("first_diff") is not None), None)
    if refused:
        return "refuses", msgs, diff
    key = {"read": "read", "write": "write"}.get(path)
    if key:
        hit = [r[key] for r, b in pairs if key in r and key in b and "errno" not in b[key]]
        if not hit:
            return "unobserved", msgs, diff
        if any("errno" in h or h.get("readback_ok") is False for h in hit):
            return "error-on-access", msgs, diff
    if readonly:
        return ("goes-read-only" if key else "read-only-only"), msgs, diff
    if not att:
        return "unobserved", msgs, diff
    if msgs:
        return "warn-continue", msgs, diff
    return "not-detected", msgs, diff


def suggest_checker(run, base, changed, datadiff):
    checks = [(r, b) for r, b in zip(run, base) if r["step"].startswith("check")]
    repairs = [r for r in run if r["step"].startswith("repair")]
    if repairs:
        if repairs[-1].get("rc") == 0:
            return ("fix-discards-data" if datadiff is not None else "fix-no-loss") if changed else "no-change", []
        return ("abort" if repairs[-1].get("rc") in ("timeout",) else "report-only"), repairs[-1].get("out", "").splitlines()[-5:]
    if not checks or not any(r.get("runs") for r, _ in checks):
        return "unobserved", ["no checker ran"]
    r, b = checks[-1]
    rcs = [x["rc"] for x in r["runs"]]
    msgs = new_messages(r, b)
    if any(x == "timeout" or x == "no-lv" or (isinstance(x, int) and x < 0) for x in rcs):
        return "abort", msgs
    if any(rcs):
        ok = {"pvck": (0, 5), "vgck": (0, 5), "thin": (0, 64), "cache": (0, 64), "vdo": (0, 1)}
        known = all(x in ok.get(k, (0,)) for k in r["kind"].split(",") for x in rcs) or len(r["kind"].split(",")) > 1
        return ("report-only" if known else "abort"), msgs
    return ("report-only" if any(BAD.search(m) for m in msgs) else "not-detected"), msgs


def expected_for(entries, n):
    own = [x for x in entries if x.get("element") == n]
    return own or [x for x in entries if "element" not in x]


def compare(d, run, base, changed):
    """(suggest, rows of diff.tsv)."""
    sug, rows = {"reader": [], "checker": []}, []
    exp = d.get("expect") or {}
    datadiff = None
    for x in expected_for(exp.get("reader", []), d["n"]):
        word, msgs, datadiff = suggest_reader(x["path"], run, base)
        sug["reader"].append({"path": x["path"], "action": word})
        if word != x["action"] or datadiff is not None:
            note = f"data differs at {datadiff}; " if datadiff is not None else ""
            have = {norm(y) for r in base for y in r.get("klog", [])}
            info = [y for r in run for y in r.get("klog", []) if norm(y) not in have]   # below warning level too
            rows.append((x["path"], x["action"], word, note + " | ".join(msgs[:4]) + (" || kernel: " + " | ".join(info[:4]) if info else "")))
    for x in expected_for(exp.get("checker", []), d["n"]):
        word, msgs = suggest_checker(run, base, changed, datadiff)
        sug["checker"].append({"tool": x["tool"], "action": word})
        if word != x["action"]:
            rows.append((x["tool"], x["action"], word, " | ".join(msgs[:4])))
    return sug, rows


def host(a):
    bases = json.loads(Path(a.bases).read_text())
    data = []
    for f in a.data:
        for i, line in enumerate(Path(f).read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                d = json.loads(line)
                d.setdefault("n", 0)
                d["_file"], d["key"] = Path(f).stem, f"{d['id']}.{d['n']}"
                if d["base"] not in bases:
                    sys.exit(f"{f}:{i}: no base {d['base']}")
                data.append(d)
    if a.only:
        want = set(a.only.split(","))
        data = [d for d in data if d["id"] in want or d["key"] in want]
    if not data:
        sys.exit("no experiments")
    if len({d["key"] for d in data}) != len(data):
        sys.exit("the same id and n twice")
    tools = Path(a.tools)
    scripts = tools / ".claude/skills/corpus-lvm/scripts"
    if not (scripts / "lvmedit.py").is_file():
        sys.exit(f"no lvmedit.py under {tools}")
    editor = editor_version(tools)
    print(f"editor: {editor['commit']}")
    work, out = Path(a.work), Path(a.out)
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    c = Carrier(work)
    failed = []
    try:
        c.mount()
        shutil.copy(__file__, c.root / "runcheck.py")
        need = sorted({d["base"] for d in data})
        jobs = []
        for name in need:
            b, d = bases[name], c.root / "bases" / name
            d.mkdir(parents=True)
            files = []
            for i, size in enumerate(b["disks"], 1):
                with open(d / f"d{i}.img", "wb") as f:
                    f.truncate(size_of(size))
                files.append(f"bases/{name}/d{i}.img")
            script = b["script"] if isinstance(b["script"], str) else "\n".join(b["script"])
            jobs.append({"key": f"mk-{name}", "kind": "base", "disks": files, "script": script, "timeout": b.get("timeout", 300), "sector": b.get("sector")})
        t0 = time.time()
        boot(c, work, jobs, a.mem)
        made = {name: json.loads((c.root / "results" / f"mk-{name}.json").read_text()) for name in need}
        for name, r in made.items():
            if r.get("rc") != 0 or r.get("failed"):
                print(f"base {name} failed: {r.get('failed') or r.get('out')}")
                failed.append(name)
        print(f"bases made in {time.time() - t0:.0f} s")

        def copy(name, key):
            d = c.root / "x" / key
            d.mkdir(parents=True)
            files = []
            for i in range(1, len(bases[name]["disks"]) + 1):
                must(["cp", "--sparse=always", str(c.root / "bases" / name / f"d{i}.img"), str(d / f"d{i}.img")])
                files.append(d / f"d{i}.img")
            return files

        runs, baseruns, edited = [], {}, {}
        for d in data:
            if d["base"] in failed:
                continue
            steps = d.get("steps") or default_steps(d)
            area = d["id"].split("-")[2].lower()
            names = {"pvck": "pvck", "vgck": "vgck", "thin_check": "thin", "cache_check": "cache", "vdoaudit": "vdo"}
            tools_wanted = list(dict.fromkeys(names[x["tool"]] for x in (d.get("expect") or {}).get("checker", []) if x.get("tool") in names))
            common = {"kind": "run", "sector": bases[d["base"]].get("sector"), "tools": tools_wanted, "steps": steps, "conf": d.get("conf", ""), "lv": bases[d["base"]].get("lv", ""),
                      "base_lvs": made[d["base"]].get("lvs", []), "area": {"pvhdr": "label", "pv": "label", "vg": "text",
                      "wcache": "writecache", "integ": "integrity"}.get(area, area), "step_timeout": a.timeout // 2,
                      "timeout": d.get("timeout", a.timeout)}
            h = hashlib.sha256(json.dumps([d["base"], steps, common["conf"], common["area"], tools_wanted]).encode()).hexdigest()[:8]
            bkey = f"base-{d['base']}-{h}"
            if bkey not in baseruns:
                files = copy(d["base"], bkey)
                baseruns[bkey] = {**common, "key": bkey, "disks": [str(f.relative_to(c.root)) for f in files]}
            files = copy(d["base"], d["key"])
            log, err = host_edit(tools, files, d["edits"], d.get("checksum", "recompute") in ("stale", "leave-stale", "none"))
            diffs = {}
            for i, f in enumerate(files):
                x = differences(c.root / "bases" / d["base"] / f.name, f)
                if x:
                    diffs[f"disk{i}"] = x
            edited[d["key"]] = {"log": log, "bytes": diffs, "base": bkey}
            if err or not diffs:
                edited[d["key"]]["error"] = err or "the edits changed no byte"
                failed.append(d["key"])
                continue
            runs.append({**common, "key": d["key"], "ref": bkey, "disks": [str(f.relative_to(c.root)) for f in files]})
        t0 = time.time()
        boot(c, work, [*baseruns.values(), *runs], a.mem)
        print(f"{len(baseruns)} base runs and {len(runs)} experiments in {time.time() - t0:.0f} s")
        results = {j["key"]: json.loads((c.root / "results" / f"{j['key']}.json").read_text()) for j in [*baseruns.values(), *runs]}
        with open(out / "base.jsonl", "w", encoding="utf-8") as f:
            for name, r in made.items():
                f.write(json.dumps({"base": name, **r}) + "\n")
            for k in baseruns:
                f.write(json.dumps(results[k]) + "\n")
        per_file, rows = {}, []
        for d in data:
            e = edited.get(d["key"])
            rec = {"id": d["id"], "n": d["n"], "base": d["base"], "editor": editor, "expect": d.get("expect")}
            if e is None:
                rec["failed"] = "base failed"
            else:
                rec["edit_log"], rec["edited_bytes"], rec["base_run"] = e["log"], e["bytes"], e["base"]
                r = results.get(d["key"])
                if r is None:
                    rec["failed"] = "edit: " + e["error"]
                else:
                    b = results[e["base"]]
                    rec.update({k: v for k, v in r.items() if k != "key"})
                    rec["base_disks_changed"] = b.get("disks_changed")
                    if b.get("failed"):
                        rec["failed"] = "base run: " + b["failed"]
                    rec["suggest"], diffs = compare(d, rec.get("steps", []), b.get("steps", []), r.get("disks_changed"))
                    if r.get("failed"):
                        rows.append((d["id"], d["n"], "run", "", "failed", r["failed"]))
                    rows += [(d["id"], d["n"], *x) for x in diffs]
            if rec.get("failed"):
                rows.append((d["id"], d["n"], "run", "", "failed", rec["failed"][:300]))
                failed.append(d["key"])
            per_file.setdefault(d["_file"], []).append(rec)
        for stem, recs in per_file.items():
            (out / f"{stem}.results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")
        with open(out / "diff.tsv", "w", encoding="utf-8") as f:
            f.write("id\tn\tpath_or_tool\texpect\tsuggest\tmessages\n")
            for row in dict.fromkeys(rows):
                f.write("\t".join(re.sub(r"\s+", " ", str(x))[:500] for x in row) + "\n")
        print(f"{len(data)} experiments, {len(set(failed))} failed, {len(set((r[0], r[1]) for r in rows))} with differences")
    finally:
        if a.keep:
            c.umount()
        else:
            c.umount()
            shutil.rmtree(work, ignore_errors=True)
    return 1 if failed else 0


def selftest():
    assert norm("[   1.5] dm 253:3 0x1f") == "dm N:N N" and size_of("2M") == 2 << 20
    assert expected_for([{"element": 0, "a": 1}, {"element": 1}], 1) == [{"element": 1}]
    b = [{"step": "attach", "rc": 0}, {"step": "read", "read": {"sha": "a"}}]
    r = [{"step": "attach", "rc": 0}, {"step": "read", "read": {"errno": 5}}]
    assert suggest_reader("read", r, b)[0] == "error-on-access"
    assert suggest_reader("attach", [{"step": "attach", "rc": 5}], b[:1])[0] == "refuses"
    print("selftest ok")


def main():
    if sys.argv[1:2] == ["--guest"]:
        return guest(sys.argv[2])
    if sys.argv[1:2] == ["--guest-job"]:
        return guest_job(*sys.argv[2:4])
    if sys.argv[1:] == ["--selftest"]:
        return selftest()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("data", nargs="+")
    p.add_argument("--out", required=True)
    p.add_argument("--bases", default=str(HERE / "bases.json"))
    p.add_argument("--tools", default=TOOLS, help="a checkout of corpus-lvm")
    p.add_argument("--work", default="/var/tmp/lvm-runs/harness")
    p.add_argument("--only")
    p.add_argument("--timeout", type=int, default=90)
    p.add_argument("--mem", default="3G")
    p.add_argument("--keep", action="store_true")
    return host(p.parse_args())


if __name__ == "__main__":
    sys.exit(main())
