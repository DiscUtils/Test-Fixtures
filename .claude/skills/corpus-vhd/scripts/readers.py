#!/usr/bin/env python3
"""readers.py WORK [only]: (in WSL) qemu 11.2.0, libvhdi, 7-Zip and vhd-util check on WORK/out; one line a run in WORK/readers.jsonl.
qemu gets a copy it may write when the log waits, for it replays only then."""
import json, os, re, resource, shutil, signal, socket, struct, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import build, designs
T = os.path.expanduser("~/corpus-vhd/tools"); QEMU = "/opt/corpus/tools/qemu-11.2.0/bin"
LIMIT, MEMORY = int(os.environ.get("LIMIT", 60)), 2 << 30
VERSION = {"qemu": "11.2.0", "libvhdi": "20261228", "7zip": "26.07", "vhd-util": "4.0.8"}


def limits(): resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY)); os.setsid()
def start(argv, **k): return subprocess.Popen(argv, preexec_fn=limits, stdin=subprocess.DEVNULL, **k)
def end(p):
    try: os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError: pass
    p.wait()


def ranges(disk): return list(build.slices(disk)) if disk else []


class Nbd:
    def __init__(self, path):
        self.s = socket.socket(socket.AF_UNIX); self.s.settimeout(LIMIT); self.s.connect(path); assert self.take(16) == b"NBDMAGICIHAVEOPT"; self.take(2)
        self.s.sendall(struct.pack(">I", 3) + b"IHAVEOPT" + struct.pack(">II", 1, 0)); self.size = struct.unpack(">Q", self.take(8))[0]; self.take(2)
    def take(self, n):
        b = b""
        while len(b) < n:
            c = self.s.recv(n - len(b))
            if not c: raise ConnectionError("the server went away")
            b += c
        return b
    def read(self, at, n):
        self.s.sendall(struct.pack(">IHHQQI", 0x25609513, 0, 0, 1, at, n)); _, err, _ = struct.unpack(">IIQ", self.take(16))
        if err: raise OSError(err, os.strerror(err))
        return self.take(n)


def pieces(disk, sector, read, size):
    """the answer in the shape of vhdlab.exe"""
    import hashlib
    out = []; until = time.time() + LIMIT
    for at, n, *_ in ranges(disk):
        h, bad, first = hashlib.sha256(), 0, None
        for i in range(0, n, 1 << 20):
            m = min(1 << 20, n - i)
            if time.time() > until: return f"timeout: at byte {at + i} of the disk after {LIMIT} s"
            try:
                b = read(at + i, m)
                if len(b) != m: raise OSError(5, "short read")
                h.update(b)
            except OSError as e:
                first = first or e; step = sector if bad < 8192 else m
                for k in range(0, m, step):
                    try: bad += len(read(at + i + k, step)) != step and step // sector
                    except OSError: bad += step // sector
        out.append({"win32": first.errno or 5, "text": first.strerror, "sectors": bad, "of": n // sector} if first else h.hexdigest())
    return {"open": "ok", "attach": "ok", "bytes": size, "sector": sector, "ranges": out}


def no(text): return {"open": {"win32": 1, "text": build.short(" ".join(text.split()))[-400:]}}


def qemu(file, disk, fmt, write):
    with tempfile.TemporaryDirectory() as d:
        if write: shutil.copytree(os.path.dirname(file), d + "/c", copy_function=lambda a, b: subprocess.run(["cp", "--sparse=always", a, b], check=True)); file = d + "/c/" + os.path.basename(file)
        p = start([QEMU + "/qemu-nbd", "-f", {"vhd": "vpc"}.get(fmt, fmt), *([] if write else ["-r"]), "-k", d + "/s", file], stderr=subprocess.PIPE, text=True)
        try:
            until = time.time() + LIMIT
            while time.time() < until:
                if p.poll() is not None: return no(p.stderr.read())
                try: n = Nbd(d + "/s"); break
                except (FileNotFoundError, ConnectionRefusedError): time.sleep(.02)
            else: return "timeout"
            return pieces(disk, disk.sector if disk else 512, n.read, n.size)
        except socket.timeout: return "timeout"
        except ConnectionError as e: p.wait(5); t = p.stderr.read(); return no(t) if p.returncode == 1 else f"crash: signal {-p.returncode} " + t[-200:]
        finally: end(p)


def libvhdi(file, disk, fmt, write):
    with tempfile.TemporaryDirectory() as d:
        p = start([T + "/libvhdi-20261228/bin/vhdimount", file, d], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            try: p.wait(LIMIT)
            except subprocess.TimeoutExpired: return "timeout"
            out = p.stdout.read() if p.returncode else ""
            names = sorted(os.listdir(d), key=lambda n: int(re.sub(r"\D", "", n) or 0))
            if p.returncode or not names: return no(out or "nothing mounted") if p.returncode >= 0 else f"crash: signal {-p.returncode}"
            fd = os.open(f"{d}/{names[-1]}", os.O_RDONLY)
            try: return pieces(disk, disk.sector if disk else 512, lambda at, n: os.pread(fd, n, at), os.fstat(fd).st_size)
            finally: os.close(fd)
        finally: subprocess.run(["fusermount3", "-u", "-q", "-z", d], stderr=subprocess.DEVNULL); end(p)


def sevenzip(file, disk, fmt, write):
    """7-Zip gives the disk as one stream; a disk over 8 GiB is not read"""
    import hashlib
    if disk and disk.size > 8 << 30: return "too large"
    kind = {"vhd": "-tvhd", "vhdx": "-tvhdx"}[fmt]
    with tempfile.TemporaryFile() as err:
        p = start([T + "/7zip-26.07/7zz", "x", "-so", "-y", "-bb0", kind, file], stdout=subprocess.PIPE, stderr=err); size = 0; until = time.time() + LIMIT; rs = [[at, at + n, hashlib.sha256()] for at, n, *_ in ranges(disk)]; k = 0
        try:
            while b := p.stdout.read(1 << 20):
                pos, size = size, size + len(b)
                while k < len(rs) and rs[k][0] < size:
                    a, z = max(rs[k][0], pos), min(rs[k][1], size); rs[k][2].update(memoryview(b)[a - pos:z - pos])
                    if rs[k][1] > size: break
                    k += 1
                if time.time() > until: return "timeout"
            p.wait(); err.seek(0); text = err.read().decode(errors="replace")
        finally: end(p)
        if size == 0: return no(text or "no data")
        bad = p.returncode != 0
        return {"open": "ok", "attach": "ok", "bytes": disk.size if disk and bad else size, "sector": disk.sector if disk else 512, "stopped": size if bad else None, "message": " ".join(text.split())[-200:] if bad else None,
                "ranges": [h.hexdigest() if z <= size and not (bad and z == size) else {"win32": 5, "text": "stream ends with an error" if bad else "the stream ends", "sectors": 1, "of": 1} for a, z, h in rs]}


def check(file, disk, fmt, write):
    p = subprocess.run([T + "/blktap-v4.0.8/bin/vhd-util", "check", "-n", os.path.basename(file)], cwd=os.path.dirname(file), capture_output=True, text=True, timeout=LIMIT)
    return {"check": p.returncode, "text": " ".join((p.stdout + p.stderr).split())[:300]}


def main(work, only):
    designs.prepare(work); done = []
    for slug, x in designs.FIX.items():
        if slug in designs.OPENS: x["disk"] = designs.OPENS[slug]   # a reader that opens it all the same is compared with this
        if only and not re.search(only, slug): continue
        fmt = slug.split("-")[0]; file = f"{work}/out/{slug}/{x['files'][0]}"
        for name, fn in [("qemu", qemu), ("libvhdi", libvhdi), ("7zip", sevenzip)] + ([("vhd-util", check)] if fmt == "vhd" else []):
            t = time.time()
            try: a = fn(file, x["disk"], fmt, slug in designs.PENDING)
            except Exception as e: a = f"failed: {type(e).__name__} {e}"
            row = {"id": slug, "reader": name, "version": VERSION[name], "seconds": round(time.time() - t, 2)}
            if isinstance(a, dict) and "check" in a: row |= {"result": "checked", "shows": f"exit {a['check']}: {a['text']}"}
            elif isinstance(a, str): row |= {"result": a.split(":")[0], "shows": a}
            else:
                word, what = build.verdict(x, a); row |= {"result": word, "shows": what + (f" [{a['message']}]" if a.get("message") else "")}
            done.append(row); print(slug, name, row["result"], row["shows"][:170], flush=True)
    if only: done += [r for l in open(work + "/readers.jsonl", encoding="utf-8") for r in [json.loads(l)] if not re.search(only, r["id"])]
    open(work + "/readers.jsonl", "w", encoding="utf-8").writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in done)


if __name__ == "__main__": main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
