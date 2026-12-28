#!/usr/bin/env python3
"""Apply every break element of the live ISO 9660 rules to its base image and read the result.

Run in WSL as root:  python3 run-breaks.py REPO OUT [--only=SUBSTR,...] [--stage=build|read|report]
Needs /opt/corpus (vm-run.sh, kernel 7.3-btrfs, mkisofs, xorriso), /root/libarchive-3.8.12/bsdtar and the base
images under /root/iso9660-p2-{a,b,runs}/work. Writes OUT/img, OUT/res, OUT/report.txt, OUT/verify.txt
and OUT/results.tsv. Self-check: results.tsv rows == break elements in the catalog.
"""
import difflib, errno, glob, hashlib, json, mmap, os, re, shutil, stat, struct, subprocess, sys, time

BSDTAR = "/root/libarchive-3.8.12/bsdtar"
XORRISO = "/opt/corpus/tools/xorriso-1.5.8.pl02/bin/xorriso"
MKISOFS = "/opt/corpus/src/schilytools-2024-03-21/mkisofs/OBJ/x86_64-linux-gcc/mkisofs"
WORK = ["/root/iso9660-p2-a/work", "/root/iso9660-p2-b/work", "/root/iso9660-p2-runs/work"]


# ---------------------------------------------------------------- guest
def show(b):
    r = []
    for m in re.finditer(rb"(?s)(.)\1*", b):
        r.append((m.group(1), m.end() - m.start()))
        if len(r) > 8:
            return repr(b[:24])[1:] + "..#" + hashlib.sha256(b).hexdigest()[:8]
    return " ".join(f"{repr(c)[1:]}*{n}" if n > 3 else repr(c * n)[1:] for c, n in r)


def entry(q, r):
    try:
        s = os.lstat(q)
    except OSError as e:
        return None, f"{r} STAT {errno.errorcode.get(e.errno)}"
    x = f"{r} {stat.filemode(s.st_mode)} n{s.st_nlink} {s.st_uid}:{s.st_gid} s{s.st_size} m{time.strftime('%Y%m%d%H%M%S', time.gmtime(s.st_mtime_ns // 10**9)) if abs(s.st_mtime_ns) < 10**20 else s.st_mtime_ns}"
    try:
        if stat.S_ISLNK(s.st_mode):
            t = os.readlink(q)
            x += f" -> {t!r}({len(t)})"
        elif stat.S_ISREG(s.st_mode):
            with open(q, "rb", buffering=0) as f:
                b = f.read(1 << 20)
                while len(b) < min(s.st_size, 1 << 20):
                    c = f.read((1 << 20) - len(b))
                    if not c:
                        break
                    b += c
            x += f" read{len(b)} {show(b)}" if len(b) != 0 else " read0"
        elif stat.S_ISCHR(s.st_mode) or stat.S_ISBLK(s.st_mode):
            x += f" dev {os.major(s.st_rdev)}:{os.minor(s.st_rdev)}"
    except OSError as e:
        x += f" READ {errno.errorcode.get(e.errno)}"
    return s, x


def walk(mnt, expect):
    seen, n = set(), [0]

    def go(p, rel, anc, depth):
        names = []
        try:
            with os.scandir(p) as it:
                for e in it:
                    names.append(e.name)
                    if len(names) > 300:
                        break
        except OSError as e:
            print(f"{rel or b'/'} READDIR {errno.errorcode.get(e.errno)} after {len(names)}", flush=True)
        if len(names) > 24:
            print(f"{rel or b'/'} has {len(names)} entries distinct {len(set(names))}", flush=True)
        for i, nm in enumerate(names):
            r = rel + b"/" + nm
            q = os.path.join(p, nm)
            s, x = entry(q, r.decode("utf8", "backslashreplace"))
            dup = r in seen
            seen.add(r)
            n[0] += 1
            if len(names) <= 24 or i < 2 or i >= len(names) - 2 or " READ " in x or " STAT " in x:
                print(x + (" [dup]" if dup else ""), flush=True)
            if s and stat.S_ISDIR(s.st_mode):
                k = (s.st_dev, s.st_ino)
                if k in anc:
                    print(f"{r.decode('utf8', 'backslashreplace')} is its own ancestor (inode)", flush=True)
                elif depth < 12 and n[0] < 600:
                    go(q, r, anc | {k}, depth + 1)

    st = os.stat(mnt)
    print(f"/ {stat.filemode(st.st_mode)} n{st.st_nlink} {st.st_uid}:{st.st_gid}", flush=True)
    go(os.fsencode(mnt), b"", {(st.st_dev, st.st_ino)}, 0)
    for r in expect:
        if r not in seen:
            s, x = entry(os.fsencode(mnt) + r, r.decode("utf8", "backslashreplace"))
            if s and stat.S_ISDIR(s.st_mode):
                try:
                    x += f" lists {os.listdir(os.fsencode(mnt) + r)[:8]}"
                except OSError as e:
                    x += f" LIST {errno.errorcode.get(e.errno)}"
            print("LOOKUP " + x, flush=True)


def guest(out):
    for path, kind, major, minor in (("/dev/loop0", stat.S_IFBLK, 7, 0), ("/dev/kmsg", stat.S_IFCHR, 1, 11)):
        if not os.path.exists(path):
            os.mknod(path, 0o600 | kind, os.makedev(major, minor))
    jobs = json.load(open(out + "/jobs.json"))
    mnt = "/job/mnt"
    os.makedirs(mnt, exist_ok=True)
    k = os.open("/dev/kmsg", os.O_RDONLY | os.O_NONBLOCK)
    os.lseek(k, 0, os.SEEK_END)
    done = {}
    for j in jobs:
        res = {}
        for o in j["opts"]:
            body = []
            subprocess.run(["losetup", "-r", "/dev/loop0", j["img"]], check=True)
            p = subprocess.run(["timeout", "-k", "5", "30", "mount", "-t", "iso9660", "-o", "ro" + ("," + o if o else ""), "/dev/loop0", mnt], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if p.returncode:
                body.append(f"MOUNT FAILED rc={p.returncode}")
            else:
                exp = []
                if j["base"]:
                    for ln in done.get(j["base"], {}).get(o, []):
                        m = re.match(r"(/[^ ].*?) [-dlcbps][rwxsStT-]{9} ", ln)
                        if m and m.group(1) != "/":
                            exp.append(m.group(1))
                json.dump(exp, open("/job/expect.json", "w"))
                w = subprocess.run(["timeout", "-k", "5", "60", "python3", out + "/run-breaks.py", "--walk", mnt], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                body += w.stdout.decode("utf8", "backslashreplace").splitlines()
                if w.returncode:
                    body.append(f"WALK rc={w.returncode}" + (" TIMEOUT" if w.returncode in (124, 137) else ""))
                subprocess.run(["umount", "-l", mnt])
            subprocess.run(["losetup", "-d", "/dev/loop0"])
            msgs = []
            while True:
                try:
                    m = os.read(k, 8192).decode("utf8", "replace").split(";", 1)[-1].split("\n")[0]
                except OSError:
                    break
                if "loop0: detected" not in m and m not in msgs:
                    msgs.append(m)
            body += ["KERNEL " + m for m in msgs[:5]]
            res[o] = body
        done[j["name"]] = res
        json.dump(res, open(f"/job/{j['name']}.json", "w"))
        print(j["name"], flush=True)


# ---------------------------------------------------------------- build
def make_iso(isoparse):
    le32 = isoparse.le32

    class Iso(isoparse.Iso):
        def __init__(self, path):
            with open(path, "rb") as h:
                self.b = mmap.mmap(h.fileno(), 0, access=mmap.ACCESS_COPY)
            self.vds, n = [], 16
            while self.b[n * 2048 + 1:n * 2048 + 6] == b"CD001":
                self.vds.append(n)
                if self.b[n * 2048] == 255:
                    break
                n += 1
            self.pvd = next(n for n in self.vds if self.b[n * 2048] == 1) * 2048
            self.bs = struct.unpack_from("<H", self.b, self.pvd + 128)[0]
            self.skip = 0
            self.recs = self.walk(self.pvd)
            self._j = None

        def joliet(self):
            if self._j is None:
                vd = self.vd(2)
                root = self.rec(vd + 156)
                self._j, todo = {}, [("", root.ext, root.size)]
                while todo:
                    pp, ext, size = todo.pop(0)
                    for i, r in enumerate(self.dir(ext, size)):
                        name = [".", ".."][i] if i < 2 else r.id.decode("utf-16-be", "surrogatepass")
                        path = pp + "/" + name
                        self._j.setdefault(path, r)
                        self._j.setdefault(re.sub(r";1$", "", path), r)
                        if r.flags & 2 and i >= 2:
                            todo.append((path, r.ext, r.size))
            return self._j

        def frec(self, path, tree):
            if tree == "joliet":
                return self.joliet()[path]
            return self.find(path)

        def cat(self):
            return le32(self.b, 17 * 2048 + 0x47) * 2048

        def place(self, s):
            b = self.b
            if s == "system area":
                return 0
            if s == "primary descriptor":
                return self.pvd
            if s == "enhanced descriptor":
                return self.vd(2, 2)
            if s == "first supplementary descriptor":
                return self.vd(2)
            if s == "boot record descriptor":
                return 17 * 2048
            m = re.match(r"volume descriptor (\d+)$", s)
            if m:
                return (16 + int(m.group(1))) * 2048
            if s == "volume descriptor set terminator":
                return self.vd(255)
            m = re.match(r"primary descriptor of the session starting at block (\d+)", s)
            if m:
                return (int(m.group(1)) + 16) * 2048
            m = re.match(r"root directory record of the (.*)", s)
            if m:
                return self.place(m.group(1)) + 156
            m = re.match(r"(?:path table record identifier of )?path table record (\d+) of the path table \((little|big)-endian\)", s)
            t = m or re.match(r"path table \((optional )?(little|big)-endian\)", s)
            if t:
                if m:
                    opt, end = None, m.group(2)
                else:
                    opt, end = t.group(1), t.group(2)
                off = (140 if end == "little" else 148) + (4 if opt else 0)
                p = struct.unpack_from("<I" if end == "little" else ">I", b, self.pvd + off)[0] * self.bs
                if m:
                    for _ in range(int(m.group(1)) - 1):
                        p += 8 + b[p] + (b[p] & 1)
                    if s.startswith("path table record identifier"):
                        p += 8
                return p
            if s.startswith("boot catalog validation"):
                return self.cat()
            if s == "boot catalog default entry":
                return self.cat() + 32
            if s == "boot catalog section header of section 1":
                return self.cat() + 64
            if s == "boot catalog section entry 1 of section 1":
                return self.cat() + 96
            if s == "boot catalog entry extension":
                return next(self.cat() + o for o in range(64, 2048, 32) if b[self.cat() + o] == 0x44)
            if s == "boot image of catalog entry 1":
                return le32(b, self.cat() + 40) * 2048
            tree = "joliet" if ("joliet" in s) else None
            m = re.search(r"of path (.*?)(?: in (?:the )?(?:tree )?(?:plain|rock-ridge|joliet)(?: tree)?)?$", s)
            path = m.group(1)
            n = re.search(r"\(?occurrence (\d+)", s)
            n = int(n.group(1)) if n else 1
            if s.startswith("extent of path /") and path == "/":
                vd = self.vd(2) if tree else self.pvd
                return le32(b, vd + 158) * self.bs
            m = re.match(r"section (\d+) of path", s)
            if m:
                first = self.find(path)
                return [r for r in self.recs if r.plain == first.plain][int(m.group(1)) - 1].o
            m = re.match(r"SL component (\d+) of SL occurrence (\d+)", s)
            if m:
                p = self.ent(self.frec(path, tree), "SL", int(m.group(2)))[1] + 5
                for _ in range(int(m.group(1)) - 1):
                    p += 2 + b[p + 1]
                return p
            r = self.frec(path, tree)
            m = re.match(r"system use entry (\w\w)", s)
            if m:
                return self.ent(r, m.group(1), n)[1]
            if s.startswith("directory record identifier"):
                return r.o + 33
            if s.startswith("recording date"):
                return r.o + 18
            if s.startswith("system use area"):
                return r.su
            if s.startswith("directory record"):
                return r.o
            if s.startswith("extent of"):
                return (r.ext + r.xar) * self.bs
            if s.startswith("zisofs file header"):
                return (r.ext + r.xar) * self.bs
            if s.startswith("zisofs block pointers"):
                o = (r.ext + r.xar) * self.bs
                return o + b[o + 12] * 4
            if s.startswith("continuation area"):
                c = [e for e in r.sue if e[0] == "CE"][int(s.split()[2]) - 1][1]
                return le32(b, c + 4) * self.bs + le32(b, c + 12)
            raise KeyError(s)

    return Iso


def value(isoparse, iso, e):
    v, size = e["value"].strip(), e["size"]
    u = iso.b
    m = re.match(r"copy: the (\d+) bytes of sector (\d+)", v)
    if m:
        o = int(m.group(2)) * 2048
        return bytes(u[o:o + int(m.group(1))])
    v = re.sub(r" of the base$", "", v) if v.startswith("copy:") else v
    m = re.match(r"copy: the (\d+) bytes at offset (\d+) of (?:the )?(.*?)(?: \([^()]*\))?$", v)
    if m:
        s = m.group(3)
        if s.startswith("sector "):
            o = int(s.split()[1]) * 2048
        else:
            o = iso.place(s)
        o += int(m.group(2))
        return bytes(u[o:o + int(m.group(1))])
    if v.startswith("the 16 bytes at offset 446"):
        o = iso.place(e["structure"]) + 446
        return bytes(u[o:o + 16])
    if v.startswith("the le32 at offset 71"):
        return bytes(u[17 * 2048 + 71:17 * 2048 + 75])
    if v == "le16 (stored checksum word + 1)":
        o = iso.place(e["structure"]) + e["offset"]
        return struct.pack("<H", (struct.unpack_from("<H", u, o)[0] + 1) & 0xFFFF)
    if v == "le32 (image size in 2048-byte sectors - 1)":
        return struct.pack("<I", len(u) // 2048 - 1)
    if v in ("00 fill", "fill 00"):
        return bytes(size)
    m = re.match(r"([0-9a-fA-F]+), then 00 fill$", v)
    if m:
        return bytes.fromhex(m.group(1)).ljust(size, b"\0")
    v = re.sub(r" \([0-9a-f]+ hex\)$", "", v)
    if re.fullmatch(r"(?:hex )?[0-9a-fA-F ]+", v):
        h = re.sub(r"^hex |\s", "", v)
        if len(h) == 2 * size:
            return bytes.fromhex(h)
    return isoparse.value(v, size)


def fresh(iid, el, d, repo):
    t = d + "/tree"
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(t)
    env = dict(os.environ, TZ="UTC0", LC_ALL="C")
    if iid.endswith("ISO9660-INV-PATHTABLE-006"):
        os.mkdir(t + "/AAA")
        os.mkdir(t + "/BBB")
        cmd = [MKISOFS, "-quiet"]
    elif iid.endswith("ISO9660-INV-ZISOFS-001"):
        case = next(json.loads(l) for l in open(repo + "/catalog/iso9660/cases.jsonl", encoding="utf8") if '"id": "ISO9660-ZISOFS-001"' in l or '"id":"ISO9660-ZISOFS-001"' in l)
        how = case["build"][1]["how"]
        open(d + "/mkz.py", "w").write(how.split("<<'EOF'\n", 1)[1].split("\nEOF\n", 1)[0] + "\n")
        open(d + "/small.src", "wb").write(b"".join(b"line %08d\n" % i for i in range(1000))[:10000])
        subprocess.run(["python3", d + "/mkz.py", d + "/small.src", t + "/small.txt"], check=True)
        cmd = [MKISOFS, "-quiet", "-R", "-z"]
    else:  # ISO9660-TREE-001 invariant: a tree of its own
        open(t + "/lower_case_long_name.txt", "w").write("long\n")
        os.mkdir(t + "/sub")
        open(t + "/sub/inner.txt", "w").write("inner\n")
        cmd = [MKISOFS, "-quiet", "-J"]
    subprocess.run(cmd + ["-o", d + "/base.iso", t], check=True, env=env, stderr=subprocess.DEVNULL)
    return d + "/base.iso"


def base_path(iid, b):
    case = b["base"]
    k = "1" if re.search(r"route 2 of the case|mkisofs route of the base case|the base's mkisofs route", b["how"]) else "0"
    if iid.endswith("ISO9660-INV-NAME-003"):  # "LEN_DR stays 44": a record without system use, the mkisofs route
        k = "1"
    if case == "ISO9660-ELTORITO-008":
        k = "0.1474560"
    for w in WORK:
        p = f"{w}/{case}.{k}.iso"
        if os.path.exists(p):
            return p
    raise FileNotFoundError(f"{case}.{k}")


def elements(repo):
    for l in open(repo + "/catalog/iso9660/invariants.jsonl", encoding="utf8"):
        x = json.loads(l)
        if x.get("status") == "retired" or not x.get("break"):
            continue
        br = x["break"] if isinstance(x["break"], list) else [x["break"]]
        for i, b in enumerate(br):
            yield x, i, b


def opts(iid):
    o = ["", "norock", "norock,nojoliet"]
    if "ISO9660-INV-BLOCK-001" in iid:
        o.append("block=512")
    if "ISO9660-INV-FILE-004" in iid or "ISO9660-INV-FLAGS-002" in iid:
        o += ["hide", "showassoc"]
    if "ISO9660-INV-SESSION-001" in iid:
        o += ["sbsector=1000", "sbsector=1000,norock,nojoliet"]
    if "ISO9660-INV-SESSION-002" in iid:
        o += ["sbsector=32"]
    return o


def build(repo, out, only):
    sys.path.insert(0, repo + "/.claude/skills/corpus-iso9660/scripts")
    import isoparse
    Iso = make_iso(isoparse)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out + "/img")
    jobs, verify, info, bases = [], [], {}, {}
    for x, i, b in elements(repo):
        iid = x["id"]
        short = iid
        if only and not any(s in short for s in only):
            continue
        name = f"{short}.{i}"
        inf = info[name] = {"id": iid, "el": i, "base": b["base"], "edit": "no-edit", "note": ""}
        try:
            src = fresh(iid, i, f"{out}/fresh/{name}", repo) if b["base"] == "fresh image" or iid.endswith("ISO9660-INV-TREE-001") else base_path(iid, b)
            inf["basefile"] = src.replace("/root/", "")
            bname = "base_" + (name if b["base"] == "fresh image" else os.path.basename(src)[:-4])
            if bname not in bases:
                bases[bname] = f"{out}/img/{bname}.iso"
                subprocess.run(["cp", "--sparse=always", src, bases[bname]], check=True)
                jobs.append({"name": bname, "img": bases[bname], "base": None, "opts": set()})
            next(j for j in jobs if j["name"] == bname)["opts"].update(opts(iid))
            inf["bname"] = bname
            iso = Iso(src)
            writes, same = [], []
            verify.append(f"== {name} base={inf['basefile']}")
            for n, e in enumerate(b["edits"]):
                v = value(isoparse, iso, e)
                if len(v) != e["size"]:
                    raise ValueError(f"edit {n}: {len(v)} bytes for size {e['size']}")
                o = iso.place(e["structure"]) + e["offset"]
                old = bytes(iso.b[o:o + len(v)])
                if old == v:
                    same.append(n)
                writes.append((o, v))
                verify.append(f"  e{n} @{o} (s{o // 2048}+{o % 2048}) {e['field'][:50]} old={old[:24].hex()} new={v[:24].hex()}{' SAME' if old == v else ''}")
            if b["checksum"] == "recompute":
                c = iso.cat()
                v = bytearray(iso.b[c:c + 32])
                for o, d in writes:
                    if c <= o < c + 32:
                        v[o - c:o - c + len(d)] = d
                v[28:30] = b"\0\0"
                v[28:30] = struct.pack("<H", -sum(struct.unpack("<16H", bytes(v))) & 0xFFFF)
                writes.append((c + 28, bytes(v[28:30])))
                verify.append(f"  checksum -> {bytes(v[28:30]).hex()}")
            dst = f"{out}/img/{name}.iso"
            subprocess.run(["cp", "--sparse=always", src, dst], check=True)
            with open(dst, "r+b") as h:
                for o, v in writes:
                    h.seek(o)
                    h.write(v)
            inf["edit"] = "same-value" if same else "ok"
            if same:
                inf["note"] = f"edits unchanged: {same} of {len(b['edits'])}"
            jobs.append({"name": name, "img": dst, "base": bname, "opts": opts(iid)})
        except Exception as e:
            inf["note"] = f"{type(e).__name__}: {e}"[:300]
            verify.append(f"== {name} NO-EDIT {inf['note']}")
    for j in jobs:
        j["opts"] = sorted(j["opts"])
    jobs.sort(key=lambda j: j["base"] is not None)
    json.dump(jobs, open(out + "/jobs.json", "w"))
    json.dump(info, open(out + "/info.json", "w"))
    open(out + "/verify.txt", "w").write("\n".join(verify) + "\n")
    print(f"elements={len(info)} built={sum(j['base'] is not None for j in jobs)} bases={len(bases)}")


# ---------------------------------------------------------------- read
def run(cmd, timeout):
    env = dict(os.environ, TZ="UTC0", LC_ALL="C.UTF-8")
    try:
        q = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, env=env, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        return (e.stdout or b"")[:4000].decode("utf8", "backslashreplace"), "", "TIMEOUT"
    return q.stdout.decode("utf8", "backslashreplace"), q.stderr.decode("utf8", "backslashreplace"), q.returncode


def readers(img, iid):
    so, se, rc = run([BSDTAR, "-cf", "-", "--format=mtree", "--options=mtree:all,mtree:!cksum,mtree:!md5,mtree:!rmd160,mtree:!sha1,mtree:!sha384,mtree:!sha512", "@" + img], 120)
    la = []
    for ln in so.splitlines()[:80]:
        if not ln or ln.startswith("#"):
            continue
        ln = re.sub(r" (gname|uname|flags|inode|resdevice|nlink_)=\S+", "", ln)
        la.append(re.sub(r"sha256(?:digest)?=([0-9a-f]{8})[0-9a-f]+", r"#\1", ln)[:300])
    la.append(f"exit {rc} {se.strip()[:200]}")
    cmd = [XORRISO, "-no_rc", "-report_about", "NOTE", "-indev", img]
    if "ELTORITO" in iid:
        cmd += ["-report_el_torito", "plain"]
    so, se, rc = run(cmd + ["-find", "/", "-exec", "lsdl", "--"], 60)
    xo = [ln[:250] for ln in so.splitlines()[:80]]
    msg = [ln[:200] for ln in se.splitlines() if re.search(r"WARNING|SORRY|FAILURE|FATAL|HINT|MISHAP|libisofs|libburn : [A-Z]", ln) and "drive" not in ln.lower()]
    xo += list(dict.fromkeys(msg))[:6] + [f"exit {rc}"]
    return la, xo


def read(out):
    shutil.copy(os.path.abspath(__file__), out + "/run-breaks.py")
    p = subprocess.run(["/opt/corpus/vm/vm-run.sh", "--kernel", "7.3-btrfs", "--mem", "4G", "--keep-job", out + "/job", "--", "python3", out + "/run-breaks.py", "--guest", out], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    open(out + "/vm.log", "wb").write(p.stdout)
    jobs = json.load(open(out + "/jobs.json"))
    done = sum(os.path.exists(f"{out}/job/{j['name']}.json") for j in jobs)
    os.makedirs(out + "/res", exist_ok=True)
    info = json.load(open(out + "/info.json"))
    for j in jobs:
        iid = info[j["name"]]["id"] if j["name"] in info else " ".join(i["id"] for i in info.values() if i.get("bname") == j["name"])
        la, xo = readers(j["img"], iid)
        json.dump({"la": la, "xo": xo}, open(f"{out}/res/{j['name']}.json", "w"))
    print(f"vm rc={p.returncode} linux={done}/{len(jobs)}")


# ---------------------------------------------------------------- report
def norm(lines):
    return [re.sub(r"/root/iso9660-breaks\S*?\.iso", "IMG", l) for l in lines
            if not re.match(r"(xorriso \d|libisofs|Drive|Media |Boot record|Boot catalog  )", l) or "Boot record" in l]


def delta(a, b, cap=14, width=230):
    a, b = norm(a), norm(b)
    if a == b:
        return []
    d = [l for l in difflib.unified_diff(a, b, n=0, lineterm="") if not l.startswith(("---", "+++", "@@"))]
    if len(d) > cap:
        d = d[:cap - 3] + [f"... {len(d) - cap} more"] + d[-3:]
    return [l[:width] for l in d]


def report(out):
    info = json.load(open(out + "/info.json"))
    rep, rows = [], []

    def load(p):
        return json.load(open(p)) if os.path.exists(p) else None
    shown = set()
    for name, inf in info.items():
        cols = ["-", "-", "-"]
        if inf["edit"] != "no-edit":
            li, bl = load(f"{out}/job/{name}.json"), load(f"{out}/job/{inf['bname']}.json")
            r, br = load(f"{out}/res/{name}.json"), load(f"{out}/res/{inf['bname']}.json")
            if inf["bname"] not in shown:
                shown.add(inf["bname"])
                rep.append(f"######## {inf['bname']}")
                rep += ["  L " + l[:200] for l in (bl or {}).get("", [])[:14]]
                rep += ["  A " + l[:160] for l in br["la"][:8]] + ["  X " + br["xo"][-1]]
            rep.append(f"=== {name} {inf['edit']} {inf['note']} [{inf['bname'][5:]}]")
            if li is None:
                cols[0] = "no result (VM)"
                rep.append("  LINUX no result")
            else:
                groups = {}
                for o in sorted(li):
                    d = delta(bl.get(o, []), li[o])
                    groups.setdefault(tuple(d), []).append(o or "default")
                parts = []
                for d, os_ in groups.items():
                    rep.append(f"  [L {'|'.join(os_)}]" + ("" if d else " = base"))
                    rep += ["    " + l for l in d]
                    parts.append(f"{'|'.join(os_)}: " + ("as base" if not d else " ;; ".join(d[:4])))
                cols[0] = " || ".join(parts)
            for k, key, tag in ((1, "la", "A"), (2, "xo", "X")):
                d = delta(br[key], r[key], 10)
                rep.append(f"  [{tag}]" + ("" if d else " = base"))
                rep += ["    " + l for l in d]
                cols[k] = "as base" if not d else " ;; ".join(d[:4])
        else:
            rep.append(f"=== {name} NO-EDIT {inf['note']}")
        rows.append([inf["id"], str(inf["el"]), inf.get("basefile", inf["base"]), inf["edit"]] + cols)
    open(out + "/report.txt", "w").write("\n".join(rep) + "\n")
    with open(out + "/results.tsv", "w", encoding="utf8") as h:
        h.write("id\telement\tbase\tedit\tlinux\tlibarchive\txorriso\n")
        for r in rows:
            h.write("\t".join(re.sub(r"[\t\r\n]", " ", c)[:600] for c in r) + "\n")
    print(f"rows={len(rows)} report_bytes={os.path.getsize(out + '/report.txt')}")


def main():
    a = sys.argv[1:]
    if a[0] == "--walk":
        return walk(a[1], [s.encode("utf8", "surrogateescape") for s in json.load(open("/job/expect.json"))])
    if a[0] == "--guest":
        return guest(a[1])
    repo, out = a[0], a[1]
    opt = dict(x.lstrip("-").split("=", 1) for x in a[2:])
    only = opt["only"].split(",") if "only" in opt else None
    stage = opt.get("stage", "all")
    if stage in ("all", "build"):
        build(repo, out, only)
    if stage in ("all", "read"):
        read(out)
    if stage in ("all", "report"):
        report(out)
        n = sum(1 for _ in elements(repo))
        if not only:
            assert n == len(json.load(open(out + "/info.json"))), "row count differs from the catalog"


if __name__ == "__main__":
    main()
