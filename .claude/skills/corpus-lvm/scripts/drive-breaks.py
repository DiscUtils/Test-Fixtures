#!/usr/bin/env python3
"""What the driver makes of broken forms, before their images are built: lvm2 and the kernel start each edited copy of a base in the VM and read its
volumes; the answer stands beside that of lvmcheck.py.

    drive-breaks.py [NAME...] [--recipes BASE] [--work DIR]      names and bases as for probe-breaks.py, which must run in the same place

A line per break: NAME, `agrees` or `DIFFERS`, and for the latter what each says of a volume, with lvm2's lines. The result of every break (what each
volume reads as, lvm2's exit code and lines, the kernel's lines) goes to WORK/driver.json. Many breaks share a boot: lvm2 is shown the disks of
one at a time (`--devices`). One that hangs costs its boot; those after it get another. In WSL as root, from the repository root. Exit 1 on a difference."""
import argparse
import hashlib
import json
import mmap
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP, LIMIT = 65536, 1 << 28
DISKS = 24      # in one boot


def inside(job):
    """In the VM: every break of the job in turn, a JSON line each."""
    def run(*argv, t=60):
        try:
            r = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=t)
            return r.returncode, [x for x in (r.stdout + r.stderr).splitlines() if x.strip()]
        except subprocess.TimeoutExpired:
            return "timeout", []
    subprocess.run(["mount", "-t", "devtmpfs", "dev", "/dev"], check=True)      # init.sh leaves a tmpfs with four disks (vmjob.py does the same)
    buf = mmap.mmap(-1, STEP)      # past the page cache, whose read-ahead fails blocks beside a bad one
    for b in json.loads(Path(job).read_text()):
        print(json.dumps({"name": b["name"], "begin": True}), flush=True)
        only = ["--devices", ",".join(b["devices"])]
        subprocess.run(["dmesg", "-C"])
        code, lines = run("vgchange", "-ay", *only)
        _, listed = run("lvs", "--noheadings", "-o", "vg_name,lv_name,lv_dm_path", "--separator", "|", *only)
        out = {}
        for x in listed:
            p = [y.strip() for y in x.split("|")]
            if len(p) != 3:
                continue
            node = p[2]
            try:
                fd = os.open(node, os.O_RDONLY | os.O_DIRECT)
            except OSError:
                out[f"/{p[0]}/{p[1]}"] = None
                continue
            size, h, ranges, at = os.lseek(fd, 0, 2), hashlib.sha256(), [], 0
            while at < min(size, LIMIT):
                n = min(STEP, size - at)
                try:
                    if os.preadv(fd, [memoryview(buf)[:n]], at) < n:      # it stops short at a block that fails
                        raise OSError
                    h.update(memoryview(buf)[:n])
                    if ranges and sum(ranges[-1]) == at:
                        ranges[-1][1] += n
                    else:
                        ranges.append([at, n])
                except OSError:
                    pass
                at += n
            os.close(fd)
            out[f"/{p[0]}/{p[1]}"] = [size, ranges, h.hexdigest()] if ranges else None
        _, log = run("dmesg", "--level", "err,warn")
        run("vgchange", "-an", *only)
        run("dmsetup", "remove_all", "--deferred")
        print(json.dumps({"name": b["name"], "code": code, "lines": lines[:12], "volumes": out, "kernel": log[-12:]}), flush=True)


def ours(disks):
    import lvmcheck as lc
    import lvmdisk as ld
    import wrong
    opened = [ld.Disk(str(p)) for p in disks]
    try:
        out = {}
        s = lc.Checked(opened)
        for p, d in wrong.shown(s).items():
            if d is None:
                out[p] = None
                continue
            parts, h, ranges = {k: v for k, v in wrong.reads(d).items() if k < LIMIT}, hashlib.sha256(), []
            for at, b in parts.items():
                if b is not None:
                    h.update(b)
                    if ranges and sum(ranges[-1]) == at:
                        ranges[-1][1] += len(b)
                    else:
                        ranges.append([at, len(b)])
            out[p] = [d.size, ranges, h.hexdigest()] if ranges else None
        pools = {f"/{g}/{n}" for g, vg in ld.Stack(opened).vgs.items() for n, lv in vg.lvs.items() if any(ld.seg_type(x)[0] in ("thin-pool", "vdo-pool") for x in lv.segments)}
        return out, dict(s.refused), pools
    finally:
        for d in opened:
            d.f.close()


def main():
    if sys.argv[1:2] == ["--inside"]:
        return inside(sys.argv[2])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--recipes", metavar="BASE")
    ap.add_argument("--work", type=Path, default=Path("/root/probe-lvm"))
    a = ap.parse_args()
    import importlib.util
    spec = importlib.util.spec_from_file_location("probe_breaks", HERE / "probe-breaks.py")
    pb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pb)
    cases = pb.live()
    todo, results, good = [], {}, True
    room = a.work / "drive"
    shutil.rmtree(room, ignore_errors=True)
    for k, rec in enumerate(pb.wanted(a.names, a.recipes)):
        try:
            todo.append((pb.title(rec), pb.edited(pb.md.broken(rec, cases), rec["base"], a.work, room / f"b{k}")))
        except (pb.md.Fatal, subprocess.CalledProcessError, OSError) as e:
            print(f"{pb.title(rec)}\tFAILED\t{str(e)[-300:]}", flush=True)
            good = False
    etc = room / "etc"
    etc.mkdir(parents=True, exist_ok=True)
    for c in (HERE / "etc").glob("lvm*.conf"):
        shutil.copy(c, etc)
    mine = {n: ours(d) for n, d in todo}
    while todo:
        batch, disks = [], []
        while todo and len(disks) + len(todo[0][1]) <= DISKS:
            name, own = todo.pop(0)
            batch.append({"name": name, "devices": [f"/dev/vd{chr(97 + len(disks) + i)}" for i in range(len(own))], "disks": own})
            disks += own
        (room / "job.json").write_text(json.dumps([{k: v for k, v in b.items() if k != "disks"} for b in batch]))
        tools = "/opt/corpus/tools/lvm2-2.03.44"
        cmd = (f"export PATH={tools}/sbin:{tools}/bin:$PATH LVM_SYSTEM_DIR=/run/etc; mkdir -p /run/lvm /run/etc; cp {etc}/* /run/etc; "
               f"python3 -B {HERE / 'drive-breaks.py'} --inside {room / 'job.json'}")
        try:
            r = subprocess.run(["sh", str(HERE.parents[1] / "corpus-base-setup" / "scripts" / "vm" / "vm-run.sh"), "--kernel", "7.3-all", "--quiet",
                                *[x for d in disks for x in ("--disk", str(d))], "--", "sh", "-c", cmd], capture_output=True, text=True, errors="replace", timeout=420)
            said = r.stdout
        except subprocess.TimeoutExpired as e:
            said = (e.stdout or b"").decode("utf-8", "replace")
        begun = None
        for x in said.splitlines():
            if x.startswith('{"name"'):
                e = json.loads(x)
                begun = e["name"]
                if "begin" not in e:
                    results[begun] = e
        left = [b for b in batch if b["name"] not in results]
        if left:
            if left[0]["name"] == begun or begun is None:      # this one took the VM down
                print(f"{left[0]['name']}\tNO ANSWER\t{said[-300:]!r}", flush=True)
                good = False
                left = left[1:]
            todo[:0] = [(b["name"], b["disks"]) for b in left]
        for b in batch:
            e = results.get(b["name"])
            if not e:
                continue
            (own, refused, pools), theirs = mine[b["name"]], e["volumes"]
            theirs = {p: v for p, v in theirs.items() if p not in pools}
            odd = [f"{p}: driver {theirs.get(p)}, here {own.get(p)}" for p in sorted(set(own) | set(theirs)) if p.split("/")[2] and theirs.get(p) != own.get(p)
                   and (p in own or theirs.get(p) is not None)]
            good &= not odd
            print(f"{b['name']}\t{'DIFFERS' if odd else 'agrees'}\t" + (f"{'; '.join(odd)[:420]} | refused {refused} | {' / '.join(e['lines'])[:420]} | {' / '.join(e['kernel'])[-300:]}" if odd else ""), flush=True)
    (a.work / "driver.json").write_text(json.dumps(results, indent=1))
    shutil.rmtree(room, ignore_errors=True)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
