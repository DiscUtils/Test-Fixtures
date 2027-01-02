#!/usr/bin/env python3
"""readers.py WORK [SLUG ...]: (in WSL) qemu-img, qemu-io, qemu-img check, libvmdk (vmdkmount) and 7-Zip on WORK/out, each on a fresh copy; one line a run in WORK/readers/<slug>.jsonl.
Each answer is compared with the design: every range by its hash. qemu-img converts the disk; where that ends with an error it converts again with --salvage, which names the
sectors that fail. qemu-io reads each range (read -v, or read -P 0 where zeros or an error belong). libvmdk shows a chain as one file per link, the child last."""
import hashlib, json, os, re, resource, shutil, subprocess, sys, tempfile, time
import place
import designs, pages
from pathlib import Path
from disk import Disk, M
LIMIT, MEMORY = int(os.environ.get("LIMIT", 60)), 4 << 30
VERSION = {"qemu-img": "11.2.0", "qemu-io": "11.2.0", "qemu-img check": "11.2.0", "libvmdk": "20260714", "7zip": "26.07"}
class Hangs(Exception): pass
class Crashes(Exception): pass


def run(argv, out=subprocess.PIPE):
    """(exit, stdout, stderr); the largest peak memory of a run is kept in run.peak"""
    with tempfile.TemporaryFile() as err, tempfile.TemporaryFile() as text:
        p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=text if out == subprocess.PIPE else out, stderr=err, start_new_session=True, preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY)))
        until = time.time() + run.limit
        while True:
            pid, status, use = os.wait4(p.pid, os.WNOHANG)
            if pid: break
            if time.time() > until: os.killpg(p.pid, 9); os.wait4(p.pid, 0); p.returncode = -9; raise Hangs(f"{os.path.basename(argv[0])} did not end in {run.limit} s")
            time.sleep(.005)
        p.returncode = os.waitstatus_to_exitcode(status); run.peak = max(run.peak, use.ru_maxrss // 1024); err.seek(0); text.seek(0); e = err.read().decode(errors="replace")
        if p.returncode < 0: raise Crashes(f"signal {-p.returncode}: {e[-200:]}")
        return p.returncode, text.read().decode(errors="replace"), e
def refused(text): return {"refused": text}
def hashes(path, disk, bad=()):
    """the ranges of a raw file; bad: byte offsets that the program could not read"""
    out = []; size = os.path.getsize(path)
    with open(path, "rb") as f:
        for at, n, *_ in designs.slices(disk):
            e = [b for b in bad if at <= b < at + n]; h = hashlib.sha256(); f.seek(at); left = n
            while left and (b := f.read(min(M, left))): h.update(b); left -= len(b)
            out.append({"error": f"{len(e)} failed read(s) from {e[0]}"} if e else {"error": "the data ends"} if left else h.hexdigest())
    return {"bytes": size, "ranges": out}


def qemu_img(file, disk, d):
    argv = [place.QEMU + "/qemu-img", "convert", "-f", "vmdk", "-O", "raw"]; code, _, e = run([*argv, file, d + "/raw"])
    if not code: return hashes(d + "/raw", disk)
    code, o, _ = run([argv[0], "info", "--output=json", "-f", "vmdk", file])
    if code: return refused(e)
    if (size := json.loads(o)["virtual-size"]) > 1 << 44:       # no raw file here can be that long: the part that the design lists
        code, _, e = run([argv[0], "convert", "--image-opts", "-O", "raw", f"driver=raw,offset=0,size={disk.size},file.driver=vmdk,file.file.driver=file,file.file.filename={file}", d + "/raw"])
        return {**hashes(d + "/raw", disk, [0] if code else []), "bytes": size, "said": e}
    _, _, more = run([*argv, "--salvage", file, d + "/raw"])
    if not os.path.exists(d + "/raw"): return refused(e)            # info opens a disk whose parent is missing, convert does not
    bad = [int(m) for m in re.findall(r"reading offset (\d+)", more)]; return {**hashes(d + "/raw", disk, bad or [0]), "said": e}


def qemu_io(file, disk, d):
    argv = [place.QEMU + "/qemu-io", "-r", "-f", "vmdk"]; out = []; code, o, e = run([*argv, "-c", "length", file])
    if code: return refused(e)
    code, o, e = run([place.QEMU + "/qemu-img", "info", "--output=json", "-f", "vmdk", file]); size = json.loads(o)["virtual-size"]; said = ""
    for at, n, holds, _ in designs.slices(disk):
        code, o, e = run([*argv, "-c", f"read -v {at} {n}" if holds == "data" else f"read -P 0 {at} {n}", file]); t = o + e
        if "read failed" in t: out.append({"error": t.strip()}); said = t
        elif holds == "data": out.append(hashlib.sha256(b"".join(bytes.fromhex(m[1].replace(" ", "")) for l in o.split("\n") if (m := re.match(r"[0-9a-f]{8,}:(.{49})", l)))).hexdigest())
        else: out.append("other data" if "verification failed" in t else zeros(n))
    return {"bytes": size, "ranges": out, "said": said}


def libvmdk(file, disk, d):
    os.mkdir(d + "/m"); code, o, e = run([place.LIBVMDK + "/vmdkmount", file, d + "/m"])
    try:
        names = sorted(os.listdir(d + "/m"), key=lambda n: int(re.sub(r"\D", "", n) or 0))
        if code or not names: return refused(o + e)
        fd = os.open(f"{d}/m/{names[-1]}", os.O_RDONLY); out = []; first = None
        try:
            for at, n, *_ in designs.slices(disk):
                h, bad, got = hashlib.sha256(), 0, 0
                while got < n:
                    k = min(M, n - got)
                    try: b = os.pread(fd, k, at + got); h.update(b); k = len(b) or k; bad += not b
                    except OSError as x: bad += 1; first = first or x.strerror
                    got += k
                out.append({"error": first or "the data ends"} if bad else h.hexdigest())
            return {"bytes": os.fstat(fd).st_size, "ranges": out, "said": first or ""}
        finally: os.close(fd)
    finally: subprocess.run(["fusermount3", "-u", "-q", "-z", d + "/m"], stderr=subprocess.DEVNULL)


def sevenzip(file, disk, d):
    argv = [place.SEVENZIP, "x", "-so", "-y", "-bb0", "-tvmdk", file]
    if disk.size > 1 << 30:                                  # through dd, which leaves holes for the zeros
        with subprocess.Popen(["dd", "of=" + d + "/raw", "bs=1M", "iflag=fullblock", "conv=sparse", "status=none"], stdin=subprocess.PIPE) as to: code, _, e = run(argv, to.stdin)
    else:
        with open(d + "/raw", "wb") as f: code, _, e = run(argv, f)
    if not os.path.getsize(d + "/raw"): return refused(e or "no data")
    return {**hashes(d + "/raw", disk, [] if not code else [os.path.getsize(d + "/raw")]), "said": e if code else ""}


def check(file, disk, d): code, o, e = run([place.QEMU + "/qemu-img", "check", "-f", "vmdk", file]); return {"check": code, "said": o + e}


def zeros(n):
    h = hashlib.sha256(); [h.update(bytes(min(M, n - i))) for i in range(0, n, M)]; return h.hexdigest()
def compare(disk, a):
    """what differs from one answer; [] when it is that answer"""
    bad = [] if a["bytes"] == disk.size else [f"{a['bytes']} bytes, not {disk.size}"]
    for (at, n, holds, h), got in zip(designs.slices(disk), a["ranges"]):
        want = zeros(n) if holds == "zeros" else h; err = isinstance(got, dict)
        if holds == "error": bad += [] if err else [f"{at}+{n} no error" + (" but zeros" if got == zeros(n) else " but data")]
        elif err: bad.append(f"{at}+{n} error: {got['error']}")
        elif got != want: bad.append(f"{at}+{n} " + ("zeros" if got == zeros(n) else "other data"))
    return bad


def judge(slug, a, again):
    """(the word of readers.tsv, what it shows)"""
    x = designs.FIX[slug]; disk = x["disk"]; broken = "-VAL-" not in x["cases"][0]; said = " ".join(a.get("said", "").split())
    if "check" in a: return ("not-detected" if a["check"] == 0 else "report-only"), f"exit {a['check']}: {said}"
    if "refused" in a: return "refuses", " ".join(a["refused"].split())
    if disk is None: return "not-detected", f"opens a disk of {a['bytes']} bytes" + (f" [{said}]" if said else "")
    bad = compare(disk, a)
    if not bad: return ("error-on-access" if any(r[2] == "error" for r in disk.runs) else "reads-as-valid"), ("the lenient answer: " if x["refuses"] else "") + "every range as the listing says" + (f" [{said}]" if said else "")
    if x["lenient"]:
        d = Disk(disk.size); d.runs = [list(r) for r in disk.runs]
        for at, (n, other) in x["lenient"].items():
            for r in other.runs:
                a0, b0 = max(r[0], at), min(r[0] + r[1], at + n)
                if a0 < b0: d._set(a0, b0 - a0, r[2], r[3][a0 - r[0]:b0 - r[0]] if r[2] == "bytes" else r[3], r[4])
        d.unsaid = disk.unsaid; d.list = None
        fails = all(r[2] == "error" for at, (n, _) in x["lenient"].items() for r in d.runs if r[0] < at + n and at < r[0] + r[1])
        if not compare(d, again(d)): return ("uses-redundant-copy" if "redundant_directory" in x["lenient_by"].values() else "error-on-access" if fails else "not-detected"), "the lenient answer: " + "; ".join(bad)
    met = any(s[2] == "error" and isinstance(g, dict) for s, g in zip(designs.slices(disk), a["ranges"]))       # an error where one belongs, and only the size or other ranges differ
    return ("not-detected" if broken and not met and not any("error:" in b for b in bad) else "error-on-access"), "differs: " + "; ".join(bad[:4]) + (f" [{said}]" if said else "")


READERS = {"qemu-img": qemu_img, "qemu-io": qemu_io, "qemu-img check": check, "libvmdk": libvmdk, "7zip": sevenzip}
def main(work, only):
    os.makedirs(work + "/readers", exist_ok=True)
    for slug in designs.chosen(only):
        done = []; x = designs.FIX[slug]; first = next(iter(x["files"])); run.limit = max(LIMIT, 600) if designs.probe(x).size > 64 << 30 else LIMIT      # 7-Zip writes every zero of the disk: minutes for 192 GiB
        for name, fn in READERS.items():
            def answer(disk, stored=False):
                with tempfile.TemporaryDirectory(dir=work) as d:
                    home, real = (designs.lay_out.filled(d, x["full"][1], 200, "ascii")) if x["full"] and not stored else (d + "/c", None)      # a parent named by its full path: as lay-out.py does it
                    for p in x["files"]: os.makedirs(os.path.dirname(f"{home}/{p}"), exist_ok=True); subprocess.run(["cp", "--sparse=always", f"{work}/out/{slug}/{p}", f"{home}/{p}"], check=True)
                    if real: designs.lay_out.replace(Path(home, first), designs.full_path(x, {p: pages.Image.load(f"{home}/{p}") for p in x["files"]}), real)
                    a = fn(f"{home}/{first}", disk, d); return json.loads(json.dumps(a).replace(real or "\0", "<the full path>").replace(home + "/", "").replace(d + "/", ""))
            run.peak = 0; t = time.time()
            try: a = answer(designs.probe(x)); took = time.time() - t; peak = run.peak; word, text = judge(slug, a, answer)
            except Hangs as e: word, text, took, peak = ("abort" if name.endswith("check") else "hangs"), str(e), run.limit, run.peak
            except Crashes as e: word, text, took, peak = "crashes", str(e), time.time() - t, run.peak
            if x["full"]:
                b = answer(designs.probe(x), True); assert "refused" in b or b.get("check"), f"{slug}: {name} reads it as stored, so something else leads to the parent"
                text = (text + "; " if word != "reads-as-valid" else "every range as the listing says, the path replaced by the real one; ") + "as stored: refuses"
            done.append({"id": slug, "reader": name, "version": VERSION[name], "role": "checker" if name.endswith("check") else "reader", "result": word, "shows": text[:400], "seconds": round(took, 2), "memory_mb": peak}); print(slug, name, word, text[:220], flush=True)
        open(f"{work}/readers/{slug}.jsonl", "w").writelines(json.dumps(r) + "\n" for r in done)


if __name__ == "__main__": main(sys.argv[1], sys.argv[2:])
