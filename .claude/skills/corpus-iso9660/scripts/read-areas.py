#!/usr/bin/env python3
"""Read every image of run/areas-a and run/areas-b with Linux (build VM), libarchive and xorriso.

Run in WSL as root:  python3 read-areas.py REPO [OUT=/root/iso9660-read-areas] [--only PREFIX,...]
Needs /opt/corpus (vm-run.sh, kernel 7.3-btrfs, xorriso) and /root/libarchive-3.8.12/bsdtar.
Sparse-copies the images to OUT/img, boots one VM, writes OUT/txt/<image>.txt (all three readers) and
OUT/report.txt (the same, identical outputs of one case collapsed). Removes OUT/img and OUT/x at the end.
Self-check: the number of VM results and of reports must equal the number of images.
"""
import errno, glob, hashlib, json, os, random, re, shutil, stat, subprocess, sys, time

BSDTAR = "/root/libarchive-3.8.12/bsdtar"
XORRISO = "/opt/corpus/tools/xorriso-1.5.8.pl02/bin/xorriso"
OPTS = ["", "norock", "nojoliet", "norock,nojoliet", "map=off", "norock,nojoliet,map=off"]
CHUNK = 4 << 20
_T = {}


def T(n):
    return b"".join(b"line %08d\n" % i for i in range(n // 14 + 1))[:n]


def show(b):
    return repr(b)[2:-1]


def describe(path, size_hint):
    """size, sha256 prefix and a readable form of the content (runs of one byte, T(n) text, or head/tail)."""
    h = hashlib.sha256()
    runs, over, head, tail, n = [], False, b"", b"", 0
    nz = []
    with open(path, "rb", buffering=0) as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
            if len(head) < 48:
                head += b[:48 - len(head)]
            tail = (tail + b[-48:])[-48:]
            if not over:
                if b.count(b[0]) == len(b):
                    parts = [(b[0], len(b))]
                else:
                    parts = []
                    for m in re.finditer(rb"(?s)(.)\1*", b):
                        parts.append((b[m.start()], m.end() - m.start()))
                        if len(parts) > 40:
                            over = True
                            break
                for c, k in parts:
                    if runs and runs[-1][0] == c:
                        runs[-1][1] += k
                    else:
                        runs.append([c, k])
                if len(runs) > 40:
                    over = True
            if size_hint > CHUNK and b.count(0) != len(b) and len(nz) < 8:
                s = b.lstrip(b"\0")
                nz.append((n + len(b) - len(s), s[:16]))
            n += len(b)
    d = f"{n} #{h.hexdigest()[:8]} "
    if n == 0:
        return d
    if not over and len(runs) <= 12:
        return d + " ".join(f"'{show(bytes([c]))}'*{k}" for c, k in runs)
    if n < 1 << 20 and head.startswith(b"line 00000000"):
        with open(path, "rb") as f:
            all_ = f.read()
        if all_ == T(n):
            return d + f"=T({n})"
    d += f"head '{show(head[:32])}' tail '{show(tail[-16:])}'"
    if nz:
        d += " nonzero-chunks " + ",".join(f"@{o}:{show(s)}" for o, s in nz[:5])
    return d


def when(ns):
    try:
        return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(ns // 10**9))
    except Exception:
        return str(ns // 10**9)


def walk(p, rel, out, key, meta=True, depth=0, quiet=False):
    names = []
    try:
        with os.scandir(p) as it:
            for e in it:
                names.append(os.fsencode(e.name))
    except OSError as e:
        out.append(f"  {rel or '/'} READDIR {errno.errorcode.get(e.errno)} after {len(names)}")
    many = len(names) > 24
    if many:
        out.append(f"  {rel or '/'} has {len(names)} entries, distinct {len(set(names))}; first {sorted(names)[:4]} last {sorted(names)[-3:]}")
    srt = sorted(names)
    showset = set(srt[:2] + srt[-2:]) if many else set(srt)
    seen = {}
    for n in names:
        q = os.path.join(os.fsencode(p), n)
        r = rel + "/" + n.decode("utf8", "backslashreplace")
        try:
            s = os.lstat(q)
        except OSError as e:
            out.append(f"  {r} STAT {errno.errorcode.get(e.errno)}")
            continue
        isdir = stat.S_ISDIR(s.st_mode)
        x = f"  {r}{' [dup name]' if n in seen else ''} {stat.filemode(s.st_mode)}"
        seen[n] = 1
        if meta:
            x += f" n{s.st_nlink} {s.st_uid}:{s.st_gid} i{s.st_ino} m {when(s.st_mtime_ns)}"
        try:
            if stat.S_ISLNK(s.st_mode):
                x += f" -> {os.readlink(q)!r}"
            elif stat.S_ISREG(s.st_mode):
                k = (key, s.st_ino, s.st_size)
                if s.st_size > 1 << 24 and k in _T:
                    x += " " + _T[k]
                else:
                    d = describe(q, s.st_size)
                    _T[k] = d
                    x += f" st{s.st_size} read {d}" if not d.startswith(f"{s.st_size} ") else " " + d
            elif isdir:
                x += f" dir size {s.st_size}"
        except OSError as e:
            x += f" size {s.st_size} READ {errno.errorcode.get(e.errno)}"
        if n in showset and not quiet:
            out.append(x)
        if isdir and depth < 14:
            sub = []
            walk(q.decode("utf8", "surrogateescape"), r, sub, key, meta, depth + 1)
            if not many or (sub and n in showset) or (sub and len(out) < 40):
                out.extend(sub)
            elif sub:
                out.append(f"  (non-empty: {r}: {sub[0].strip()[:120]})")


def opts_for(info):
    o = list(OPTS)
    if info.get("block"):
        o += [f"block={info['block']}", f"block={info['block']},norock,nojoliet"]
    if info.get("sb"):
        o += [f"sbsector={info['sb']}" + ("," + x if x else "") for x in ("", "norock", "norock,nojoliet", "map=off")]
    return o


def guest(out):
    for path, kind, major, minor in (("/dev/loop0", stat.S_IFBLK, 7, 0), ("/dev/kmsg", stat.S_IFCHR, 1, 11)):
        if not os.path.exists(path):
            os.mknod(path, 0o600 | kind, os.makedev(major, minor))
    info = json.load(open(out + "/info.json"))
    mnt = "/job/mnt"
    os.makedirs(mnt, exist_ok=True)
    k = os.open("/dev/kmsg", os.O_RDONLY | os.O_NONBLOCK)
    os.lseek(k, 0, os.SEEK_END)
    for name, inf in sorted(info.items()):
        secs = []
        for o in opts_for(inf):
            body = []
            subprocess.run(["losetup", "-r", "/dev/loop0", f"{out}/img/{name}.iso"], check=True)
            p = subprocess.run(["mount", "-t", "iso9660", "-o", "ro" + ("," + o if o else ""), "/dev/loop0", mnt], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if p.returncode:
                body.append("  MOUNT FAILED " + p.stdout.decode().strip().replace("\n", " ")[:100])
            else:
                r = os.stat(mnt)
                body.append(f"  / {stat.filemode(r.st_mode)} n{r.st_nlink} {r.st_uid}:{r.st_gid}")
                sb = re.search(r"sbsector=\d+", o)
                walk(mnt, "", body, (name, sb and sb.group(0), "norock" in o, "nojoliet" in o))
                subprocess.run(["umount", mnt], check=True)
            subprocess.run(["losetup", "-d", "/dev/loop0"], check=True)
            while True:
                try:
                    m = os.read(k, 8192).decode("utf8", "replace").split(";", 1)[-1].split("\n")[0]
                except OSError:
                    break
                if "loop0: detected" not in m:
                    body.append("  KERNEL " + m)
            secs.append((o or "default", body))
        json.dump(secs, open(f"/job/{name}.json", "w"))
        print(name, flush=True)


def run(cmd, timeout=900):
    env = dict(os.environ, TZ="UTC0", LC_ALL="C.UTF-8")
    try:
        q = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "TIMEOUT", "", 124
    return q.stdout.decode("utf8", "backslashreplace"), q.stderr.decode("utf8", "backslashreplace"), q.returncode


def clip(lines, n=45):
    return lines if len(lines) <= n else lines[:n - 8] + [f"  ... {len(lines) - n} lines ..."] + lines[-8:]


def readers(out, name):
    img = f"{out}/img/{name}.iso"
    res = []
    so, se, rc = run([BSDTAR, "-cf", "-", "--format=mtree", "--options=mtree:all,mtree:!cksum,mtree:!md5,mtree:!rmd160,mtree:!sha1,mtree:!sha384,mtree:!sha512", "@" + img])
    lines = []
    for ln in so.splitlines():
        if ln.startswith("#") or not ln:
            continue
        ln = re.sub(r" (gname|uname|flags|inode|resdevice|device)=\S+", "", ln)
        ln = re.sub(r"sha256(?:digest)?=([0-9a-f]{8})[0-9a-f]+", r"#\1", ln)
        ln = re.sub(r"time=(\d+)\.\d+", lambda m: "t=" + when(int(m.group(1)) * 10**9), ln)
        lines.append("  " + ln[:420])
    res.append(("libarchive", clip(lines) + [f"  exit {rc} {se.strip()[:300]}"]))
    so, se, rc = run([XORRISO, "-no_rc", "-report_about", "WARNING", "-indev", img, "-pvd_info", "-report_el_torito", "plain", "-find", "/", "-exec", "lsdl", "--"])
    lines = []
    for ln in so.splitlines():
        if re.match(r"(Preparer|App Id|Publisher|PVD|Vol\. Effect|System Id|Volume Set|Volume set|CopyrightFile|Abstract|Biblio|Creation|Modif|Expir|Effective)", ln) and not re.search(r"-0(07|08|21)\b", name):
            continue
        lines.append("  " + ln[:300])
    msg = [x for x in se.splitlines() if re.search(r"WARNING|SORRY|FAILURE|FATAL|HINT", x)]
    res.append(("xorriso", clip(lines, 90) + [f"  exit {rc} " + " | ".join(msg[:4])[:500]]))
    used = os.stat(img).st_blocks * 512
    if used < 60 << 20 and os.stat(img).st_size < 300 << 20:
        d = f"{out}/x/{name}"
        os.makedirs(d)
        run([XORRISO, "-no_rc", "-report_about", "FATAL", "-osirrox", "on", "-indev", img, "-extract", "/", d + "/t"])
        body = []
        if os.path.isdir(d + "/t"):
            walk(d + "/t", "", body, ("x", name), meta=False)
        res.append(("xorriso-extract", clip(body)))
        shutil.rmtree(d, ignore_errors=True)
    return res


def main():
    if sys.argv[1] == "--guest":
        return guest(sys.argv[2])
    repo = sys.argv[1]
    args = [a for a in sys.argv[2:] if not a.startswith("--only")]
    only = [a.split("=", 1)[1].split(",") for a in sys.argv[2:] if a.startswith("--only=")]
    out = args[0] if args else "/root/iso9660-read-areas"
    shutil.rmtree(out, ignore_errors=True)
    for s in ("img", "txt", "x"):
        os.makedirs(f"{out}/{s}")
    cases = {c["id"]: c for c in map(json.loads, open(repo + "/catalog/iso9660/cases.jsonl", encoding="utf8"))}
    info = {}
    for d in ("/root/iso9660-p2-a/work", "/root/iso9660-p2-b/work"):
        for f in sorted(glob.glob(d + "/*.iso")):
            name = os.path.basename(f)[:-4]
            if f.endswith(".base.iso") or (only and not name.startswith(tuple(only[0]))):
                continue
            subprocess.run(["cp", "--sparse=always", f, f"{out}/img/{name}.iso"], check=True)
            s = json.dumps(cases[name.split(".")[0]])
            sb = re.search(r'"session_start": (\d+)|sbsector=(\d+)', s)
            bl = re.search(r'"reader_parameters": \{"block": (\d+)', s)
            info[name] = {"sb": sb and int(sb.group(1) or sb.group(2)), "block": bl and int(bl.group(1))}
            if name == "ISO9660-VAL-VD-001.1":  # 512-byte blocks: the default mount refuses them
                info[name]["block"] = 512
    json.dump(info, open(out + "/info.json", "w"))
    shutil.copy(os.path.abspath(__file__), out + "/read-areas.py")
    p = subprocess.run(["/opt/corpus/vm/vm-run.sh", "--kernel", "7.3-btrfs", "--mem", "4G", "--keep-job", out + "/job", "--", "python3", out + "/read-areas.py", "--guest", out], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    open(out + "/vm.log", "wb").write(p.stdout)
    done = [n for n in info if os.path.exists(f"{out}/job/{n}.json")]
    if p.returncode or len(done) != len(info):
        sys.exit(f"vm rc={p.returncode} done={len(done)}/{len(info)}: " + p.stdout.decode("utf8", "replace")[-1500:])
    report, seen, count = [], {}, 0
    for name in sorted(info):
        txt = []
        groups = []
        for o, body in json.load(open(f"{out}/job/{name}.json")):
            for g in groups:
                if g[1] == body:
                    g[0].append(o)
                    break
            else:
                groups.append(([o], body))
        for os_, body in groups:
            txt.append(f"[linux {' | '.join(os_)}]")
            txt += clip(body, 40)
        for prog, body in readers(out, name):
            txt.append(f"[{prog}]")
            txt += body
        open(f"{out}/txt/{name}.txt", "w").write("\n".join(txt) + "\n")
        count += 1
        case = name.split(".")[0]
        norm = re.sub(r"(m |t=)\d{4}-\d\d-\d\dT[\d:]+|\b\d{14,16}\b|20\d\d/\d\d/\d\d|(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) +\d+ +[\d:]+", "D", "\n".join(txt))
        if (case, norm) in seen:
            report.append(f"=== {name}: same as {seen[case, norm]} apart from times")
        else:
            seen[case, norm] = name
            report.append(f"=== {name}\n" + "\n".join(txt))
    open(out + "/report.txt", "w").write("\n".join(report) + "\n")
    shutil.rmtree(out + "/img")
    shutil.rmtree(out + "/x")
    assert count == len(info) == len(done)
    print(f"images={count} report_bytes={os.path.getsize(out + '/report.txt')}")


if __name__ == "__main__":
    main()
