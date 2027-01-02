#!/usr/bin/env python3
"""Read a whole ReiserFS 3 volume with a Linux kernel in a throwaway machine (WSL, root; run-machine.sh beside this script).

    machine-read.py KERNEL IMAGE [IMAGE2 ...] [--options OPTS] [--jdev]

KERNEL: 2.2, 2.4, 2.6.20, arm64. Sparse copies of the images are the machine's disks; the first is mounted ro plus OPTS, with
--jdev the second as its journal device (2.6.20 and arm64). Stdout: walk's lines (machine.c), sorted by path, then
"linux <version>: N objects, E errors". A refused mount: "REFUSED <kernel lines>", exit 1. A hang: "HANGS after N s", exit 3.
A machine that died: "ENDED <kernel lines>", exit 3; a listing that
arrived damaged: "BROKEN ...", exit 3. Exit 2: errors within (also usage). TIMEOUT: seconds (300)."""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = "/opt/corpus/work-reiser3/machines"
STAMP = re.compile(r"^(<\d>)?\[ *\d+\.\d+\] ?")
LOUD = re.compile(r"(?i:error|warning)|vs-\d+|\b[A-Za-z]{1,6}-\d{4,6}\b|Oops|\bBUG\b|(?i:panic)|Unable to handle")


def driver_lines(console):
    """The kernel's lines after it started init: what the mount and the reads made it say."""
    lines = [STAMP.sub("", x) for x in console.split("\n")]
    start = max((i for i, x in enumerate(lines) if x.startswith("Freeing unused kernel") or x.startswith("Run /init")), default=-1)
    skip = ("with arguments", "with environment", "/init", "rdinit=", "HOME=", "TERM=")
    return [x for x in lines[start + 1:] if x.strip() and not x.startswith("Run /init") and not x.strip().startswith(skip)
            and not x.startswith(("Restarting system", "reboot: ", "Rebooting in", "md: stopping", "Synchronizing SCSI"))]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("kernel", choices=["2.2", "2.4", "2.6.20", "arm64"])
    p.add_argument("images", nargs="+")
    p.add_argument("--options", default="")
    p.add_argument("--jdev", action="store_true")
    a = p.parse_args()
    if a.jdev and (len(a.images) < 2 or a.kernel in ("2.2", "2.4")):
        p.error("--jdev needs a second image and 2.6.20 or arm64")
    os.makedirs(WORK, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="read.", dir=WORK)
    try:
        copies = []
        for i, image in enumerate(a.images):
            copies.append(os.path.join(tmp, f"d{i + 1}.img"))
            subprocess.run(["cp", "--sparse=always", "--", image, copies[-1]], check=True)
        opts = ",".join(["ro"] + [o for o in a.options.split(",") if o] + (["jdev=/dev/@D2"] if a.jdev else []))
        job = os.path.join(tmp, "job.txt")
        with open(job, "w") as f:
            f.write(f"mount @D1 /r reiserfs {opts}\nwalk /r\n")
        run = subprocess.run(["bash", os.path.join(HERE, "run-machine.sh"), a.kernel, job, *copies], stdout=subprocess.PIPE,
                             env={**os.environ, "MACHINE_OUT": tmp})
        if not os.path.exists(os.path.join(tmp, "status")):
            sys.stdout.buffer.write(run.stdout)
            return 2
        state, secs = open(os.path.join(tmp, "status")).read().split()[:2]
        results = open(os.path.join(tmp, "results.txt"), encoding="latin-1").read().split("\n")
        console = open(os.path.join(tmp, "console.log"), encoding="latin-1").read()
    finally:
        shutil.rmtree(tmp)

    said = driver_lines(console)
    for x in said:
        if LOUD.search(x):
            print(x, file=sys.stderr)
    version, errno = "?", {}
    objects, printed, walked = [], hashlib.sha256(), None
    for x in results:
        if x.startswith("@version\t"):
            version = x.split("\t")[1]
        elif x.startswith("@result\t"):
            f = x.split("\t")
            errno[f[2]] = int(f[4])
        elif x.startswith(("OK ", "ERR ")):
            printed.update((x + "\n").encode("latin-1"))
            objects.append(x)
        elif x.startswith("@walked\t"):
            walked = x.split("\t")[1:]
    if errno.get("mount") in (2, 6, 16, 19):	# no device, no such file system: the machine's fault, no verdict
        print(f"ENDED mount: errno {errno['mount']} | " + " | ".join(said[-40:]))
        return 3
    if errno.get("mount"):
        print("REFUSED " + (" | ".join(said) or f"mount: errno {errno['mount']}"))
        return 1
    if state == "done" and errno.get("walk") == 0 and walked != [str(len(objects)), printed.hexdigest()]:
        print(f"BROKEN the machine printed {walked and walked[0]} lines of walk, {len(objects)} arrived, not as printed")
        return 3
    objects.sort(key=lambda x: x.split(" ")[-1])
    for x in objects:
        print(x)
    errors = sum(x.startswith("ERR ") for x in objects)
    if state == "hang":
        print(f"HANGS after {secs} s")
        return 3
    if state != "done" or errno.get("walk") is None:
        print("ENDED " + " | ".join(said[-40:]))
        return 3
    if errno["walk"]:
        print(f"ERR other - - - - - - {errno['walk']} /")
        errors += 1
    print(f"linux {version}: {len(objects)} objects, {errors} errors")
    return 2 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
