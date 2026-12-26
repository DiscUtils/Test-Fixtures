#!/usr/bin/env python3
"""Run build routes of the FAT catalog and compare the bytes they leave with what the records say.

Runs as root inside the build VM (loop mounts, tmpfs); try-builds.sh boots it. One JSON object per line in the job file:
  {"id": "FAT-ATTR-001", "route": 0, "variant": "12",      which record, which build route (or break element), which variant
   "sh": "mkfs.fat --invariant -i 1234abcd -F 12 -C $IMG 1440\nmcopy -i $IMG hello ::HELLO.TXT",
   "checks": [{"at": "entry:/HELLO.TXT+11", "hex": "20", "what": "attr"}, {"at": "fat:0:3", "val": 4095, "what": "end of chain"}],
   "mount": "vfat ro",                                      type and options of the read-back mount; "" = do not mount
   "expect": {"mount": "ok", "dmesg": "", "list": ["HELLO.TXT"], "nolist": [], "fsck_a_exit": 0, "fsck_a_changed": false,
              "fsck_a": "", "fsck_after_exit": 0, "fsck_exit": 0, "fsck": ""}}   optional, each key too: fsck = `fsck.fat -n` on the image,
                                                            fsck_a = `-a` on a copy (images up to 1 GiB), fsck_after = `-n` on that copy
  {"id": ..., "route": ..., "skip": "why this route cannot be run here"}
"write": "touch $M/NEW.TXT; mkdir $M/ND"   optional: commands run last, on a copy mounted writable (type and options of "mount"); the
result's "write" holds its exit code, output, kernel messages, and whether the volume went read-only.
"limit": 1200 gives a slow job more than the usual 180 seconds.

`sh` runs under `sh -eu` in an empty tmpfs folder with TZ=UTC and the pinned tools on PATH. It finds $IMG (the image to leave), $M (an
empty mount point), $D3017 (dosfstools 3.0.17's sbin) and the commands
  mnt [TYPE] [OPTIONS]   loop-mount $IMG on $M (vfat, rw)      umnt   unmount it
  used                   give $IMG a history through the Linux driver: files, folders, long names, a fragmented file, deletions, a rename
  base                   remember the volume as it is now: fsck.fat -n must be clean, and the careless reader's listing is kept
  put ADDR HEX           overwrite bytes                       putval fat:COPY:N VALUE   set a FAT entry (12, 16 or 32 bits)
ADDR (also "at" of a check), numbers in decimal or 0x:
  N                      byte offset in the image              fsinfo+OFF     in the sector BPB_FSInfo names
  bpb+OFF                in sector 0                           bkboot+OFF     in the sector BPB_BkBootSec names
  cluster:N+OFF          in data cluster N                     fat:COPY:N     entry N of a FAT copy (with "val" or putval)
  dir:/PATH:N+OFF        32-byte slot N of a directory, deleted and long-name slots counted; the root is dir:/:N
  entry:/PATH+OFF        the 8.3 entry of a path (matched by long name, or by short name; case ignored)
  slot:/PATH:K+OFF       the long-name slot with ordinal K of that entry
"careless" of a job that called `base`: what a reader that checks nothing lists and reads in the final image, only the differences to
the listing at `base`: ["-path kind size hash" gone, "+path kind size hash" new]; notes say loop, bad-cluster, past-end. It trusts the BPB, FAT
copy 0 and every entry. No difference means that a reader without the check does no harm by reading. A command of the reader's part
that does not end is reported in "hang".
Verdicts: made (sh ran, every check holds), not-made, no-checks (sh ran, nothing to compare), skipped. `expect` differences are listed
apart: they do not change the verdict. Output: one JSON line per job to OUT; stdout gets one count line. Exit 0 unless the runner breaks.
Usage: try-builds.py JOBS OUT | try-builds.py --careless IMG | try-builds.py --put IMG ADDR HEX | try-builds.py --putval IMG ADDR VALUE | try-builds.py --self-test
"""
import hashlib, json, os, re, shutil, struct, subprocess, sys, tempfile

TOOLS = "/opt/corpus/tools"
LIMIT = 180                      # seconds for one job's sh, and for each check and listing after it


class Fat:
    """Just enough of the layout to resolve an address; reads raw, trusts only the BPB."""

    def __init__(self, path, mode="rb"):
        self.f = open(path, mode)
        b = self.rd(0, 512)
        self.bps, self.spc, self.rsvd, self.nfat, self.rootent, self.ts16 = struct.unpack_from("<HBHBHH", b, 11)
        self.fatsz = struct.unpack_from("<H", b, 22)[0]
        ts32, fz32 = struct.unpack_from("<II", b, 32)
        self.is32 = self.fatsz == 0
        if self.is32:
            self.fatsz = fz32
        self.rootclus, self.info, self.bk = struct.unpack_from("<IHH", b, 44)
        self.layout_ok = bool(self.bps and self.spc)
        if self.layout_ok:
            self.root = (self.rsvd + self.nfat * self.fatsz) * self.bps
            self.data = self.root + -(-self.rootent * 32 // self.bps) * self.bps
            self.count = ((self.ts16 or ts32) * self.bps - self.data) // (self.spc * self.bps)
            # linux decides FAT32 by BPB_FATSz16 == 0, and 12 or 16 by the count
            self.bits = 32 if self.is32 else 12 if self.count <= 4084 else 16

    def rd(self, off, n):
        self.f.seek(off)
        return self.f.read(n)

    def fat_off(self, copy, n):
        return (self.rsvd + copy * self.fatsz) * self.bps + (n * 3 // 2 if self.bits == 12 else n * self.bits // 8)

    def fat_get(self, copy, n):
        off = self.fat_off(copy, n)
        if self.bits == 32:
            return struct.unpack("<I", self.rd(off, 4))[0]
        v = struct.unpack("<H", self.rd(off, 2))[0]
        return v if self.bits == 16 else (v >> 4 if n & 1 else v & 0xFFF)

    def fat_put(self, copy, n, v):
        off = self.fat_off(copy, n)
        if self.bits == 12:
            old = struct.unpack("<H", self.rd(off, 2))[0]
            v = (old & 0x000F) | (v << 4) if n & 1 else (old & 0xF000) | v
        self.f.seek(off)
        self.f.write(struct.pack("<I" if self.bits == 32 else "<H", v))

    def cluster(self, n):
        return self.data + (n - 2) * self.spc * self.bps

    def slots(self, clus):
        """Offsets of a directory's 32-byte slots; clus None is the FAT12/16 root."""
        if clus is None:
            yield from range(self.root, self.root + self.rootent * 32, 32)
            return
        seen, size, end = set(), self.spc * self.bps, {12: 0xFF8, 16: 0xFFF8, 32: 0xFFFFFF8}[self.bits]
        while 2 <= clus < end and clus not in seen:
            seen.add(clus)
            yield from range(self.cluster(clus), self.cluster(clus) + size, 32)
            clus = self.fat_get(0, clus) & 0x0FFFFFFF

    def top(self):
        return self.rootclus if self.is32 else None

    def find(self, clus, name):
        """(offset of the 8.3 entry, {ordinal: offset of its long-name slot})"""
        lfn = {}
        for off in self.slots(clus):
            e = self.rd(off, 32)
            if len(e) < 32 or e[0] == 0:
                break
            if e[0] == 0xE5:
                lfn = {}
                continue
            if e[11] & 0x3F == 0x0F:
                if e[0] & 0x40:
                    lfn = {}
                lfn[e[0] & 0x3F] = (off, e[1:11] + e[14:26] + e[28:32])
                continue
            raw = b"".join(lfn[k][1] for k in sorted(lfn))
            long = raw.decode("utf-16-le", "replace").split("\0")[0]
            base = bytes([0xE5]) + e[1:8] if e[0] == 5 else e[:8]
            short, ext = base.decode("latin-1").rstrip(), e[8:11].decode("latin-1").rstrip()
            short += "." + ext if ext else ""
            if name.lower() in (long.lower(), short.lower()):
                return off, {k: v[0] for k, v in lfn.items()}
            lfn = {}
        raise LookupError(f"no entry {name!r}")

    def walk(self, path):
        clus, res = self.top(), None
        for part in [p for p in path.split("/") if p]:
            res = self.find(clus, part)
            e = self.rd(res[0], 32)
            clus = struct.unpack_from("<H", e, 26)[0] | (struct.unpack_from("<H", e, 20)[0] << 16 if self.is32 else 0)
        return clus, res

    def addr(self, a):
        m = re.fullmatch(r"(.*?)(?:\+(0x[0-9a-fA-F]+|\d+))?", a, re.S)
        head, plus = m.group(1), int(m.group(2) or "0", 0)
        if re.fullmatch(r"0x[0-9a-fA-F]+|\d+", head):
            return int(head, 0) + plus
        if head == "bpb":
            return plus
        if not self.layout_ok:
            raise LookupError("BPB holds no usable layout; give a byte offset")
        if head in ("fsinfo", "bkboot"):
            return (self.info if head == "fsinfo" else self.bk) * self.bps + plus
        kind, rest = head.split(":", 1)
        if kind == "cluster":
            return self.cluster(int(rest, 0)) + plus
        if kind == "entry":
            return self.walk(rest)[1][0] + plus
        path, k = rest.rsplit(":", 1)
        if kind == "slot":
            return self.walk(path)[1][1][int(k, 0)] + plus
        if kind == "dir":
            for i, off in enumerate(self.slots(self.walk(path)[0])):
                if i == int(k, 0):
                    return off + plus
            raise LookupError(f"directory {path} has no slot {k}")
        raise LookupError(f"unknown address {a!r}")


def careless(path, most=4096):
    """{path: "kind size hash"} as a reader sees it that follows every pointer and tests nothing; it stops only to end at all."""
    out, v = {}, Fat(path)
    end = os.path.getsize(path)

    def chain(c, need):
        """The clusters of a chain, and why it stopped; need None reads to the end mark."""
        got, seen = [], set()
        while (need is None or len(got) < need) and len(got) < most:
            if c >= {12: 0xFF8, 16: 0xFFF8, 32: 0xFFFFFF8}[v.bits]:
                return got, "" if need is None else "chain-short"
            if c in seen:
                return got, "loop"
            if v.cluster(c) < 0 or v.cluster(c) + v.spc * v.bps > end:
                return got, "past-end"
            seen.add(c)
            got.append(c)
            c = v.fat_get(0, c) & 0x0FFFFFFF
        return got, ""

    def folder(clus, at, depth):
        why = ""
        if clus is None:
            data = v.rd(v.root, v.rootent * 32)
        else:
            cs, why = chain(clus, None)
            data = b"".join(v.rd(v.cluster(c), v.spc * v.bps) for c in cs)
        if why:
            out[at + "/"] = "folder " + why
        lfn = {}
        for i in range(0, len(data) - 31, 32):
            e = data[i:i + 32]
            if e[0] == 0:
                break
            if e[0] == 0xE5:
                lfn = {}
                continue
            if e[11] == 0x0F:
                lfn[e[0] & 0x3F] = e[1:11] + e[14:26] + e[28:32]
                continue
            short = e[:8].decode("latin-1").rstrip() + ("." + e[8:11].decode("latin-1").rstrip() if e[8:11].strip() else "")
            name = b"".join(lfn[k] for k in sorted(lfn)).decode("utf-16-le", "replace").split("\0")[0] or short
            lfn = {}
            if short in (".", ".."):
                continue
            c = struct.unpack_from("<H", e, 26)[0] | (struct.unpack_from("<H", e, 20)[0] << 16 if v.is32 else 0)
            size, full = struct.unpack_from("<I", e, 28)[0], at + "/" + name
            while full in out:
                full += "~again"
            if e[11] & 8:
                out[full] = f"label {short}"
            elif e[11] & 16:
                out[full] = f"dir {c}"
                if depth < 6 and len(out) < most:
                    folder(c, full, depth + 1)
            else:
                cs, why = chain(c, -(-size // (v.spc * v.bps))) if size else ([], "")
                h = hashlib.sha256()
                left = size
                for k in cs:
                    b = v.rd(v.cluster(k), v.spc * v.bps)[:left]
                    left -= len(b)
                    h.update(b)
                out[full] = f"file {size} {h.hexdigest()[:12]} {why}".rstrip()

    try:
        folder(v.top(), "", 0)
    except Exception as e:                       # what an unchecked value does to such a reader
        out["!"] = f"{type(e).__name__}: {e}"
    v.f.close()
    return out


def fat_addr(a):
    m = re.fullmatch(r"fat:(\d+):(0x[0-9a-fA-F]+|\d+)", a)
    return (int(m.group(1)), int(m.group(2), 0)) if m else None


def run(cmd, **kw):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, errors="replace", **kw)


def check(img, c):
    try:
        v, fa = Fat(img), fat_addr(c["at"])
        try:
            if fa:
                got = v.fat_get(*fa)
                return (got == c["val"]), hex(got)
            want = bytes.fromhex(c["hex"])
            got = v.rd(v.addr(c["at"]), len(want))
            return got == want, got.hex(" ")
        finally:
            v.f.close()
    except Exception as e:                       # an address that does not resolve is a failed check, with its reason
        return False, f"{type(e).__name__}: {e}"


def script(job):
    me = os.path.abspath(__file__)
    return f"""set -eu
mnt() {{ mount -t "${{1:-vfat}}" -o "loop,${{2:-rw}}" "$IMG" "$M"; }}
umnt() {{ umount "$M"; }}
used() {{
  mnt; mkdir "$M/HIST" "$M/HIST/Long folder name" "$M/GONE"
  python3 - "$M" <<'PY'
import os, sys
m = sys.argv[1]; bs = os.statvfs(m).f_bsize
def add(n, c, k):
    with open(m + n, "ab") as f:
        f.write((c * 7).encode() * (k * bs // 7) + b"end"); f.flush(); os.fsync(f.fileno())
for r in range(3):                               # turns: both files end up in pieces
    add("/HIST/frag one.bin", "a%d" % r, 1); add("/HIST/OTHER.BIN", "b%d" % r, 1)
for i in range(6): add("/GONE/F%d.TXT" % i, "g%d" % i, 0)
add("/HIST/Long folder name/A file with a long name.txt", "long", 1)
for i in range(6): os.unlink(m + "/GONE/F%d.TXT" % i)
os.rmdir(m + "/GONE"); os.rename(m + "/HIST/OTHER.BIN", m + "/HIST/Renamed other.bin")
PY
  umnt
}}
base() {{ fsck.fat -n "$IMG" >base.txt || {{ echo "base is not clean"; cat base.txt; return 1; }}; python3 {me} --careless "$IMG" >base.json; }}
put() {{ python3 {me} --put "$IMG" "$1" "$2"; }}
putval() {{ python3 {me} --putval "$IMG" "$1" "$2"; }}
""" + job["sh"] + "\n"


def one(job, root):
    out = {k: job[k] for k in ("id", "route", "variant") if k in job}
    if "skip" in job:
        return out | {"verdict": "skipped", "why": job["skip"]}
    d = tempfile.mkdtemp(dir=root)
    img, m = d + "/img", d + "/m"
    os.mkdir(m)
    env = {"PATH": f"{TOOLS}/dosfstools-4.2/sbin:{TOOLS}/mtools-4.0.50/bin:/usr/sbin:/usr/bin:/sbin:/bin", "IMG": img, "M": m, "TZ": "UTC",
           "D3017": f"{TOOLS}/dosfstools-3.0.17/sbin", "HOME": d, "MTOOLSRC": "/dev/null", "LC_ALL": "C.UTF-8"}
    run(["dmesg", "-C"])
    try:
        try:
            r = run(["sh", "-c", script(job)], cwd=d, env=env, stdin=subprocess.DEVNULL, timeout=job.get("limit", LIMIT))
            rc, text = r.returncode, r.stdout
        except subprocess.TimeoutExpired:
            rc, text = -1, f"no end after {job.get('limit', LIMIT)} s"
        while run(["umount", m]).returncode == 0:
            pass
        out |= {"exit": rc, "output": text[-1500:]}
        fails = []
        if rc == 0 and not os.path.exists(img):
            rc, out["output"] = 1, "no image left"
        if rc == 0:
            for c in job.get("checks", []):
                ok, got = check(img, c)
                if not ok:
                    fails.append({"at": c["at"], "want": c.get("hex", c.get("val")), "got": got, "what": c.get("what", "")})
        out["failed_checks"] = fails
        out["verdict"] = "not-made" if rc or fails else "made" if job.get("checks") else "no-checks"
        if rc == 0:
            if os.path.exists(d + "/base.json"):
                try:
                    was, now = json.load(open(d + "/base.json")), careless(img)
                    out["careless"] = ([f"-{k} {w}" for k, w in was.items() if now.get(k) != w] + [f"+{k} {w}" for k, w in now.items() if was.get(k) != w])[:40]
                except Exception as e:
                    out["careless"] = [f"!{type(e).__name__}: {e}"]
            try:
                observe(job, out, img, m, env)
            except subprocess.TimeoutExpired as e:
                out["hang"] = " ".join(map(str, e.cmd))[:200]
                out["dmesg"] = run(["dmesg", "-t"]).stdout[-1200:]
            if "write" in job and "hang" not in out:
                written(job, out, img, m, env)
        elif (msg := run(["dmesg", "-t"]).stdout.strip()):
            out["dmesg_build"] = msg[-800:]
    finally:
        while run(["umount", m]).returncode == 0:
            pass
        shutil.rmtree(d, ignore_errors=True)
    return out


def written(job, out, img, m, env):
    run(["cp", "--sparse=always", img, img + ".w"])
    how = (job.get("mount") or "vfat").split(None, 1)
    opts = ",".join(o for o in (how[1] if len(how) > 1 else "").split(",") if o and o != "ro")
    run(["dmesg", "-C"])
    w = out["write"] = {}
    if run(["mount", "-t", how[0], "-o", "loop,rw" + ("," + opts if opts else ""), img + ".w", m]).returncode:
        w["mount"] = "refused"
    else:
        try:
            r = run(["sh", "-c", job["write"]], cwd=os.path.dirname(img), env=env, timeout=job.get("limit", LIMIT))
            w["exit"], w["output"] = r.returncode, r.stdout[-600:]
        except subprocess.TimeoutExpired:
            w["hang"] = True
        run(["sync", "-f", m])
        w["read_only"] = any(l.split()[1] == m and "ro" in l.split()[3].split(",") for l in open("/proc/mounts"))
        run(["umount", m])
        f = run(["fsck.fat", "-n", img + ".w"], env=env, timeout=job.get("limit", LIMIT))
        w["fsck_exit"], w["fsck"] = f.returncode, f.stdout[-600:]
    w["dmesg"] = "\n".join(x for x in run(["dmesg", "-t"]).stdout.splitlines() if "loop" not in x or "FAT" in x)[-800:]
    os.unlink(img + ".w")


def observe(job, out, img, m, env):
    want, diff = job.get("expect", {}), []
    f = run(["fsck.fat", "-n", img], env=env, timeout=job.get("limit", LIMIT))
    out["fsck_exit"], out["fsck"] = f.returncode, f.stdout[-1500:]
    if os.path.getsize(img) <= 1 << 30:              # the checker as rules.md defines it: -a on a copy, then -n
        run(["cp", "--sparse=always", img, img + ".a"])
        f = run(["fsck.fat", "-a", img + ".a"], env=env, timeout=job.get("limit", LIMIT))
        out["fsck_a_exit"], out["fsck_a"] = f.returncode, f.stdout[-1500:]
        out["fsck_a_changed"] = run(["cmp", "-s", img, img + ".a"]).returncode != 0
        f = run(["fsck.fat", "-n", img + ".a"], env=env, timeout=job.get("limit", LIMIT))
        out["fsck_after_exit"], out["fsck_after"] = f.returncode, f.stdout[-600:]
        os.unlink(img + ".a")
    how = job.get("mount", "vfat ro").split(None, 1)
    if how:
        opts = how[1] if len(how) > 1 else "ro"
        opts = opts if re.search(r"\bro\b", opts) else opts + ",ro"
        run(["dmesg", "-C"])
        r = run(["mount", "-t", how[0], "-o", "loop," + opts, img, m])
        out["mount"] = "ok" if r.returncode == 0 else "refused"
        if r.returncode == 0:
            # find reports a directory that cannot be read; the names it prints are what the reader shows
            out["list"] = [x for x in run(["find", m, "-mindepth", "1", "-printf", "%P\\t%y\\t%s\\n"], timeout=job.get("limit", LIMIT)).stdout.splitlines()][:60]
            r = run(["sh", "-c", f'find "{m}" -type f -size -4M | head -60 | while IFS= read -r x; do cat "$x" >/dev/null || echo "$x"; done'])
            out["read_errors"] = r.stdout[-600:]
            run(["umount", m])
        out["dmesg"] = "\n".join(x for x in run(["dmesg", "-t"]).stdout.splitlines() if "loop" not in x or "FAT" in x)[-1200:]
    names = [x.split("\t")[0] for x in out.get("list", [])]
    for k in ("mount", "fsck_exit", "fsck_a_exit", "fsck_a_changed", "fsck_after_exit"):
        if k in want and want[k] != out.get(k):
            diff.append(f"{k}: record {want[k]}, run {out.get(k)}")
    for k in ("dmesg", "fsck", "fsck_a"):
        if want.get(k) and want[k] not in out.get(k, ""):
            diff.append(f"{k}: record text not printed: {want[k]}")
    diff += [f"list: {n!r} missing" for n in want.get("list", []) if n not in names]
    diff += [f"list: {n!r} shown" for n in want.get("nolist", []) if n in names]
    if diff:
        out["differs"] = diff


def self_test():
    base = "mkfs.fat --invariant -i 1234abcd -F {} -C $IMG {}\necho hi >h; mcopy -i $IMG h '::Long file name.txt'\n"
    good = [{"at": "entry:/Long file name.txt+11", "hex": "20"}, {"at": "slot:/Long file name.txt:1+0", "hex": "01"},
            {"at": "dir:/:0+0", "hex": "42"}, {"at": "bpb+510", "hex": "55 aa"}, {"at": "entry:/LONGFI~1.TXT+28", "hex": "03000000"}]
    jobs, want = [], []
    for bits, kib in ((12, 1440), (16, 65536), (32, 262144)):
        c = 3 if bits == 32 else 2
        for n, (sh, cks, v) in enumerate([
                ("", good + [{"at": f"cluster:{c}+0", "hex": "68690a"}], "made"), ("", [{"at": "dir:/:0+0", "hex": "41"}], "not-made"),
                (f"putval fat:0:{c} 5\n", [{"at": f"fat:0:{c}", "val": 5}, {"at": f"fat:0:{c + 1}", "val": 0}], "made"),
                ("put 'entry:/Long file name.txt+11' 21\nmnt; echo x >$M/new; umnt\n", [{"at": "entry:/Long file name.txt+11", "hex": "21"}], "made"),
                ("used\nbase\nput 'entry:/Long file name.txt+26' 0500\n", [{"at": "entry:/LONGFI~1.TXT+26", "hex": "0500"}], "made"),
                ("used\nbase\n", good[:2], "made"),
                ("false\n", [], "not-made")]):
            jobs.append({"id": f"SELF-{bits}", "route": n, "sh": base.format(bits, kib) + sh, "checks": cks, "expect": {"mount": "ok"}})
            want.append((v, {4: True, 5: False}.get(n)))
            if n == 5:
                jobs[-1]["write"] = "echo x >$M/w.txt"
    bad = 0
    for j, (w, harm) in zip(jobs, want):
        r = one(j, "/run")
        if (r["verdict"] != w or r.get("differs") or r.get("hang") or harm is not None and bool(r.get("careless", "none")) != harm
                or "write" in j and (r["write"].get("exit"), r["write"].get("read_only"), r["write"].get("fsck_exit")) != (0, False, 0)):
            bad += 1
            print(json.dumps(r))
    print(f"self-test: {len(jobs)} job(s), {bad} wrong")
    return bad


def main(a):
    if a[:1] == ["--careless"]:
        print(json.dumps(careless(a[1])))
        return 0
    if a[:1] == ["--put"]:
        v = Fat(a[1], "r+b")
        v.f.seek(v.addr(a[2]))
        v.f.write(bytes.fromhex(a[3]))
        return 0
    if a[:1] == ["--putval"]:
        Fat(a[1], "r+b").fat_put(*fat_addr(a[2]), int(a[3], 0))
        return 0
    if a == ["--self-test"]:
        return 1 if self_test() else 0
    if len(a) != 2:
        sys.exit(__doc__)
    jobs = [json.loads(x) for x in open(a[0], encoding="utf-8") if x.strip()]
    count, differ = {}, 0
    with open(a[1], "w", encoding="utf-8") as o:
        for j in jobs:
            try:
                r = one(j, "/run")
            except Exception as e:
                r = {"id": j.get("id"), "route": j.get("route"), "verdict": "not-made", "output": f"runner: {type(e).__name__}: {e}"}
            count[r["verdict"]] = count.get(r["verdict"], 0) + 1
            differ += "differs" in r
            o.write(json.dumps(r, ensure_ascii=False) + "\n")
            o.flush()
    if sum(count.values()) != len(jobs):
        sys.exit("a job has no result")
    print(f"{len(jobs)} job(s): " + ", ".join(f"{v} {k}" for k, v in sorted(count.items())) + f"; {differ} with a reader or checker difference")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
