#!/usr/bin/env python3
"""The jobs of many images in one boot of the build VM (vm-run.sh --slots; the host's side is batch.py; not run by hand). Every job is a
vmjob.py command, run in a process of its own on the disks the host put in the slots:
    wait for /job/in/<n>.json {"disks": how many, "args": vmjob.py's arguments}
    clear the kernel log and its once-only marks; bind the virtio driver to the first slots: /dev/vda, /dev/vdb, ... as in any boot
    the job, its result object written to /job/out/<n>.result.json
    tear down: mounts, device-mapper devices, loops, files left in /run, /tmp, /job; then the driver is unbound and the disks are gone
    write /job/out/<n>.json {"again", "end", "late"}
again: why this image must be run again, alone in a boot: the job gave no result, the kernel has a new taint (an oops, a warning), a
kernel line came after the job's own, or the kernel's rate limit may have dropped a line because of earlier images. end: why this boot
takes no further job: no result, a taint, a teardown that left something. late: kernel lines that came after the check of the job before
this one: they may be that image's. The file /job/stop ends the boot."""
import json
import os
import re
import subprocess
import sys
import time
import traceback
from pathlib import Path

import vmjob

JOB = Path("/job")
DRIVER = Path("/sys/bus/virtio/drivers/virtio_blk")
END_MARK = "corpus-job: the job ends here"
LATE = 0.1                # seconds after the teardown in which a line still counts as the job's
# Lines that no limit ever drops: the bytes of a hex dump, a stack trace's frames, md's line for each array that starts, the virtio driver's at the bind
UNLIMITED = re.compile(r"\] (?:(?:\S+ )*[0-9a-f]{8}: (?:[0-9a-f]{2} ){8}| ?\??\s*\w[\w.]*\+0x[0-9a-f]+/0x|md/raid\d*:\S+ active with |virtio_blk virtio)")
EXIT_LINE = "used greatest stack depth"   # the kernel's remark at the exit of a process, the job's own too: about no image
BURST, WINDOW = 10, 5.0   # printk_ratelimited: lines of one place in the source, in seconds (include/linux/ratelimit_types.h)


def slots():
    """The virtio names (virtio3) of the disk slots, in the order of their PCI addresses."""
    out = [d for d in Path("/sys/bus/virtio/devices").iterdir() if int((d / "device").read_text(), 16) == 2]
    return [d.name for d in sorted(out, key=os.path.realpath)]


def bind(names, how):
    for name in names:
        (DRIVER / how).write_text(name)


def mounts():
    return [line.split()[1] for line in Path("/proc/self/mounts").read_text(errors="surrogateescape").splitlines()]


def devices():
    """The device-mapper devices and the loops in use."""
    return sorted(p.name for p in Path("/sys/block").iterdir() if p.name.startswith("dm-") or (p / "loop" / "backing_file").exists())


def files():
    """What lies in the folders a job may write to, and the links and folders of /dev (/dev/mapper, a volume group's)."""
    return {str(p) for top in ("/run", "/tmp", "/job", "/dev/mapper") if os.path.isdir(top) for p in Path(top).iterdir()} | \
        {str(p) for p in Path("/dev").iterdir() if p.is_symlink() or p.is_dir()}


def tainted():
    return int(Path("/proc/sys/kernel/tainted").read_text())


def quiet(*argv):
    subprocess.run(argv, capture_output=True)


def teardown(at_start):
    """Undo what the job left; what is still there after it, or None."""
    for m in reversed(mounts()):
        if m not in at_start["mounts"]:
            quiet("umount", m)
    if any(d.startswith("dm-") for d in devices()):
        quiet("dmsetup", "remove_all")   # tries again until no device goes: a stack from the top down
    if devices():
        quiet("losetup", "-D")
    for f in sorted(files() - at_start["files"], reverse=True):
        quiet("rm", "-rf", f)
    left = [m for m in mounts() if m not in at_start["mounts"]] + devices() + sorted(files() - at_start["files"])
    return f"left after the job: {', '.join(left)}" if left else None


def stamp(line):
    """A kernel line's time and its text without numbers and names: lines of one place in the source look the same."""
    m = re.match(r"\[ *(\d+\.\d+)\] ?(.*)", line)
    return (float(m[1]), re.sub(r"0x[0-9a-f]+|\d+|\"[^\"]*\"", "#", m[2])) if m else (0.0, line)


def rate_limited(lines, before):
    """Why the kernel may have dropped lines of this job because of the ones `before` it ((time, text) of earlier images' lines): the
    lines of one place in the source share a limit; or None."""
    marks = [stamp(x) for x in lines]
    first = {}
    for s, t in marks:
        first.setdefault(t, s)
    if marks and any("callbacks suppressed" in x for x in lines) and any(s > marks[0][0] - WINDOW for s, _ in before):
        return "the kernel suppressed lines, maybe those of an earlier image"
    for text, start in first.items():
        own, earlier = sum(t == text for _, t in marks), sum(t == text and s > start - WINDOW for s, t in before)
        if earlier and earlier + own >= BURST:
            return f"{earlier + own} lines like {text!r} in {WINDOW:.0f} s, {earlier} of them of earlier images"
    return None


def after_end(log):
    """The lines of `log` after the job's end mark."""
    n = max((i for i, x in enumerate(log) if END_MARK in x), default=None)
    return log if n is None else log[n + 1:]


def child(args, out):
    sys.argv = [sys.argv[0], *args]   # a plug-in may read the job's arguments, as in a boot of its own
    try:
        res = vmjob.job(vmjob.arguments().parse_args(args))
        vmjob.mark_kernel_log(True, END_MARK)
        tmp = out.with_suffix(".tmp")
        tmp.write_text(json.dumps(res), encoding="ascii")
        tmp.rename(out)
    except BaseException:   # shown by the missing result; the text goes to /job/out.log
        traceback.print_exc()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


def answer(n, **said):
    tmp = JOB / "out" / f"{n}.tmp"
    tmp.write_text(json.dumps(said))
    tmp.rename(JOB / "out" / f"{n}.json")


def main():
    vmjob.socket.sethostname("corpus-vm")
    vmjob.device_nodes()
    quiet("mount", "-t", "debugfs", "debug", "/sys/kernel/debug")
    once = Path("/sys/kernel/debug/clear_warn_once")
    names = slots()
    bind(names, "unbind")
    (JOB / "ready").write_text("")
    at_start = {"mounts": mounts(), "files": files()}
    before = []   # (time, text) of the lines earlier jobs logged
    n = 0
    while True:
        todo = JOB / "in" / f"{n}.json"
        while not todo.exists():
            if (JOB / "stop").exists():
                return 0
            time.sleep(0.01)
        job = json.loads(todo.read_text(encoding="utf-8"))
        late = [x for x in after_end(vmjob.kernel_log()) if EXIT_LINE not in x] if n else []
        quiet("dmesg", "-C")
        if job["args"] == ["--settle"]:   # no job: only the lines since the last one's check
            answer(n, again=None, end=None, late=late)
            n += 1
            continue
        if once.exists():
            once.write_text("1")
        taint = tainted()
        bind(names[:job["disks"]], "bind")
        have = sorted(p.name for p in Path("/sys/block").glob("vd*"))
        if have != [f"vd{chr(97 + i)}" for i in range(job["disks"])]:
            raise SystemExit(f"job {n}: the disks came up as {have}")
        result = JOB / "out" / f"{n}.result.json"
        sys.stdout.flush()
        pid = os.fork()
        if pid == 0:
            child(job["args"], result)
        os.waitpid(pid, 0)
        again = end = None
        if not result.exists():
            again = end = "the job ended without a result"
        if tainted() != taint:
            again = end = f"the kernel is tainted ({taint} before, {tainted()} after)"
        if not end:   # after an oops nothing more is touched: a lock may be held for good
            own = [x for x in vmjob.kernel_log() if "corpus-job: " not in x and not UNLIMITED.search(x)]
            end = teardown(at_start)
            if not end:
                bind(names[:job["disks"]], "unbind")
            time.sleep(LATE)
            behind = [x for x in after_end(vmjob.kernel_log()) if EXIT_LINE not in x]
            again = f"a kernel line after the job's end: {behind[0]}" if behind else rate_limited(own, before)
            floor = stamp(own[-1])[0] - WINDOW if own else 0
            before = [x for x in before if x[0] > floor] + [stamp(x) for x in own]
            if tainted() != taint:
                again = end = "the kernel is tainted by the teardown"
        answer(n, again=again, end=end, late=late)
        if end:
            return 0
        n += 1


if __name__ == "__main__":
    sys.exit(main())
