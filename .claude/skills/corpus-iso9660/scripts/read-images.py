#!/usr/bin/env python3
"""List every image that run-lines.py built, with Linux (in the build VM), libarchive and xorriso, for comparison with the records.

Run in WSL as root:  read-images.py --work <run-lines out>/work --out DIR [--xorriso PROGRAM] [--bsdtar PROGRAM] [--kernel 7.3-btrfs]
Copies the images to DIR/img, boots one VM for all of them and writes DIR/{linux,libarchive,xorriso}/<image>.txt.
linux: one section for each set of mount options: the default, map=off, norock+nojoliet with both maps, and the extras of EXTRA;
each entry with type, mode, links, uid:gid, size, mtime/atime/ctime, device, target or the head and SHA-256 of the content, or the errno.
The guest has no loop nodes, so this makes one. Inside the VM the script calls itself with --guest.
"""
import argparse, errno, glob, hashlib, json, os, shutil, stat, subprocess, sys, time

OPTS = ["", "map=off", "norock,nojoliet", "norock,nojoliet,map=off"]
EXTRA = {"ISO9660-FLAGS-001": ["hide"], "ISO9660-FLAGS-002": ["showassoc"], "ISO9660-DIR-004": ["block=1024", "block=512"]}


def when(ns):
    s, n = divmod(ns, 10**9)
    try:
        t = time.gmtime(s)
        return time.strftime("%Y-%m-%dT%H:%M:%S", t) + (f".{n // 10**7:02}" if n else "")
    except Exception:
        return str(s)


def walk(p, rel, out, depth=0):
    try:
        names = []
        fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY)
        os.close(fd)
        it = os.scandir(p)
        while True:
            try:
                e = next(it)
            except StopIteration:
                break
            names.append(os.fsencode(e.name))
    except OSError as e:
        out.append(f"  {rel or '/'} READDIR {errno.errorcode.get(e.errno)} after {len(names)}")
    for n in names:
        q, r = os.path.join(p, n), rel + "/" + n.decode("ascii", "backslashreplace")
        try:
            s = os.lstat(q)
        except OSError as e:
            out.append(f"  {r} STAT {errno.errorcode.get(e.errno)}")
            continue
        x = f"  {r} {stat.filemode(s.st_mode)} {oct(s.st_mode & 0o7777)[2:]} n{s.st_nlink} {s.st_uid}:{s.st_gid} size {s.st_size} ino {s.st_ino} m {when(s.st_mtime_ns)} a {when(s.st_atime_ns)} c {when(s.st_ctime_ns)}"
        try:
            if stat.S_ISLNK(s.st_mode):
                t = os.readlink(q)
                x += f" -> {t[:80].decode('ascii', 'backslashreplace')} ({len(t)})"
            elif stat.S_ISREG(s.st_mode):
                with open(q, "rb") as h:
                    b = h.read()
                x += f" read {len(b)} {b[:24]!r} {hashlib.sha256(b).hexdigest()[:12]}"
            elif stat.S_ISCHR(s.st_mode) or stat.S_ISBLK(s.st_mode):
                x += f" dev {os.major(s.st_rdev)}:{os.minor(s.st_rdev)}"
        except OSError as e:
            x += f" READ {errno.errorcode.get(e.errno)}"
        out.append(x)
        if stat.S_ISDIR(s.st_mode) and depth < 14:
            walk(q, r, out, depth + 1)


def guest(img):
    for path, kind, major, minor in (("/dev/loop0", stat.S_IFBLK, 7, 0), ("/dev/kmsg", stat.S_IFCHR, 1, 11)):
        if not os.path.exists(path):
            os.mknod(path, 0o600 | kind, os.makedev(major, minor))
    mnt = b"/job/mnt"
    os.makedirs(mnt, exist_ok=True)
    k = os.open("/dev/kmsg", os.O_RDONLY | os.O_NONBLOCK)
    os.lseek(k, 0, os.SEEK_END)
    res = {}
    for f in sorted(glob.glob(img + "/*.iso")):
        name = os.path.basename(f)[:-4]
        out = []
        for o in OPTS + EXTRA.get(name.split(".")[0], []):
            out.append(f"[{o or 'default'}]")
            subprocess.run(["losetup", "-r", "/dev/loop0", f], check=True)
            p = subprocess.run(["mount", "-t", "iso9660", "-o", "ro" + ("," + o if o else ""), "/dev/loop0", mnt], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if p.returncode:
                out.append("  MOUNT " + p.stdout.decode().strip().replace("\n", " "))
            else:
                r = os.stat(mnt)
                out.append(f"  / {stat.filemode(r.st_mode)} {oct(r.st_mode & 0o7777)[2:]} n{r.st_nlink} {r.st_uid}:{r.st_gid} size {r.st_size} ino {r.st_ino}")
                walk(mnt, "", out)
                subprocess.run(["umount", mnt], check=True)
            subprocess.run(["losetup", "-d", "/dev/loop0"], check=True)
            while True:
                try:
                    m = os.read(k, 8192).decode("utf8", "replace").split(";", 1)[-1].split("\n")[0]
                except OSError:
                    break
                if "loop0: detected" not in m:
                    out.append("  KERNEL " + m)
        res[name] = out
    json.dump(res, open("/job/linux.json", "w"))


def main():
    if sys.argv[1:2] == ["--guest"]:
        return guest(sys.argv[2])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--xorriso", default="xorriso")
    ap.add_argument("--bsdtar", default="bsdtar")
    ap.add_argument("--kernel", default="7.3-btrfs")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    shutil.rmtree(out, ignore_errors=True)
    for s in ("img", "linux", "libarchive", "xorriso"):
        os.makedirs(f"{out}/{s}")
    for f in glob.glob(a.work + "/*.iso"):
        if not f.endswith(".base.iso"):
            shutil.copy(f, f"{out}/img")
    shutil.copy(os.path.abspath(__file__), f"{out}/read-images.py")
    p = subprocess.run(["/opt/corpus/vm/vm-run.sh", "--kernel", a.kernel, "--keep-job", f"{out}/job", "--", "python3", f"{out}/read-images.py", "--guest", f"{out}/img"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode or not os.path.exists(f"{out}/job/linux.json"):
        sys.exit("vm: " + p.stdout.decode("utf8", "replace")[-1500:])
    res = json.load(open(f"{out}/job/linux.json"))
    for n, lines in res.items():
        open(f"{out}/linux/{n}.txt", "w").write("\n".join(lines) + "\n")
    env = dict(os.environ, TZ="UTC0", LC_ALL="C.UTF-8")
    for n in res:
        img = f"{out}/img/{n}.iso"
        for prog, cmd in (("libarchive", [a.bsdtar, "-cf", "-", "--format=mtree", "--options=mtree:all,mtree:!cksum,mtree:!md5,mtree:!rmd160,mtree:!sha1,mtree:!sha384,mtree:!sha512", "@" + img]),
                          ("xorriso", [a.xorriso, "-no_rc", "-report_about", "NOTE", "-indev", img, "-find", "/", "-exec", "lsdl", "--"])):
            try:
                q = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, env=env, timeout=60)
                t = q.stdout.decode("utf8", "backslashreplace") + f"exit {q.returncode}\n" + q.stderr.decode("utf8", "backslashreplace")
            except subprocess.TimeoutExpired:
                t = "TIMEOUT\n"
            open(f"{out}/{prog}/{n}.txt", "w").write(t)
    print(f"images={len(res)}")


if __name__ == "__main__":
    main()
