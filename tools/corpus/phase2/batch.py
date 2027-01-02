#!/usr/bin/env python3
"""One build VM for the jobs of many images: a boot costs seconds, a job tenths of one. While a server runs, envlib.vm_job sends it every job
that is not part of a build log or a crash; the images' files are the VM's disks one image at a time (vmbatch.py says what happens inside).

Usage (WSL, root):
    batch.py -- COMMAND...     run the command with a server; every observe.py, build-design.sh and replay.py under it uses the server
                               (CORPUS_VM_SERVER, its socket). Several may run side by side: the jobs take turns.
observe.py with more than one slug starts one of its own.

A batch VM's kernel drops no line: its rate limits are switched off before the first job (unlimit). A limit belongs to a place in the
kernel, not to a volume (btrfs has one per level for all volumes), so the lines of one image would take from the next one's.

A job that must not share a boot is run again alone, in a boot of its own as without a server: after an oops, a warning, a hang (LIMIT
seconds, $CORPUS_VM_LIMIT), kernel lines that came late, a kernel log that overflowed. The server then boots
anew where that ended its VM, and goes on with the next image. The VM ends with its server, also when that is killed. Another kernel or memory size ends the VM and boots another. What a VM
cannot take (more disks than SLOTS) runs alone. The server prints a line on stderr for each job run again and one with its counts at the end.

The images' disks are virtio disks as in any boot, not loop devices on a carrier disk: the driver's names (vda), and with them its messages,
its sysfs folders and the format's own hooks, are the same alone and in a batch."""
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
VM_RUN = REPO / ".claude/skills/corpus-base-setup/scripts/vm/vm-run.sh"
VMBATCH = HERE / "vmbatch.py"
LIMIT = float(os.environ.get("CORPUS_VM_LIMIT", 120))   # seconds for one job, in a batch or alone
SLOTS = 8
KERNELS = Path("/opt/corpus/kernels")   # as vm-run.sh has them
ENDBR64 = bytes.fromhex("f30f1efa")
ALLOW = bytes.fromhex("b801000000c3")   # mov eax, 1; ret: what ___ratelimit answers for a line that may be printed
FILE_ARGS = ("--file", "--keys", "--contents")   # the job's own files: copied to /job, since the VM caches the host's folders and may see an old one


class Gone(Exception):
    """The VM died, hangs or cannot be talked to: the reason."""


# $1 is the VM's folder, the rest its command. The reader of the pipe waits in the VM's own process group, so it can only end this VM.
WITH_US = 'exec 3<&0; (read -r _ <&3; rm -rf "$1"; kill -KILL 0) & shift; exec "$@" </dev/null 3<&-'


def start(argv, folder, log):
    """The VM's command in a session of its own, and the pipe that holds it: when that closes, also because this process was killed, the
    command and all it started are killed and `folder` goes."""
    end, hold = os.pipe()   # neither is inherited by another child
    try:
        return subprocess.Popen(["sh", "-c", WITH_US, "sh", str(folder), *argv], stdin=end, stdout=log, stderr=subprocess.STDOUT, start_new_session=True), hold
    except BaseException:
        os.close(hold)
        raise
    finally:
        os.close(end)


def ratelimit_code(vmlinux):
    """(the physical address, the first bytes) of the kernel's rate limit function in the kernel `vmlinux`."""
    names = subprocess.run(["nm", str(vmlinux)], check=True, capture_output=True, text=True).stdout
    at = next((int(m[1], 16) for m in re.finditer(r"^([0-9a-f]+) [Tt] _{2,3}ratelimit$", names, re.M)), None)
    for m in re.finditer(r"^ +LOAD +(\S+) +(\S+) +(\S+) +(\S+)", subprocess.run(["readelf", "-lW", str(vmlinux)], check=True, capture_output=True, text=True).stdout, re.M):
        offset, virtual, physical, size = (int(x, 16) for x in m.groups())
        if at is not None and virtual <= at < virtual + size:
            with open(vmlinux, "rb") as f:
                f.seek(offset + at - virtual)
                return physical + at - virtual, f.read(len(ENDBR64) + len(ALLOW))
    raise Gone(f"{vmlinux}: no rate limit function found")


class Stub:
    """QEMU's gdb server on the unix socket `path`, by its remote protocol. The VM stands still from the connection until detach."""

    def __init__(self, path):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.settimeout(30)
        self.s.connect(path)
        self.f = self.s.makefile("rb")

    def ask(self, packet):
        self.s.sendall(f"${packet}#{sum(packet.encode()) % 256:02x}".encode())
        while True:
            while (c := self.f.read(1)) != b"$":
                if not c:
                    raise Gone("QEMU's gdb server ended")
            said = bytearray()
            while (c := self.f.read(1)) not in (b"#", b""):
                said += c
            self.f.read(2)
            self.s.sendall(b"+")
            if said[:1] not in (b"T", b"S"):   # not the stop's own report
                return said.decode()

    def close(self):
        self.f.close()
        self.s.close()


def unlimit(stub, address, code):
    """Make the kernel's rate limit function allow every line, in the memory of the VM behind `stub`."""
    skip = len(ENDBR64) if code.startswith(ENDBR64) else 0
    if stub.ask("Qqemu.PhyMemMode:1") != "OK":
        raise Gone("QEMU's gdb server has no physical memory mode")
    have = stub.ask(f"m{address:x},{len(code):x}")
    if have != code.hex():
        raise Gone(f"the VM's memory at {address:#x} is not the kernel's rate limit function: {have}")
    if stub.ask(f"M{address + skip:x},{len(ALLOW):x}:{ALLOW.hex()}") != "OK":
        raise Gone("the VM's memory could not be written")
    stub.ask("Qqemu.PhyMemMode:0")
    stub.ask("D")


class VM:
    """A booted batch VM."""

    def __init__(self, kernel, mem):
        self.key, self.n, self.nodes, self.k = (kernel, mem), 0, {i: f"none{i}" for i in range(SLOTS)}, 0
        self.last = None   # who ran the last job
        self.dir = Path(tempfile.mkdtemp(prefix="vm-batch.", dir="/tmp"))
        for d in ("in", "out"):
            (self.dir / d).mkdir()
        argv = [str(VM_RUN), "--kernel", kernel, "--smp", "1", *mem, "--slots", str(SLOTS), "--qmp", str(self.dir / "qmp"), "--job-dir", str(self.dir),
                "--", "python3", str(VMBATCH)]
        self.qmp = None
        with open(self.dir / "vm-run.log", "wb") as log:
            self.p, self.hold = start(argv, self.dir, log)
        try:
            self.wait(self.dir / "ready", 60)
            s = socket.socket(socket.AF_UNIX)
            s.connect(str(self.dir / "qmp"))
            self.qmp = s.makefile("rw")
            self.qmp.readline()
            self.do("qmp_capabilities")
            code = ratelimit_code(KERNELS / f"linux-{kernel}" / "vmlinux")   # read first: a VM that stands still long sees its clock jump
            self.do("human-monitor-command", **{"command-line": f"gdbserver unix:{self.dir / 'gdb'},server=on,wait=off"})
            stub = Stub(str(self.dir / "gdb"))
            try:
                unlimit(stub, *code)
            finally:
                stub.close()
        except (Gone, OSError, subprocess.CalledProcessError) as e:
            self.kill()
            raise Gone(f"the batch VM did not come up: {e}")

    def do(self, command, **args):
        self.qmp.write(json.dumps({"execute": command, "arguments": args}) + "\n")
        self.qmp.flush()
        while True:
            line = self.qmp.readline()
            if not line:
                raise Gone("QEMU ended")
            r = json.loads(line)
            if "error" in r:
                raise Gone(f"QEMU: {command}: {r['error']['desc']}")
            if "return" in r:
                return r["return"]

    def wait(self, path, limit):
        end = time.monotonic() + limit
        while not path.exists():
            if self.p.poll() is not None and not path.exists():
                raise Gone("the VM ended: " + (self.dir / "vm-run.log").read_text(errors="replace").strip()[-300:])
            if time.monotonic() > end:
                raise Gone(f"no answer in {limit:.0f} s")
            time.sleep(0.005)

    def slot(self, i, path):
        """Put a file in slot i (None: nothing). The VM has no driver on the disk."""
        self.k += 1
        node, opts = f"file{self.k}", {"driver": "file", "filename": str(path), "cache": {"direct": True}} if path else \
            {"driver": "null-co", "size": 1 << 20, "read-zeroes": True}
        self.do("blockdev-add", **{"node-name": node, **opts})
        self.do("blockdev-reopen", options=[{"driver": "raw", "node-name": f"slot{i}", "cache": {"direct": True}, "file": node}])
        self.do("blockdev-del", **{"node-name": self.nodes[i]})
        self.nodes[i] = node

    def job(self, disks, args):
        """The job's result object and what vmbatch.py says of it."""
        n, args = self.n, list(args)
        self.n += 1
        for i, a in enumerate(args[:-1]):
            if a in FILE_ARGS:
                kept = f"in/{n}.{Path(args[i + 1]).name}"
                shutil.copyfile(args[i + 1], self.dir / kept)
                args[i + 1] = f"/job/{kept}"
        for i, d in enumerate(disks):
            self.slot(i, d)
        tmp = self.dir / "in" / f"{n}.tmp"
        tmp.write_text(json.dumps({"disks": len(disks), "args": args}), encoding="utf-8")
        tmp.rename(self.dir / "in" / f"{n}.json")
        self.wait(self.dir / "out" / f"{n}.json", LIMIT)
        said, result = json.loads((self.dir / "out" / f"{n}.json").read_text()), self.dir / "out" / f"{n}.result.json"
        res = json.loads(result.read_text(encoding="ascii")) if result.exists() else None
        if not said["end"]:   # the files are free again, and the next job may have fewer disks
            for i in range(len(disks)):
                self.slot(i, None)
        for f in [result, *(self.dir / "in").glob(f"{n}.*")]:
            f.unlink(missing_ok=True)
        return res, said

    def kill(self):
        if self.p.poll() is None:
            os.killpg(self.p.pid, signal.SIGKILL)   # the session of start(): vm-run.sh and its QEMU
        self.p.wait()
        if self.hold is not None:
            os.close(self.hold)
            self.hold = None
        shutil.rmtree(self.dir, ignore_errors=True)

    def stop(self):
        try:
            (self.dir / "stop").write_text("")
            self.p.wait(20)
        except (OSError, subprocess.TimeoutExpired):
            pass
        self.kill()


class Server:
    """The VM's owner: `with Server() as s:` gives a socket that ask() and settled() talk to, and sets $CORPUS_VM_SERVER."""

    def __init__(self):
        self.vm, self.lock, self.counts, self.late = None, threading.Lock(), {"jobs": 0, "boots": 0, "again": 0}, {}

    def __enter__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="vm-server.", dir="/tmp"))
        self.path = str(self.dir / "s")
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.bind(self.path)
        self.sock.listen(64)
        threading.Thread(target=self.accept, daemon=True).start()
        self.outer, os.environ["CORPUS_VM_SERVER"] = os.environ.get("CORPUS_VM_SERVER"), self.path
        return self

    def __exit__(self, *a):
        os.environ.pop("CORPUS_VM_SERVER", None)
        if self.outer:
            os.environ["CORPUS_VM_SERVER"] = self.outer
        self.sock.close()
        with self.lock:
            if self.vm:
                self.vm.stop()
        shutil.rmtree(self.dir, ignore_errors=True)
        print(f"batch: {self.counts['jobs']} job(s) in {self.counts['boots']} boot(s), {self.counts['again']} run again alone", file=sys.stderr)

    def accept(self):
        while True:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self.serve, args=(c,), daemon=True).start()

    def serve(self, c):
        with c, c.makefile("rw", encoding="ascii") as f:
            line = f.readline()
            if line:
                req = json.loads(line)
                try:
                    with self.lock:
                        reply = {"late": self.settle(req["who"], req.get("drop"))} if req.get("settle") else self.run(req)
                except Exception as e:   # said to the client, which then runs the job alone
                    reply = {"again": f"{type(e).__name__}: {e}"}
                f.write(json.dumps(reply) + "\n")

    def drop(self, stop=True):
        if self.vm:
            (self.vm.stop if stop else self.vm.kill)()
        self.vm = None

    def run(self, req):
        if len(req["disks"]) > SLOTS:
            return {"again": f"{len(req['disks'])} disks, and the batch VM has {SLOTS} slots"}
        if odd := [d for d in req["disks"] if os.stat(d).st_size % 4096]:
            return {"again": f"{Path(odd[0]).name}: a size that needs another cache mode (vm-run.sh)"}
        self.counts["jobs"] += 1
        res, why = None, None
        if self.vm and self.vm.key != (req["kernel"], req["mem"]):
            self.collect()
            self.drop()
        kept = [(Path(d), Path(d + ".before")) for d in req["disks"]]
        for d, copy in kept:
            subprocess.run(["cp", "--sparse=always", str(d), str(copy)], check=True)
        try:
            if not self.vm:
                self.vm = VM(req["kernel"], req["mem"])
                self.counts["boots"] += 1
            last, self.vm.last = self.vm.last, req["who"]
            res, said = self.vm.job(req["disks"], req["args"])
            if said["late"]:
                self.late.setdefault(last, []).extend(said["late"])
            why = said["again"]
            if said["end"]:
                if said["end"] != why:
                    print(f"batch: {req['label']}: the boot ends, {said['end']}", file=sys.stderr, flush=True)
                self.drop()
        except Gone as e:
            why = str(e)
            self.drop(stop=False)
        if why:
            self.counts["again"] += 1
            print(f"batch: {req['label']}: run again alone, {why}", file=sys.stderr, flush=True)
            for d, copy in kept:   # as they were before the job, which may have written to them
                copy.replace(d)
            self.drop()   # one VM at a time
            return {"again": why}
        for _, copy in kept:
            copy.unlink()
        return {"result": res}

    def collect(self):
        """Ask the VM for the kernel lines that came after the check of its last job."""
        try:
            _, said = self.vm.job([], ["--settle"])
            if said["late"]:
                self.late.setdefault(self.vm.last, []).extend(said["late"])
            self.vm.last = None
        except Gone:
            self.drop(stop=False)

    def settle(self, who, drop=False):
        """The kernel lines that came after the check of a job of `who`; with `drop` the VM ends."""
        if self.vm and self.vm.last == who:
            self.collect()
        if drop:
            self.drop()
        return self.late.pop(who, [])


def send(server, req):
    with socket.socket(socket.AF_UNIX) as s:
        s.connect(server)
        with s.makefile("rw", encoding="ascii") as f:
            f.write(json.dumps(req) + "\n")
            f.flush()
            line = f.readline()
    return json.loads(line) if line else {"again": "the batch server ended"}


def ask(server, kernel, mem, disks, args, label):
    """The result object of one job run by the server, or None when it must be run alone."""
    return send(server, {"who": os.getpid(), "kernel": kernel, "mem": mem, "disks": [str(Path(d).resolve()) for d in disks],
                         "args": [str(a) for a in args], "label": label}).get("result")


def settled(drop=False):
    """The late kernel lines of this process's jobs since the last call: with any, what they gave is not to be trusted. [] without a server.
    With `drop` the server's VM ends, before a boot of the caller's own."""
    server = os.environ.get("CORPUS_VM_SERVER")
    return send(server, {"who": os.getpid(), "settle": True, "drop": drop}).get("late", []) if server else []


def main():
    if len(sys.argv) < 3 or sys.argv[1] != "--":
        print(__doc__)
        return 2
    with Server():
        return subprocess.run(sys.argv[2:]).returncode


if __name__ == "__main__":
    sys.exit(main())
