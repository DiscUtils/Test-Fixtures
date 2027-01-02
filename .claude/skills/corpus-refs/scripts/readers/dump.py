#!/usr/bin/env python3
# Runs inside a read guest: python3 -I dump.py linux-refs|openrefs|forefst. Reads the volume on /dev/vdb through that
# reader's own interface and appends records to /job/parts.jsonl, /job/meta.json holding the header. compose.py (host)
# turns the two into <reader>.jsonl. Every call into a reader runs in a forked child with its own time limit, so one
# file that hangs or crashes does not lose the others.
import ctypes, datetime, errno, fcntl, hashlib, io, json, os, pickle, resource, select, shutil, signal, stat, subprocess, sys, tempfile, time, traceback

DEV = "/dev/vdb"
JOB = "/job"
START = time.monotonic()
META = {"opened": False, "message": None}
PARTS = None
PEAK_KB = 0
MAX_NAMES = 100000
FLUSHED = 0.0
T_META, T_DATA = 20, 40


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def save_meta(done=False):
    META["seconds"] = round(time.monotonic() - START, 2)
    if PEAK_KB:
        META["rss_mb"] = round(PEAK_KB / 1024, 1)
    META["done"] = done
    with open(JOB + "/meta.tmp", "w") as f:
        json.dump(META, f)
    os.replace(JOB + "/meta.tmp", JOB + "/meta.json")


def emit(i, entry):
    global FLUSHED
    PARTS.write(json.dumps({"i": i, "e": entry}, ensure_ascii=True) + "\n")
    if time.monotonic() - FLUSHED > 0.5:               # each flush is a round trip to the host
        PARTS.flush()
        FLUSHED = time.monotonic()


def text(b):
    """A name as the reader gave it; a surrogate encoded in UTF-8 becomes that surrogate, other bad bytes stay."""
    try:
        return b.decode("utf-8", "surrogatepass")
    except UnicodeDecodeError:
        return b.decode("utf-8", "surrogateescape")


def iso(ft):
    """FILETIME (100 ns since 1601) -> ISO 8601 with seven digits; the raw value where no calendar form exists."""
    try:
        d = datetime.datetime(1601, 1, 1) + datetime.timedelta(seconds=ft // 10 ** 7)
    except OverflowError:
        return "0x%016x" % (ft & (2 ** 64 - 1))
    return "%s.%07dZ" % (d.strftime("%Y-%m-%dT%H:%M:%S"), ft % 10 ** 7)


def iso_ns(ns):
    return iso(ns // 100 + 116444736000000000)


def errtext(e):
    if isinstance(e, OSError) and e.errno:
        return "%s: %s" % (errno.errorcode.get(e.errno, e.errno), os.strerror(e.errno))
    return "%s: %s" % (type(e).__name__, e)


class Worker:
    """Runs fn(item) in a forked child that serves many items (so its caches last), each under a time limit. A child
    that hangs or dies costs that one item; the next item gets a new child."""
    def __init__(self, fn):
        self.fn, self.pid = fn, None

    def start(self):
        down_r, down_w = os.pipe()
        up_r, up_w = os.pipe()
        sys.stdout.flush()
        sys.stderr.flush()
        pid = os.fork()
        if pid == 0:
            os.close(down_w)
            os.close(up_r)
            inp, out = os.fdopen(down_r, "rb"), os.fdopen(up_w, "wb")
            while True:
                try:
                    item = pickle.load(inp)
                except EOFError:
                    os._exit(0)
                try:
                    res = (True, self.fn(item))
                except BaseException as e:
                    log(traceback.format_exc()[-1500:])
                    res = (False, errtext(e))
                pickle.dump((res, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss), out)
                out.flush()
        os.close(down_r)
        os.close(up_w)
        self.pid, self.send, self.recv = pid, os.fdopen(down_w, "wb"), os.fdopen(up_r, "rb", 0)

    def drop(self, kill):
        if self.pid is None:
            return None
        if kill:
            os.kill(self.pid, signal.SIGKILL)
        for f in (self.send, self.recv):
            try:
                f.close()
            except OSError:
                pass
        st = None
        for _ in range(100):                   # a child stuck in the kernel cannot be reaped: leave it
            p, st = os.waitpid(self.pid, os.WNOHANG)
            if p:
                break
            time.sleep(0.01)
        self.pid = None
        return st

    def __call__(self, item, limit):
        """(value, None), or (None, why)."""
        global PEAK_KB
        if self.pid is None:
            self.start()
        try:
            pickle.dump(item, self.send)
            self.send.flush()
            if not select.select([self.recv], [], [], limit)[0]:
                self.drop(True)
                return None, "timeout after %d s" % limit
            (ok, val), rss = pickle.load(io.BufferedReader(Exact(self.recv)))
        except (EOFError, OSError, pickle.UnpicklingError):
            st = self.drop(False)
            META["crashed"] = True
            return None, "crash: the reader's process ended (wait status %s)" % st
        if META.get("reader") == "forefst":
            PEAK_KB = max(PEAK_KB, rss)
        return (val, None) if ok else (None, val)


class Exact(io.RawIOBase):
    """Reads of a pipe for pickle.load, without reading past what is asked for in a way that loses bytes."""
    def __init__(self, f):
        self.f = f

    def readable(self):
        return True

    def readinto(self, b):
        return self.f.readinto(b)


def hash_file(path):
    h, n = hashlib.sha256(), 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        buf = bytearray(1 << 20)
        view = memoryview(buf)
        while True:
            k = os.readv(fd, [buf])
            if not k:
                return {"size": n, "sha256": h.hexdigest()}
            h.update(view[:k])
            n += k
    finally:
        os.close(fd)


def hash_bytes(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def run_piped(argv):
    """sha256 and length of a program's standard output, its status and the tail of its standard error."""
    h, n = hashlib.sha256(), 0
    with tempfile.TemporaryFile(dir="/run") as err:
        p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=err)
        for b in iter(lambda: p.stdout.read(1 << 20), b""):
            h.update(b)
            n += len(b)
        rc = p.wait()
        err.seek(0)
        msg = err.read()[-400:].decode("utf-8", "backslashreplace").strip()
    return h.hexdigest(), n, rc, msg


def read_each(fn, work):
    """work: (index, item, entry so far). One process per CPU, each with a worker of its own and its own parts file.
    Folders with few names come first, so that a time limit cuts the bulk ones."""
    global PARTS
    size = {}
    for _, _, e in work:
        d = e["path"].rsplit("/", 1)[0]
        size[d] = size.get(d, 0) + 1
    PARTS.flush()
    work = sorted(work, key=lambda w: (size[w[2]["path"].rsplit("/", 1)[0]], w[0]))
    shards = os.cpu_count() or 1
    pids = []
    sys.stdout.flush()
    sys.stderr.flush()
    for k in range(shards):
        pid = os.fork()
        if pid == 0:
            PARTS = open(JOB + "/parts-%d.jsonl" % k, "w")
            worker = Worker(fn)
            for i, item, e in work[k::shards]:
                got, why = worker(item, T_DATA)
                emit(i, got if not why else {**e, "error": why})
            worker.drop(False)
            PARTS.close()
            os._exit(3 if META.get("crashed") else 0)
        pids.append(pid)
    while pids:
        pid, st = os.waitpid(-1, os.WNOHANG)
        if pid in pids:
            pids.remove(pid)
            if st:
                META["crashed"] = True
        else:
            time.sleep(0.2)
            save_meta()


# ---------------------------------------------------------------- mounted readers (linux-refs, OpenReFS)

class Statx(ctypes.Structure):
    _fields_ = [("mask", ctypes.c_uint32), ("_a", ctypes.c_uint8 * 76), ("btime_sec", ctypes.c_int64),
                ("btime_nsec", ctypes.c_uint32), ("_b", ctypes.c_uint8 * 164)]


def btime(path):
    s = Statx()
    libc = ctypes.CDLL(None, use_errno=True)
    # AT_FDCWD, AT_SYMLINK_NOFOLLOW, STATX_BTIME
    if libc.statx(-100, path, 0x100, 0x800, ctypes.byref(s)) or not s.mask & 0x800:
        return None
    return iso_ns(s.btime_sec * 10 ** 9 + s.btime_nsec)


def xattr(path, name):
    try:
        return os.getxattr(path, name, follow_symlinks=False)
    except OSError as e:
        if e.errno in (errno.ENODATA, errno.EOPNOTSUPP):
            return None
        raise


def base_entry(path, st):
    m = st.st_mode
    kind = "dir" if stat.S_ISDIR(m) else "symlink" if stat.S_ISLNK(m) else "file" if stat.S_ISREG(m) else "other"
    e = {"type": kind, "links": st.st_nlink}
    if kind == "file":
        e["size"] = st.st_size
    return e


def listdir(path):
    with os.scandir(path) as it:
        return [x.name for x in it]


class Mounted:
    mnt = b"/run/m"

    def walk(self):
        names = []                                     # (index, relative bytes path, entry)
        queue = [b""]
        lister = Worker(lambda rel: sorted(listdir(self.mnt + rel)))
        meta = Worker(self.metadata)
        while queue:
            rel = queue.pop(0)
            got, why = lister(rel, T_META)
            if why:
                if not rel:
                    META["message"] = "root directory not listed: " + why
                for i, r, e in names:
                    if r == rel:
                        e["error"] = "not listed: " + why
                        emit(i, e)
                continue
            for n in got:
                if not rel and n == b".refs-streams" and META["reader"] == "linux-refs":
                    continue                           # the driver's own folder: read per entry, not a name of the volume
                if len(names) >= MAX_NAMES or rel.count(b"/") > 100:
                    META["message"] = "listing cut off (too many names or too deep)"
                    return names
                child = rel + b"/" + n
                e, why = meta(child, T_META)
                if why:
                    e = {"type": "other", "error": why}
                e = {"path": text(child), **e}
                emit(len(names), e)
                names.append((len(names), child, e))
                if e["type"] == "dir":
                    queue.append(child)
        save_meta()
        return names

    def read_all(self, names):
        def one(item):
            rel, e = item
            self.contents(rel, e)
            return e
        read_each(one, [(i, (rel, e), e) for i, rel, e in names])

    def data(self, rel, e):
        if e["type"] != "file":
            return
        try:
            got = hash_file(self.mnt + rel)
        except OSError as x:
            e["error"] = errtext(x)
            return
        if got["size"] != e.get("size"):
            e["error"] = "short: read %d of %s bytes" % (got["size"], e.get("size"))
        else:
            e["sha256"] = got["sha256"]


class LinuxRefs(Mounted):
    """The kernel module, mounted. Streams and snapshots are the files of its .refs-streams folder."""

    def open(self):
        src = "/opt/refs/linux-refs/fs/refs/refs.ko"
        subprocess.run(["insmod", src], check=True)
        p = subprocess.run(["mount", "-t", "refs", "-o", "ro", DEV, self.mnt], capture_output=True)
        if p.returncode:
            tail = subprocess.run(["dmesg"], capture_output=True).stdout.decode("utf-8", "replace").splitlines()[-6:]
            raise RuntimeError(p.stderr.decode("utf-8", "replace").strip() + " | " + " | ".join(t for t in tail if "refs" in t.lower()))
        try:
            fd = os.open(self.mnt, os.O_RDONLY)
            buf = bytearray(256)
            fcntl.ioctl(fd, 0x81009431, buf)           # FS_IOC_GETFSLABEL
            META["label"] = text(bytes(buf).split(b"\0")[0])
            os.close(fd)
        except OSError as x:
            log("label:", errtext(x))
        if os.path.exists("/opt/refs/linux-refs/userspace/build/refs-info"):
            subprocess.run(["/opt/refs/linux-refs/userspace/build/refs-info", DEV], stdout=sys.stderr, stderr=sys.stderr, timeout=20)

    def sdirs(self, rel, e):
        base = self.mnt + b"/.refs-streams" + rel
        return (base + b"/:" if e["type"] == "dir" else base), base

    def metadata(self, rel):
        p = self.mnt + rel
        st = os.lstat(p)
        e = base_entry(p, st)
        e.update(mtime=iso_ns(st.st_mtime_ns), atime=iso_ns(st.st_atime_ns), ctime=iso_ns(st.st_ctime_ns))
        b = btime(p)
        if b:
            e["btime"] = b
        try:
            if e["type"] == "symlink":
                e["target"] = text(os.readlink(p))
            sd = xattr(p, "system.ntfs_security")
            if sd is not None:
                e["sd"] = sd.hex()
            bits = xattr(p, "system.ntfs_attrib")
            if bits is not None and len(bits) == 4:
                e["attrs"] = int.from_bytes(bits, "little")
            eas = {}
            for n in os.listxattr(p, follow_symlinks=False):
                if n.startswith("system.refs_ea."):
                    eas[text(os.fsencode(n[len("system.refs_ea."):]))] = hash_bytes(os.getxattr(p, n, follow_symlinks=False))
            e["eas"] = eas
        except OSError as x:
            e["error"] = errtext(x)
        own, base = self.sdirs(rel, e)
        for key, folder in (("streams", own), ("snapshots", base + b"/:snapshots")):
            try:
                found = {}
                for n in sorted(listdir(folder)):
                    if n in (b":", b":snapshots"):
                        continue
                    s = os.lstat(folder + b"/" + n)
                    if stat.S_ISREG(s.st_mode):
                        found[text(n)] = {"size": s.st_size}
                e[key] = found
            except (FileNotFoundError, NotADirectoryError):
                e[key] = {}
            except OSError as x:
                e["error"] = "%s not listed: %s" % (key, errtext(x))
        return e

    def contents(self, rel, e):
        self.data(rel, e)
        if "type" not in e:
            return
        own, base = self.sdirs(rel, e)
        for key, folder in (("streams", own), ("snapshots", base + b"/:snapshots")):
            for name, s in e.get(key, {}).items():
                try:
                    got = hash_file(folder + b"/" + name.encode("utf-8", "surrogatepass"))
                except OSError as x:
                    s["error"] = errtext(x)
                else:
                    if got["size"] != s["size"]:
                        s["error"] = "short: read %d bytes" % got["size"]
                    else:
                        s["sha256"] = got["sha256"]


class OpenRefs(Mounted):
    """refs-fuse, mounted twice: streams as xattrs on one mount, EAs on the other. Large streams through refscat."""
    ea = b"/run/e"
    inst = "/opt/refs/openrefs-inst"

    def tool(self, n):
        for d in ("/bin/", "/sbin/"):
            if os.path.exists(self.inst + d + n):
                return self.inst + d + n
        raise RuntimeError("not built: " + n)

    def open(self):
        os.makedirs(self.ea, exist_ok=True)
        self.procs = []
        for mnt, mode in ((self.mnt, "streams"), (self.ea, "eas")):
            errlog = open("/run/fuse-%s.log" % mode, "wb+")
            p = subprocess.Popen([self.tool("refs-fuse"), DEV, mnt, "-f", "-o", "noblkdev,noblksize,xattr_mode=" + mode], stdout=errlog, stderr=errlog)
            self.procs.append((p, errlog))
            for _ in range(200):
                if os.path.ismount(mnt) or p.poll() is not None:
                    break
                time.sleep(0.05)
            if not os.path.ismount(mnt):
                if p.poll() is None:
                    p.kill()
                errlog.seek(0)
                raise RuntimeError("refs-fuse did not mount (status %s): %s" % (p.poll(), errlog.read()[-600:].decode("utf-8", "replace")))
        try:
            p = subprocess.run([self.tool("refslabel"), DEV], capture_output=True, timeout=20)
            if p.returncode == 0:
                META["label"] = text(p.stdout.rstrip(b"\n"))
            else:
                log("refslabel:", p.returncode, p.stderr[-300:])
        except Exception as x:
            log("refslabel:", errtext(x))

    def stop(self):
        global PEAK_KB
        for p, errlog in self.procs:
            try:
                for line in open("/proc/%d/status" % p.pid):
                    if line.startswith("VmHWM:"):
                        PEAK_KB = max(PEAK_KB, int(line.split()[1]))
            except OSError:
                pass
            if p.poll() is not None:
                META["crashed"] = True
                META["message"] = "refs-fuse ended during the run with status %s" % p.returncode
            else:
                p.kill()
            errlog.seek(0)
            log(errlog.read()[-4000:].decode("utf-8", "replace"))

    def metadata(self, rel):
        p = self.mnt + rel
        st = os.lstat(p)
        e = base_entry(p, st)
        try:
            t = xattr(p, "system.refs_times")
            if t and len(t) == 32:
                for k, v in zip(("btime", "atime", "mtime", "ctime"), (int.from_bytes(t[i:i + 8], "little") for i in range(0, 32, 8))):
                    e[k] = iso(v)
            else:
                e.update(mtime=iso_ns(st.st_mtime_ns), atime=iso_ns(st.st_atime_ns), ctime=iso_ns(st.st_ctime_ns))
            bits = xattr(p, "system.ntfs_attrib")
            if bits is not None and len(bits) == 4:
                e["attrs"] = int.from_bytes(bits, "little")
            if e["type"] == "symlink":
                e["target"] = text(os.readlink(p))
        except OSError as x:
            e["error"] = errtext(x)
        try:
            e["streams"] = {text(os.fsencode(n)): {} for n in os.listxattr(p, follow_symlinks=False)}
        except OSError as x:
            e["error"] = "streams not listed: " + errtext(x)
        try:
            q = self.ea + rel
            e["eas"] = {text(os.fsencode(n)): hash_bytes(os.getxattr(q, n, follow_symlinks=False))
                        for n in os.listxattr(q, follow_symlinks=False)}
        except OSError as x:
            e["error"] = "EAs not read: " + errtext(x)
        return e

    def stream(self, rel, name):
        try:
            b = os.getxattr(self.mnt + rel, name, follow_symlinks=False)
            return {"size": len(b), "sha256": hashlib.sha256(b).hexdigest()}
        except OSError as x:
            if x.errno not in (errno.E2BIG, errno.ERANGE):
                raise
        sha, n, rc, msg = run_piped([self.tool("refscat"), "-p", rel, "-s", name, DEV])   # above the xattr limit of 64 KiB
        if rc:
            return {"error": "refscat exit %d: %s" % (rc, msg)}
        return {"size": n, "sha256": sha}

    def contents(self, rel, e):
        self.data(rel, e)
        for name, s in e.get("streams", {}).items():
            try:
                s.update(self.stream(rel, name.encode("utf-8", "surrogatepass")))
            except Exception as x:
                s["error"] = errtext(x)


# ---------------------------------------------------------------- forefst (its functions and its command line)

class Sink(io.RawIOBase):
    def __init__(self):
        self.h, self.n, self.head = hashlib.sha256(), 0, bytearray()

    def writable(self):
        return True

    def write(self, b):
        self.h.update(b)
        k = len(memoryview(b).cast("B"))
        self.n += k
        if len(self.head) < (1 << 20):
            self.head += bytes(b)
        return k

class Forefst:
    img = "/tmp/volume.img"
    remembered = False
    dirs, snapshot_records = {}, {}

    def open(self):
        with open(DEV, "rb") as a, open(self.img, "wb") as b:       # it takes a regular file only
            shutil.copyfileobj(a, b, 1 << 22)
        sys.path.insert(0, "/opt/refs/forefst")
        import forefst
        self.m = forefst
        sys.setrecursionlimit(max(sys.getrecursionlimit(), 4000))   # as its main() does
        self.vol = forefst.bootstrap(self.img, 0)
        META["version"] = "%s %s" % (forefst.VERSION, META["version"].split()[-1])

    def run(self, args):
        """forefst's command line, in this (worker) process: sha256 and length of what it writes to standard output,
        its exit status and what it says on standard error."""
        sink = Sink()
        out, err, argv = sys.stdout, sys.stderr, sys.argv
        sys.stdout = io.TextIOWrapper(io.BufferedWriter(sink, 1 << 20), encoding="utf-8")
        sys.stderr = io.StringIO()
        sys.argv = ["forefst.py", self.img] + args + ["--partition-start", "0"]
        try:
            try:
                self.m.main()
                rc = 0
            except SystemExit as x:
                rc = x.code or 0
                if isinstance(rc, str):
                    print(rc, file=sys.stderr)
                    rc = 1
            except Exception:
                traceback.print_exc()
                rc = 99
            sys.stdout.flush()
            msg = sys.stderr.getvalue()
        finally:
            sys.stdout, sys.stderr, sys.argv = out, err, argv
        return {"sha256": sink.h.hexdigest(), "size": sink.n, "rc": rc, "err": msg, "head": bytes(sink.head)}

    def remember(self):
        """In the worker: keep what forefst reads again for every file (the volume, directory trees), so that 10,000
        files cost one pass each and not one whole start each. A walk that reported damage is not kept."""
        if self.remembered:
            return
        self.remembered = True
        m, vol = self.m, self.vol
        os.dup2(os.open(self.img, os.O_RDONLY), vol[0].fileno())

        class Open:
            def __init__(s, f):
                s.f = f

            def __getattr__(s, n):
                return getattr(s.f, n)

            def close(s):
                pass

        vol = (Open(open(self.img, "rb")),) + tuple(vol[1:])
        m.bootstrap = lambda *a, **k: vol

        def cached(fn, key):
            seen = {}

            def call(*a, **k):
                j = key(*a, **k)
                if j is not None and j in seen:
                    return seen[j]
                before = m._walk_damage_count()
                res = fn(*a, **k)
                if j is not None and m._walk_damage_count() == before:
                    seen[j] = res
                return res
            return call

        m.walk_bplus = cached(m.walk_bplus, lambda f, ps, cs, tr, vlcns, max_depth=5, oid=None, root_out=None:
                              None if root_out is not None or oid is None else (tuple(vlcns), oid, max_depth))
        m._analyze_dir_extents = cached(m._analyze_dir_extents, lambda f, ps, cs, tr, obj_map, dir_oid, home_cache=None:
                                        dir_oid)

    @staticmethod
    def complaint(msg):
        keep = [l.strip() for l in msg.splitlines() if l.strip() and not l.startswith("[forefst v") and
                "to stdout" not in l and not l.startswith("Extracting ")]
        keep = " ".join(keep)
        return keep if len(keep) <= 500 else keep[:200] + " ... " + keep[-300:]

    def extract(self, path, want):
        got = self.run(["extract", "--path", path])
        out = {}
        if got["rc"]:
            out["error"] = "exit %d: %s" % (got["rc"], self.complaint(got["err"]) or "no message")
        if want is not None and got["size"] != want:
            out.setdefault("error", "wrote %d of %d bytes: %s" % (got["size"], want, self.complaint(got["err"])))
        elif got["rc"] in (0, 2):
            out.update(size=got["size"], sha256=got["sha256"])
        return out

    def label(self):
        got = self.run(["fastsummary", "--json"])
        if not got["head"]:
            raise RuntimeError("fastsummary wrote nothing, exit %s: %s" % (got["rc"], self.complaint(got["err"])))
        j = json.loads(got["head"].decode("utf-8", "surrogateescape"))
        def find(o):
            if isinstance(o, dict):
                if "VolumeLabel" in o:
                    return o["VolumeLabel"]
                for v in o.values():
                    r = find(v)
                    if r is not None:
                        return r
        return find(j)

    def walk(self):
        m = self.m
        f, ps, cs, tr, roots, obj_map = self.vol[:6]
        got, why = Worker(lambda _: self.label())(None, T_META)
        if why:
            log("label:", why)
        elif got is not None:
            META["label"] = got
        rows = m.walk_directory_tree(f, ps, cs, tr, obj_map, 0x600, m.DEFAULT_DEPTH, True)
        sds = {}
        try:
            for d in m._parse_sd_stream(f, ps, cs, tr, obj_map)[0]:
                if "raw" in d:
                    sds[d.get("security_id", 0)] = bytes(d["raw"]).hex()
        except Exception as x:
            log("security descriptors:", errtext(x))
        try:
            found = []
            m._find_snapshot_files(f, ps, cs, tr, obj_map, 0x600, "", 0, m.DEFAULT_DEPTH, found)
            self.snapshot_records = {x["path"]: x["vd"] for x in found}
        except Exception as x:
            log("snapshot records:", errtext(x))
        names = []
        for r in rows:
            full = m._full_path(r)
            attrs = r.get("file_attrs", 0)
            tag = r.get("reparse_tag_value", 0)
            kind = "symlink" if tag in (0xA000000C, 0xA0000003) else "dir" if r.get("is_dir") else "file"
            e = {"path": "/" + full, "type": kind, "attrs": attrs}
            if kind == "file":
                e["size"] = r.get("file_size", 0)
            for key, field in (("mtime", "modify_time"), ("atime", "access_time"), ("ctime", "change_time"), ("btime", "create_time")):
                if r.get(field):
                    e[key] = iso(r[field])
            if not r.get("is_dir"):
                e["links"] = r.get("hard_link_count", 1)
            if r.get("reparse_target"):
                e["target"] = r["reparse_target"]
            e["streams"] = {n: {} for n in (r.get("ads_list") or [])}
            e["snapshots"] = {n: {} for n in (r.get("snapshot_list") or [])}
            if r.get("security_id") and r["security_id"] in sds:
                e["sd"] = sds[r["security_id"]]
            if r.get("has_ea"):
                try:
                    vd = self.record(r)
                    e["eas"] = {x["name"]: hash_bytes(x["value"]) for x in m.extract_eas_from_value(vd, (f, ps, cs, tr))[0] or []}
                except Exception as x:
                    e["error"] = "EAs not read: " + errtext(x)
            else:
                e["eas"] = {}
            emit(len(names), e)
            names.append((len(names), full, e, r))
        return names

    def record(self, r):
        """The record of a walk row: a row that keeps its record in the name has it in the directory's analysis (what
        `details` reads), a split one in its backing record (ea_record)."""
        m = self.m
        f, ps, cs, tr, roots, obj_map = self.vol[:6]
        if r.get("is_dir"):
            # a directory's EAs are in the type 0x10 record of its own table, which `details` shows
            vd = None
            for kd, v in m.walk_bplus(f, ps, cs, tr, obj_map[r["oid"]]):
                if len(kd) >= 2 and m.le16(kd, 0) == 0x10:
                    vd = v
        elif r.get("record_embedded"):
            oid = r.get("parent_oid")
            if oid not in self.dirs:
                self.dirs[oid] = {x["name"]: x.get("raw_value") for x in m._analyze_dir_extents(f, ps, cs, tr, obj_map, oid)}
            vd = self.dirs[oid].get(r["name"])
        else:
            vd = m.ea_record(f, ps, cs, tr, obj_map, r)
        if not vd:
            raise LookupError("no record of this entry found")
        return vd

    def versions(self, vd):
        f, ps, cs, tr = self.vol[:4]
        out = {}
        for rec in self.m.recover_snapshot_streams(f, ps, cs, tr, vd):
            c, size = rec["content"], rec.get("stream_size")
            s = {"size": size}
            if c is None:
                s["error"] = "no content (no DATA extent)"
            elif len(c) != size:
                s["error"] = "recovered %d of %s bytes" % (len(c), size)
            else:
                s["sha256"] = hashlib.sha256(c).hexdigest()
            out[rec["name"]] = s
        return out

    def read_all(self, names):
        rows = {i: r for i, _, _, r in names}

        def one(item):
            i, e = item
            self.remember()
            path = e["path"]
            if e["type"] == "file":
                e.update(self.extract(path, e.get("size")))
            for name, s in e["streams"].items():
                s.update(self.extract(path + ":" + name, None))
            if e["snapshots"]:
                try:
                    got = self.versions(self.snapshot_records.get(path.lstrip("/")) or self.record(rows[i]))
                    why = None
                except Exception as x:
                    got, why = {}, errtext(x)
                for name, s in e["snapshots"].items():
                    s.update({"error": why} if why else got.get(name, {"error": "listed, but no version of this name recovered"}))
            return e
        read_each(one, [(i, (i, e), e) for i, _, e, _ in names])

    def stop(self):
        global PEAK_KB
        PEAK_KB = max(PEAK_KB, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


def main():
    global PARTS, START
    name = sys.argv[1]
    version = {"linux-refs": "v1.6.3 a5c7372", "openrefs": "2026.12.27 dd041a0", "forefst": "b6f90b5"}[name]
    META.update(reader=name, version=version)
    PARTS = open(JOB + "/parts.jsonl", "w")
    START = time.monotonic()
    save_meta()
    os.makedirs("/run/m", exist_ok=True)
    reader = {"linux-refs": LinuxRefs, "openrefs": OpenRefs, "forefst": Forefst}[name]()
    try:
        try:
            reader.open()
        except BaseException as x:
            log(traceback.format_exc())
            META["message"] = errtext(x)[:1000]
            return
        META["opened"] = True
        save_meta()
        log("opened after %.1f s" % (time.monotonic() - START))
        names = reader.walk()
        log("listed %d names after %.1f s" % (len(names), time.monotonic() - START))
        reader.read_all(names)
        META["complete"] = True
        log("read after %.1f s" % (time.monotonic() - START))
    except BaseException as x:
        log(traceback.format_exc())
        META["crashed"] = True
        META["message"] = errtext(x)[:1000]
    finally:
        PARTS.flush()
        if hasattr(reader, "stop") and (META["opened"] or hasattr(reader, "procs")):
            reader.stop()
        save_meta(True)


main()
