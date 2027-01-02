#!/usr/bin/env python3
"""The outside readers on the stored bytes of the images: each image unpacked to a sparse raw copy, never into the store.

    stored_read.py run --store DIR --work DIR --pyfsntfs PYTHON [--part I/N] [--only SLUG]... [--long SLUG=SECONDS]...
    stored_read.py ntfs3 --store DIR --work DIR [--only SLUG]... [--long SLUG=SECONDS]...
    stored_read.py guest SPEC.json                              (used by ntfs3, inside the build VM)
    stored_read.py worker READER IMAGE VIEW|- OUT.json          (used by run and guest; one reader, one image)

As root in WSL. Needs qemu-img, /dev/fuse, ntfs-3g and The Sleuth Kit of /opt/corpus/tools (env NTFS3G_DIR, NTFS_READERS) and a Python with pyfsntfs
(--pyfsntfs). --store is the folder of the .vhdx images, --work a folder on the Linux side for the raw copies. Results go to
.corpus-work/ntfs/fix2/outside/<slug>/<reader>.json|.log, state.json and info.txt. Readers: records (our own), sleuthkit, libfsntfs, ntfs-3g (read-only mount).
ntfs3 (read-only mount) has its own command, since the WSL kernel has no ntfs3 driver: it runs in the corpus' build VM (vm-run.sh, kernel 7.3-ntfs of
machines/host/build-ntfs3-kernel.sh), many images in one boot, each a fresh sparse copy on a virtio disk. It writes <slug>/ntfs3.json|.log|.state.json.
An image over its time limit ends the boot (the VM's process group is killed) and the rest go on in a new one. Each reader has a time and a memory limit and runs in its own process group, which is killed
when over time. Exit code 1 when an image could not be prepared, a reader changed a copy, or a mount could not be undone."""
import argparse
import hashlib
import json
import os
import resource
import shutil
import signal
import struct
import subprocess
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SERVER = HERE.parent / "machines" / "server"
OUT = REPO / ".corpus-work" / "ntfs" / "fix2" / "outside"
READS = REPO / ".corpus-work" / "ntfs" / "p2" / "reads"
IMAGES = REPO / "images" / "ntfs"
NTFS3G = Path(os.environ.get("NTFS3G_DIR", "/opt/corpus/tools/ntfs-3g-2026.12.17"))
os.environ.setdefault("NTFS_READERS", "/opt/corpus/tools/sleuthkit-4.15.0/bin")
READERS = ("records", "sleuthkit", "libfsntfs", "ntfs-3g")
SECONDS, MEMORY, LONG_MEMORY = 60, 4 << 30, 14 << 30
sys.path.insert(0, str(SERVER))
import compare  # noqa: E402
sys.path.insert(1, str(REPO / "tools" / "corpus" / "common"))
import fixturelib  # noqa: E402


# ---- one reader, one image ----

STREAMS = "-streams"    # beside the mount point: the same volume with streams_interface=windows


def ntfs3g_walk(top, view):
    """What a mount of ntfs-3g (streams_interface=xattr) shows, by the names of a view."""
    out = {}

    def attribute(p, name):
        return os.getxattr(p, name, follow_symlinks=False)

    def stream(p, name):
        """A named stream. The xattr interface stops at 64 KiB; a larger one is read as file:name on the second mount, beside this one."""
        try:
            return attribute(p, "user." + name)
        except OSError as e:
            if e.errno not in (7, 34):  # E2BIG, ERANGE
                raise
            with open(str(top) + STREAMS + p[len(str(top)):] + ":" + name, "rb") as f:
                return f.read()

    def walk(p, path):
        s = os.lstat(p)
        kind = {0o040000: "dir", 0o120000: "symlink"}.get(s.st_mode & 0o170000, "file")
        x = {"record": s.st_ino, "nlink": s.st_nlink, "type": kind, "size": s.st_size, "streams": {}}

        def get(field, name, f):
            try:
                x[field] = f(attribute(p, name))
            except OSError as e:
                if e.errno != 61:  # ENODATA: the object has none
                    x.setdefault("refused", {})[name] = e.strerror
            except (struct.error, IndexError, ValueError) as e:
                x.setdefault("refused", {})[name] = f"bad value: {e}"

        get("attributes", "system.ntfs_attrib", lambda b: compare.windows_flags(struct.unpack("=I", b[:4])[0]))
        get("sd", "system.ntfs_acl", compare.security)
        get("times", "system.ntfs_times", lambda b: struct.unpack("<4Q", b[:32]))
        if "times" in x:
            x["btime"], x["mtime"], x["atime"], x["ctime"] = x.pop("times")
        get("object_id", "system.ntfs_object_id", lambda b: b.ljust(64, b"\0").hex())
        get("short", "system.ntfs_dos_name", lambda b: b.decode("utf-8", "surrogateescape").rstrip("\0"))
        get("reparse", "system.ntfs_reparse_data", lambda d: d)
        if "reparse" in x:
            d = x.pop("reparse")
            x["tag"] = compare.tag(struct.unpack_from("<I", d)[0])
            x["reparse"] = d[8:8 + struct.unpack_from("<H", d, 4)[0] + 16 * (not d[3] & 0x80)].hex()
            del x["type"]

        def eas(d):
            found, g = {}, 0
            while g + 8 <= len(d):
                nxt, _, nl, vl = struct.unpack_from("<IBBH", d, g)
                found[d[g + 8:g + 8 + nl].decode("latin-1").upper()] = hashlib.sha256(d[g + 9 + nl:g + 9 + nl + vl]).hexdigest()
                if not nxt:
                    break
                g += nxt
            return found
        x["eas"] = {}
        get("eas", "system.ntfs_ea", eas)
        holes = view.get(path, {}).get("holes", {})
        try:
            for n in os.listxattr(p, follow_symlinks=False):
                if n.startswith("user."):
                    try:
                        b = stream(p, n[5:])
                        x["streams"][n[5:]] = [len(b), compare.digest(b, holes.get(n[5:]))]
                    except OSError as e:
                        x["streams"][n[5:]] = [None, "error: " + e.strerror]
        except OSError as e:
            x.setdefault("refused", {})["listxattr"] = e.strerror
        if x.get("type") != "file":
            x.pop("size", None)
        if x.get("type") == "file":
            try:
                h, at, size = hashlib.sha256(), 0, s.st_size
                gaps = holes.get("", [])
                with open(p, "rb") as f:
                    bad = None
                    while True:
                        if size >= 1 << 36:          # of a file of terabytes only what is no hole in the view is read
                            at = next((o + n for o, n in gaps if o <= at < o + n), at)
                            f.seek(at)
                        b = f.read(1 << 20)
                        if not b:
                            break
                        m, last = memoryview(b), 0
                        for o, n in gaps:
                            a, z = max(o - at, 0), min(o + n - at, len(b))
                            if a < z:
                                h.update(m[last:a])
                                if any(m[a:z]):
                                    bad = "a hole at %d is not zero" % o
                                last = z
                        h.update(m[last:])
                        at += len(b)
                x["content"] = bad or ("ends at %d" % at if at < size else h.hexdigest())
            except OSError as e:
                x["content"] = "error: " + e.strerror
        if x.get("type") == "dir":
            try:
                names = os.listdir(p)
            except OSError as e:
                names, x["content"] = [], "error: " + e.strerror
            for n in names:
                q = path.rstrip("/") + "/" + n
                try:
                    walk(p + "/" + n, q)
                except OSError as e:
                    out[q] = {"error": e.strerror}
        out[path] = x

    walk(top, "/")
    return {k: x for k, x in out.items() if not compare.system(x.get("record", 99), k)}


def worker(reader, image, view_path, out):
    view = {} if view_path == "-" else {k: compare.through(x, reader) for k, x in compare.view(view_path)[1].items()}
    try:
        if reader == "ntfs3":
            entries, facts = compare.mounted(image, view), {}
        elif reader == "ntfs-3g":
            entries, facts = ntfs3g_walk(image, view), {}
        else:
            entries = getattr(compare, reader)(image, view)
            facts = entries.pop("", {}) if reader in ("records", "libfsntfs") else compare.volume(image) if reader == "sleuthkit" else {}
        if isinstance(entries.get("error"), str):
            result = {"reader": reader, "refuses": entries["error"][:400] or "no message"}
        else:
            result = {"reader": reader, "entries": entries, "volume": facts}
    except MemoryError:
        result = {"reader": reader, "refuses": "over the memory limit"}
    except subprocess.TimeoutExpired as e:
        result = {"reader": reader, "hangs": f"{os.path.basename(e.cmd[0])} over {e.timeout} s"}
    except Exception as e:  # noqa: BLE001  whatever a broken image makes a reader raise is what the reader did
        traceback.print_exc()
        result = {"reader": reader, "refuses": f"{type(e).__name__}: {str(e)[:300]}"}
    with open(out, "w", encoding="utf-8", errors="surrogatepass") as f:
        json.dump(result, f, indent=0)


# ---- the run ----

def limited(memory):
    def f():
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    return f


def start(command, log, memory):
    return subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, preexec_fn=limited(memory))


def stop(p):
    """Kill the process group that start() made, by the id of its leader."""
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        p.wait(timeout=20)
        return True
    except subprocess.TimeoutExpired:
        return False


def is_mounted(path):
    return any(l.split()[1] == str(path) for l in open("/proc/mounts", errors="replace"))


def read_one(reader, python, image, view, out, seconds, memory):
    out.unlink(missing_ok=True)
    log_path = out.with_suffix(".log")
    mount, daemon, note, second = None, None, None, None
    with log_path.open("wb") as log:
        clock = time.monotonic()
        source = image
        if reader == "ntfs-3g":
            mount = image.parent / "mnt"
            mount.mkdir(exist_ok=True)
            daemon = start([str(NTFS3G / "bin" / "ntfs-3g"), "-o", "ro,no_detach,streams_interface=xattr", str(image), str(mount)], log, memory)
            while not is_mounted(mount) and daemon.poll() is None and time.monotonic() - clock < seconds:
                time.sleep(0.05)
            source = mount
            if is_mounted(mount):
                beside = Path(str(mount) + STREAMS)
                beside.mkdir(exist_ok=True)
                second = beside, start([str(NTFS3G / "bin" / "ntfs-3g"), "-o", "ro,no_detach,streams_interface=windows", str(image), str(beside)], log, memory)
                while not is_mounted(beside) and second[1].poll() is None and time.monotonic() - clock < seconds:
                    time.sleep(0.05)
        result = None
        if reader == "ntfs-3g" and not is_mounted(mount):
            if daemon.poll() is None:
                result = {"reader": reader, "hangs": f"the mount over {seconds} s"}
            else:
                log.flush()
                said = log_path.read_text(errors="replace").strip().splitlines()
                result = {"reader": reader, "refuses": f"mount, exit {daemon.returncode}: " + " / ".join(said[:4])[:400]}
        else:
            p = start([python, str(Path(__file__).resolve()), "worker", reader, str(source), view, str(out)], log, memory)
            try:
                p.wait(timeout=max(1, seconds - (time.monotonic() - clock)))
                if not out.is_file():
                    result = {"reader": reader, "refuses": f"the reader ended with {p.returncode} and no result"}
            except subprocess.TimeoutExpired:
                result = {"reader": reader, "hangs": f"over {seconds} s"}
            if not stop(p):
                note = "the reader did not die"
        if second:
            if is_mounted(second[0]):
                subprocess.run(["umount", "-l", str(second[0])], timeout=20, capture_output=True)
            if not stop(second[1]):
                note = "ntfs-3g did not die"
        if daemon:
            died = daemon.poll()
            if is_mounted(mount):
                try:
                    subprocess.run(["umount", str(mount)], timeout=20, capture_output=True)
                except subprocess.TimeoutExpired:
                    pass
            if not stop(daemon):
                note = "ntfs-3g did not die"
            if is_mounted(mount):
                subprocess.run(["umount", "-l", str(mount)], timeout=20, capture_output=True)
            if is_mounted(mount):
                sys.exit(f"{mount} is still mounted")
            if died is not None and result is None:
                note = f"ntfs-3g ended by itself with {died}"
    if result:
        out.write_text(json.dumps(result), encoding="utf-8")
    got = json.loads(out.read_text(encoding="utf-8", errors="surrogatepass"))
    got["seconds"] = round(time.monotonic() - clock, 1)
    if note:
        got["note"] = note
    out.write_text(json.dumps(got, indent=0), encoding="utf-8", errors="surrogatepass")
    return "hangs" if "hangs" in got else "refuses" if "refuses" in got else "read"


def said(command, image, seconds=30):
    try:
        r = subprocess.run([*command, str(image)], capture_output=True, timeout=seconds, preexec_fn=limited(MEMORY))
        return f"exit {r.returncode}\n" + (r.stdout + r.stderr).decode("utf-8", "replace")[:3000]
    except subprocess.TimeoutExpired:
        return f"over {seconds} s"


def sha(path):
    return fixturelib.sha256_disk(path)


def run(o):
    slugs = sorted(f.name[:-len(".manifest.json")] for f in IMAGES.glob("*.manifest.json"))
    long = dict((a.split("=")[0], int(a.split("=")[1])) for a in o.long)
    if o.skip_long:
        slugs = [s for s in slugs if s not in long]
    if o.part:
        i, n = map(int, o.part.split("/"))
        slugs = slugs[i - 1::n]
    if o.only:
        slugs = [s for s in slugs if s in o.only]
    work = Path(o.work)
    work.mkdir(parents=True, exist_ok=True)
    bad = 0
    for slug in slugs:
        folder = OUT / slug
        folder.mkdir(parents=True, exist_ok=True)
        image = work / f"{slug}.img"
        state = {"slug": slug}
        try:
            manifest = json.loads((IMAGES / f"{slug}.manifest.json").read_text(encoding="utf-8"))
            entry = manifest["images"][0]
            stored = Path(o.store) / entry["file"]
            state["stored_sha256"] = sha(stored)
            if state["stored_sha256"] != entry["sha256"]:
                raise ValueError("the stored file does not have the manifest's hash")
            subprocess.run(["qemu-img", "convert", "-O", "raw", str(stored), str(image)], check=True, timeout=300, capture_output=True)
            before = state["raw_sha256"] = sha(image)
            view = READS / slug / "view.jsonl"
            view = str(view) if view.is_file() else "-"
            seconds = long.get(slug, SECONDS)
            state["seconds_limit"] = seconds
            memory = LONG_MEMORY if slug in long else MEMORY
            for reader in READERS:
                python = o.pyfsntfs if reader == "libfsntfs" else sys.executable
                state[reader] = read_one(reader, python, image, view, folder / f"{reader}.json", seconds, memory)
                if sha(image) != before:
                    raise ValueError(f"{reader} changed the copy")
            info = [("fsstat", [os.path.join(os.environ["NTFS_READERS"], "fsstat"), "-f", "ntfs"]),
                    ("fsntfsinfo", [str(Path(o.fsntfsinfo))]), ("ntfsinfo -m", [str(NTFS3G / "bin" / "ntfsinfo"), "-m", "-f"])]
            (folder / "info.txt").write_text("".join(f"== {name}\n{said(c, image)}\n" for name, c in info), encoding="utf-8", errors="replace")
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
            state["failed"] = f"{type(e).__name__}: {e}"[:400]
            bad += 1
        finally:
            image.unlink(missing_ok=True)
        (folder / "state.json").write_text(json.dumps(state, indent=1), encoding="utf-8")
        print(slug, " ".join(f"{r}={state[r]}" for r in READERS if r in state), state.get("failed", ""), flush=True)
    print(f"{len(slugs)} image(s), {bad} failed")
    return 1 if bad else 0


# ---- ntfs3, in the build VM ----

VM_RUN = REPO / ".claude" / "skills" / "corpus-base-setup" / "scripts" / "vm" / "vm-run.sh"
KERNEL = "7.3-ntfs"
BATCH = 24                  # images of one boot
BOOT_SECONDS, SPARE = 180, 45   # for the boot; beside an image's own limit for stopping its reader and unmounting


def disk_name(i):
    return "vd" + ("" if i < 26 else chr(97 + i // 26 - 1)) + chr(97 + i % 26)


def tainted():
    return Path("/proc/sys/kernel/tainted").read_text().strip()


def guest(spec_path):
    job = Path(spec_path).parent
    subprocess.run(["mount", "-t", "tmpfs", "none", "/tmp"], capture_output=True)
    mount = Path("/tmp/v")
    mount.mkdir(exist_ok=True)
    items = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    if not all(os.path.exists("/dev/" + disk_name(n)) for n in range(len(items))):
        # the VM's init.sh leaves a /dev with the first four disks only (vmjob.py device_nodes)
        subprocess.run(["mount", "-t", "devtmpfs", "dev", "/dev"], check=True, capture_output=True)
    for n in range(len(items)):
        if not os.path.exists("/dev/" + disk_name(n)):
            sys.exit(f"the VM has no /dev/{disk_name(n)}")
    for n, item in enumerate(items):
        out, log_path, seconds = job / f"{item['slug']}.json", job / f"{item['slug']}.log", item["seconds"]
        (job / "current").write_text(str(n))
        subprocess.run(["dmesg", "-C"], capture_output=True)
        taint, result, note, ended = tainted(), None, None, False
        with log_path.open("wb") as log:
            clock = time.monotonic()
            m = start(["mount", "-t", "ntfs3", "-o", "ro,iocharset=utf8", "/dev/" + disk_name(n), str(mount)], log, item["memory"])
            try:
                m.wait(timeout=seconds)
            except subprocess.TimeoutExpired:
                result = {"reader": "ntfs3", "hangs": f"the mount over {seconds} s"}
                ended = not stop(m)
            if result is None and not is_mounted(mount):
                said = subprocess.run(["dmesg"], capture_output=True, text=True, errors="replace").stdout
                said = [x.split("] ", 1)[-1] for x in said.splitlines() if "ntfs3" in x]
                result = {"reader": "ntfs3", "refuses": f"mount, exit {m.returncode}: " + " / ".join(said[:4])[:400]}
            if result is None:
                p = start([sys.executable, str(Path(__file__).resolve()), "worker", "ntfs3", str(mount), item["view"], str(out)], log, item["memory"])
                try:
                    p.wait(timeout=max(1, seconds - (time.monotonic() - clock)))
                    if not out.is_file():
                        result = {"reader": "ntfs3", "refuses": f"the reader ended with {p.returncode} and no result"}
                except subprocess.TimeoutExpired:
                    result = {"reader": "ntfs3", "hangs": f"over {seconds} s"}
                if not stop(p):
                    note, ended = "the reader did not die", True
        said = subprocess.run(["dmesg"], capture_output=True, text=True, errors="replace").stdout
        with log_path.open("a", encoding="utf-8", errors="replace") as log:
            log.write("== dmesg\n" + "\n".join(said.splitlines()[-200:]) + "\n")
        if tainted() != taint:
            note, ended = f"the kernel is tainted ({taint} before, {tainted()} after)", True
        if is_mounted(mount) and not ended:
            try:
                subprocess.run(["umount", str(mount)], timeout=30, capture_output=True)
            except subprocess.TimeoutExpired:
                pass
            if is_mounted(mount):
                note, ended = "the volume could not be unmounted", True
        if result is None:
            result = json.loads(out.read_text(encoding="utf-8", errors="surrogatepass"))
        result["seconds"] = round(time.monotonic() - clock, 1)
        if note:
            result["note"] = note
        out.write_text(json.dumps(result, indent=0), encoding="utf-8", errors="surrogatepass")
        with (job / "done").open("a") as f:
            f.write(item["slug"] + "\n")
        if ended:       # the kernel is not to be trusted: the rest in a new boot
            break
    return 0


def sector_size(image, view):
    if view != "-":
        size = json.loads(Path(view).read_text(encoding="utf-8-sig").split("\n", 1)[0])["volume"].get("sector_size")
    else:
        with open(image, "rb") as f:
            size = struct.unpack_from("<H", f.read(512), 11)[0]
    return 4096 if size == 4096 else 512


def boot(items, job):
    """One boot of the VM over items; returns (slugs done, the slug it stopped at or None, what happened there)."""
    job.mkdir(parents=True)
    spec = [{k: x[k] for k in ("slug", "view", "seconds", "memory")} for x in items]
    (job / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    disks = [w for x in items for w in ("--sector-size", str(x["sector"]), "--disk", str(x["disk"]))]
    command = ["sh", str(VM_RUN), "--kernel", KERNEL, "--mem", "4G", "--job-dir", str(job), *disks,
               "--", "python3", str(Path(__file__).resolve()), "guest", "/job/spec.json"]
    with (job / "vm-run.log").open("wb") as log:
        p = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        current, since, over = None, time.monotonic(), False
        try:
            while p.poll() is None:
                time.sleep(0.5)
                now = (job / "current").read_text() if (job / "current").is_file() else ""
                if now and now != current:
                    current, since = now, time.monotonic()
                limit = items[int(current)]["seconds"] + SPARE if current else BOOT_SECONDS
                if time.monotonic() - since > limit:
                    over = True
                    break
        finally:
            if p.poll() is None and not stop(p):
                sys.exit(f"the VM of process {p.pid} did not die")
    done = (job / "done").read_text().split() if (job / "done").is_file() else []
    if len(done) == len(items):
        return done, None, None
    if current is None:
        sys.exit(f"the VM did not start on the images: {(job / 'vm-run.log').read_text(errors='replace')[-500:]}")
    at = items[int(current)]["slug"]
    if at in done:          # the guest ended the boot after a finished image
        return done, None, None
    console = (job / "console.log").read_text(errors="replace") if (job / "console.log").is_file() else ""
    bug = next((x.split("] ", 1)[-1].strip() for x in console.splitlines() if "BUG:" in x or "Kernel panic" in x), "")
    said = "the VM stopped answering (over the time limit)" if over else "the VM ended while it read the volume"
    return done, at, {"hangs" if over else "refuses": said + (f": {bug}" if bug else "")}


def ntfs3(o):
    slugs = sorted(f.name[:-len(".manifest.json")] for f in IMAGES.glob("*.manifest.json"))
    if o.only:
        slugs = [s for s in slugs if s in o.only]
    long = dict((a.split("=")[0], int(a.split("=")[1])) for a in o.long)
    work = Path(o.work)
    work.mkdir(parents=True, exist_ok=True)
    bad, todo, boots = 0, slugs, 0
    while todo:
        items, states = [], {}
        for slug in todo[:BATCH]:
            (OUT / slug).mkdir(parents=True, exist_ok=True)
            state = states[slug] = {"slug": slug, "kernel": KERNEL}
            disk = work / f"{slug}.img"
            try:
                entry = json.loads((IMAGES / f"{slug}.manifest.json").read_text(encoding="utf-8"))["images"][0]
                stored = Path(o.store) / entry["file"]
                state["stored_sha256"] = sha(stored)
                if state["stored_sha256"] != entry["sha256"]:
                    raise ValueError("the stored file does not have the manifest's hash")
                disk.unlink(missing_ok=True)
                subprocess.run(["qemu-img", "convert", "-O", "raw", str(stored), str(disk)], check=True, timeout=300, capture_output=True)
                state["raw_sha256"] = sha(disk)
                size = disk.stat().st_size
                if size % 4096:     # zeros at the end up to a whole number of 4096 bytes, which no reader looks at
                    os.truncate(disk, size + 4096 - size % 4096)
                view = READS / slug / "view.jsonl"
                view = str(view) if view.is_file() else "-"
                items.append({"slug": slug, "disk": disk, "view": view, "sector": sector_size(disk, view), "size": size,
                              "before": sha(disk), "seconds": long.get(slug, SECONDS), "memory": LONG_MEMORY if slug in long else MEMORY})
                state["seconds_limit"] = long.get(slug, SECONDS)
            except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
                state["failed"] = f"{type(e).__name__}: {e}"[:400]
                (OUT / slug / "ntfs3.state.json").write_text(json.dumps(state, indent=1), encoding="utf-8")
                bad += 1
        todo = todo[BATCH:]
        if not items:
            continue
        boots += 1
        job = work / f"job{boots}"
        shutil.rmtree(job, ignore_errors=True)
        done, at, what = boot(items, job)
        again = []
        for x in items:
            slug, state, folder = x["slug"], states[x["slug"]], OUT / x["slug"]
            if slug not in done and slug != at:
                again.append(slug)
            else:
                got = json.loads((job / f"{slug}.json").read_text(encoding="utf-8", errors="surrogatepass")) if slug in done else {"reader": "ntfs3", **what}
                (folder / "ntfs3.json").write_text(json.dumps(got, indent=0), encoding="utf-8", errors="surrogatepass")
                log = (job / f"{slug}.log").read_bytes() if (job / f"{slug}.log").is_file() else b""
                if slug == at and (job / "console.log").is_file():
                    log += b"== console\n" + (job / "console.log").read_bytes()[-20000:]
                (folder / "ntfs3.log").write_bytes(log)
                state["ntfs3"] = "hangs" if "hangs" in got else "refuses" if "refuses" in got else "read"
                if sha(x["disk"]) != x["before"]:
                    state["failed"] = "ntfs3 changed the copy"
                    bad += 1
                (folder / "ntfs3.state.json").write_text(json.dumps(state, indent=1), encoding="utf-8")
                print(slug, state["ntfs3"], got.get("seconds", ""), got.get("note", ""), state.get("failed", ""), flush=True)
            x["disk"].unlink(missing_ok=True)
        todo = again + todo
    print(f"{len(slugs)} image(s), {boots} boot(s), {bad} failed")
    return 1 if bad else 0


def main():
    if sys.argv[1] == "worker":
        worker(*sys.argv[2:6])
        return 0
    if sys.argv[1] == "guest":
        return guest(sys.argv[2])
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["run", "ntfs3"])
    p.add_argument("--store", required=True)
    p.add_argument("--work", required=True)
    p.add_argument("--pyfsntfs", help="needed by run")
    p.add_argument("--fsntfsinfo", default="/opt/corpus/tools/libfsntfs-20260827/bin/fsntfsinfo")
    p.add_argument("--part")
    p.add_argument("--only", action="append")
    p.add_argument("--long", action="append", default=[])
    p.add_argument("--skip-long", action="store_true", help="leave out the images named by --long")
    o = p.parse_args()
    if o.command == "ntfs3":
        return ntfs3(o)
    if not o.pyfsntfs:
        p.error("run needs --pyfsntfs")
    return run(o)


if __name__ == "__main__":
    sys.exit(main())
