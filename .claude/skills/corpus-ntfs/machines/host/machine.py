"""The old Windows machines: installs them once and runs jobs on throwaway copies. QEMU without a window or a network.

  machine.py prepare nt4|w2k [--key N]     makes the setup disk from the disc, the answer file and the N-th key of Keys.txt
  machine.py install nt4|w2k               installs from it; the result is the base disk, kept read-only
  machine.py try-keys w2k [--key N]        installs with each key of Keys.txt from the N-th on, once each, until setup takes one
  machine.py run JOB [--base-image FILE] [--jobs FOLDER]
                                           runs jobs/JOB.job (or FOLDER/JOB.job) on a copy of the base disk, takes the image out, checks it;
                                           the machine is the word nt4 or w2k in JOB
  machine.py check RUN_FOLDER              the outside checks again on a finished run
  machine.py show nt4|w2k                  what is there

Run in WSL as root. LAB (default: the first ntfs-lab in a home folder under /home, else ~/ntfs-lab) holds the disks, which
contain Windows and the key: never copy them into git. Texts that leave the machines have the keys blanked.
MEDIA defaults to media/windows two folders above the repository (CORPUS_FIXTURES names that folder), FREEDOS to
freedos/1.4 in the source cache (CORPUS_SRC, else .cache/corpus-src of this user or of a Windows user).
"""
import argparse, glob, hashlib, json, os, re, shutil, socket, struct, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); TOP = os.path.dirname(HERE)
FIXTURES = os.environ.get("CORPUS_FIXTURES") or os.path.abspath(os.path.join(HERE, *[".."] * 7))
SOURCES = os.environ.get("CORPUS_SRC") or next((p for h in [os.path.expanduser("~")] + sorted(glob.glob("/mnt/c/Users/*"))
                                                if os.path.isdir(p := h + "/.cache/corpus-src")), os.path.expanduser("~/.cache/corpus-src"))
LAB = os.environ.get("LAB") or next(iter(sorted(glob.glob("/home/*/ntfs-lab"))), os.path.expanduser("~/ntfs-lab"))
MEDIA = os.environ.get("MEDIA") or os.path.join(FIXTURES, "media", "windows")
FREEDOS = os.environ.get("FREEDOS") or os.path.join(SOURCES, "freedos", "1.4")
READERS = os.environ.get("NTFS_READERS") or os.path.join(LAB, "readers", "bin")
PYTHON = os.path.join(LAB, "pyenv", "bin", "python")        # the one with pyfsntfs, for the checks
os.environ.update(MTOOLS_SKIP_CHECK="1", PATH="/opt/corpus/tools/mtools-4.0.50/bin:/opt/corpus/tools/dosfstools-4.2/sbin:/usr/sbin:/usr/bin:/sbin:/bin")
SEC, TRACK = 512, 63
OS = {
    # NT 4.0 on a pentium3: STOP 0x1E in hal.dll at the first start from its own disk; with the
    # cirrus card it hangs on an empty screen before any service starts, as soon as setup has installed that card's driver
    # disk and partition in cylinders of 255 heads; a disk above 4.2 GB makes the BIOS use 255 heads too
    "nt4": dict(disc="nt4-sp1-en/winnt40wks_sp1_en.iso", heading="NT 4.0 Workstation", key=r"\d{3}-\d{7}", disk=600, part=127, fat=16, type=6, memory=128, cpu="pentium", vga="std", extra=[], clock="1999-06-01T12:00:00"),
    "w2k": dict(disc="Windows 2000 Professional.ISO", heading="Windows 2000 Professional", key=r"(?:[A-Z0-9]{5}-){4}[A-Z0-9]{5}", disk=600, part=510, fat=32, type=0x0C, memory=256, cpu="pentium3", vga="cirrus", extra=["-win2k-hack"], clock="2001-06-01T12:00:00"),
}
INSTALL_LIMIT, QUIET, STAGES = 90 * 60, 5 * 60, 7
# volume size of a job in sectors-per-512K cylinders of 16 heads, as the BIOS sees a small disk
SIZES = {"nt4-4k": 16, "nt4-4k-idle": 16}


def run(*c, **k):
    r = subprocess.run([str(x) for x in c], capture_output=True, **k)
    if r.returncode: sys.exit("failed: %s\n%s" % (" ".join(map(str, c)), r.stderr.decode("latin-1")[-800:]))
    return r.stdout


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while (b := f.read(1 << 22)): h.update(b)
    return h.hexdigest()


def note(d, text):
    line = time.strftime("%H:%M:%S ") + text; print(line, flush=True)
    with open(os.path.join(d, "host.log"), "a") as f: f.write(line + "\n")


# ---- keys: read when needed, never shown ----
def keys(which=None):
    path, out, now = os.path.join(MEDIA, "Keys.txt"), {}, None
    if not os.path.exists(path): return [] if which else {}
    for line in open(path, encoding="utf-8-sig", errors="replace").read().splitlines():
        if line.strip().endswith(":"): now = line.strip()[:-1]
        elif line.strip(): out.setdefault(now, []).append(line.strip())
    if which: return [k for k in out.get(OS[which]["heading"], []) if re.fullmatch(OS[which]["key"], k)]
    return out


def untried(name, first):
    """The numbers of the keys not tried yet, each key once. Which were tried is kept as hashes beside the disks."""
    path = os.path.join(LAB, name, "tried"); seen, out = set(open(path).read().split()) if os.path.exists(path) else set(), []
    for n, k in enumerate(keys(name), 1):
        h = hashlib.sha256(k.encode()).hexdigest()
        if n >= first and h not in seen: seen.add(h); out.append(n)
    return out


def mark_tried(name, number):
    with open(os.path.join(LAB, name, "tried"), "a") as f: f.write(hashlib.sha256(keys(name)[number - 1].encode()).hexdigest() + "\n")


def blank(text):
    forms = {f for l in keys().values() for k in l for f in (k, k.replace("-", ""), *(p for p in k.split("-") if len(p) >= 7))}
    for f in sorted(forms, key=len, reverse=True): text = re.sub(re.escape(f), "<key>", text, flags=re.I)
    return text


# ---- disks ----
def chs(lba, heads):
    c, r = divmod(lba, heads * TRACK); h, s = divmod(r, TRACK)
    if c > 1023: c, h, s = 1023, heads - 1, TRACK - 1
    return bytes([h, s + 1 | c >> 2 & 0xC0, c & 255])


def make_disk(path, sectors, part_end, kind, signature, heads, active=False, code=b""):
    m = bytearray(512); m[:len(code)] = code; struct.pack_into("<I", m, 0x1B8, signature)
    n = part_end - TRACK; m[446:462] = bytes([0x80 * active]) + chs(TRACK, heads) + bytes([kind]) + chs(part_end - 1, heads) + struct.pack("<II", TRACK, n); m[510:] = b"\x55\xAA"
    with open(path, "wb") as f: f.write(m); f.truncate(sectors * SEC)
    return n


def make_fat(path, n, fat, heads, label, cluster=None):
    run("mkfs.fat", "-F", fat, "-h", TRACK, "-g", "%d/%d" % (heads, TRACK), "-n", label, *(["-s", cluster] if cluster else []), "--offset", TRACK, path, n // 2)


def at(path): return "%s@@%d" % (path, TRACK * SEC)


def put(disk, src, dst): run("mcopy", "-o", "-Q", "-s", "-i", disk, *(src if isinstance(src, list) else [src]), "::" + dst)


def get(disk, src):
    r = subprocess.run(["mcopy", "-n", "-i", disk, "::" + src, "-"], capture_output=True); return r.stdout if r.returncode == 0 else None


def text(disk, name, content):
    subprocess.run(["mcopy", "-o", "-i", disk, "-", "::" + name], input=content.replace("\r", "").replace("\n", "\r\n").encode("latin-1"), check=True)


def template(name): return open(os.path.join(TOP, "answer", name), encoding="latin-1").read()


def mbr_code():
    """The MBR program of FreeDOS: starts the active partition."""
    return open(os.path.join(FREEDOS, "lite", "FD14LITE.img"), "rb").read(440)


def dos_floppy(path):
    lite, tmp = os.path.join(FREEDOS, "lite", "FD14LITE.img") + "@@32256", path + ".files"
    shutil.copy(os.path.join(FREEDOS, "floppy", "144m", "x86BOOT.img"), path); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    run("mdel", "-i", path, "::/FDCONFIG.SYS", "::/FDAUTO.BAT", "::/SETUP.BAT")
    for f in ("himemx.exe", "lbacache.com", "fdapm.com", "command.com", "sys.com"): run("mcopy", "-n", "-i", lite, "::/freedos/bin/" + f, tmp); put(path, os.path.join(tmp, f), "/" + f.upper())
    for f, n in (("dos-config.sys", "/FDCONFIG.SYS"), ("dos-autoexec.bat", "/AUTOEXEC.BAT")): text(path, n, open(os.path.join(HERE, f)).read())
    shutil.rmtree(tmp)


# ---- one start of a machine ----
class Machine:
    def __init__(self, folder, args, serial):
        self.d, self.serial, self.sock = folder, serial, os.path.join(folder, "qmp"); open(serial, "ab").close()
        if os.path.exists(self.sock): os.remove(self.sock)
        self.err = open(os.path.join(folder, "qemu.err"), "ab")
        self.p = subprocess.Popen(["qemu-system-i386", "-nodefaults", "-display", "none", "-nic", "none", "-no-reboot", "-qmp", "unix:%s,server=on,wait=off" % self.sock, "-chardev", "file,id=s,append=on,path=" + serial, "-serial", "chardev:s"] + [str(a) for a in args], stdin=subprocess.DEVNULL, stdout=self.err, stderr=self.err)
        self.q = None
        for _ in range(100):
            if self.p.poll() is not None: break
            try: self.q = socket.socket(socket.AF_UNIX); self.q.connect(self.sock); self.q.settimeout(20); self.r = self.q.makefile("r"); self.r.readline(); self.ask("qmp_capabilities"); break
            except OSError: time.sleep(0.1)

    def ask(self, what, **a):
        try:
            self.q.sendall((json.dumps({"execute": what, "arguments": a}) + "\n").encode())
            while True:
                m = json.loads(self.r.readline() or "{}")
                if "return" in m or "error" in m or not m: return m.get("return")
        except (OSError, ValueError, AttributeError): return None

    def activity(self):
        s = self.ask("query-blockstats") or []; return sum(x["stats"][k] for x in s for k in ("rd_operations", "wr_operations"))

    def screenshot(self, name):
        p = os.path.join(self.d, name + ".png"); self.ask("screendump", filename=p, format="png"); time.sleep(1); return p if os.path.exists(p) else "no screenshot"

    def shows(self, reference):
        """Whether the screen is nearly the reference picture, which may differ in the key it shows. Nobody sees either."""
        from PIL import Image, ImageChops
        p = os.path.join(self.d, "look.png")
        if os.path.exists(p): os.remove(p)
        self.ask("screendump", filename=p, format="png")
        try: a, b = Image.open(p).convert("RGB"), Image.open(reference).convert("RGB")
        except (OSError, SyntaxError): return False
        finally:
            if os.path.exists(p): os.remove(p)
        return a.size == b.size and ImageChops.difference(a, b).convert("L").point(lambda v: v > 0 and 1).histogram()[1] < 0.02 * a.size[0] * a.size[1]

    def end(self):
        if self.p.poll() is None:
            self.ask("quit")
            try: self.p.wait(20)
            except subprocess.TimeoutExpired: self.p.kill(); self.p.wait()
        self.err.close(); return self.p.returncode


def lines(serial, start=0):
    with open(serial, "rb") as f: f.seek(start); return f.read().decode("latin-1").replace("\r", "").split("\n")


def machine_args(o, disks, cds=(), floppy=None, boot="c"):
    a = ["-M", "pc,hpet=off", "-cpu", os.environ.get("CPU", o["cpu"]), "-m", o["memory"], "-vga", o["vga"], "-rtc", "base=" + o["clock"], "-boot", "order=" + boot] + o["extra"]
    a += ["-accel", os.environ.get("ACCEL", "kvm")]
    # IDE: 0.0 system, 0.1 log, 1.1 target; 1.0 the CD drive
    for (bus, unit), (path, fmt) in zip(((0, 0), (0, 1), (1, 1)), disks):
        a += ["-drive", "if=none,id=d%d%d,format=%s,file=%s" % (bus, unit, fmt, path), "-device", "ide-hd,bus=ide.%d,unit=%d,drive=d%d%d,bios-chs-trans=lba" % (bus, unit, bus, unit)]
    for path in cds: a += ["-drive", "if=none,id=cd,media=cdrom,readonly=on,format=raw,file=" + path, "-device", "ide-cd,bus=ide.1,unit=0,drive=cd"]
    if floppy: a += ["-drive", "if=floppy,format=raw,file=" + floppy]
    return a


# ---- preparation ----
def prepare(name, number, source=None, key=None):
    o = OS[name]; d = os.path.join(LAB, name); os.makedirs(d, exist_ok=True); os.chmod(d, 0o700)
    if glob.glob(d + "/base.raw"): sys.exit("there is a base disk already; move it away first: " + d)
    if key is None:
        k = keys(name)
        if len(k) < number: sys.exit("Keys.txt has %d keys of the right form under '%s'" % (len(k), o["heading"]))
        key = k[number - 1]
    open(os.path.join(d, "host.log"), "w").close()      # it says which key by number; install goes on in it
    disk = os.path.join(d, "setup.raw"); n = make_disk(disk, o["disk"] * 255 * TRACK, o["part"] * 255 * TRACK, o["type"], 0x53595331 if name == "nt4" else 0x53595332, 255, name == "nt4", mbr_code())
    make_fat(disk, n, o["fat"], 255, "SYSTEM", 32 if o["fat"] == 16 else 8); fs = at(disk)
    run("mmd", "-i", fs, "::/HOST"); put(fs, os.path.join(LAB, "build", "job.exe"), "/HOST/JOB.EXE")
    text(fs, "/HOST/INSTALL.CMD", template("install.cmd")); text(fs, "/HOST/SERVICE.REG", template("service.reg"))
    if name == "nt4":
        if source is None:
            source = os.path.join(d, "disc"); shutil.rmtree(source, ignore_errors=True); os.makedirs(source)
            run("xorriso", "-osirrox", "on", "-indev", os.path.join(MEDIA, o["disc"]), "-extract", "/I386", source + "/I386"); run("chmod", "-R", "u+rwX", source)
        put(fs, source + "/I386", "/"); run("mmd", "-i", fs, "::/I386/$OEM$"); text(fs, "/I386/$OEM$/CMDLINES.TXT", template("cmdlines.txt"))
        text(fs, "/HOST/UNATTEND.TXT", template("nt4.txt").replace("@KEY@", key)); dos_floppy(os.path.join(d, "floppy.img"))
    else:
        f = os.path.join(d, "floppy.img"); open(f, "wb").truncate(1440 * 1024); run("mkfs.fat", "-F", 12, f); text(f, "/WINNT.SIF", template("w2k.sif").replace("@KEY@", key))
    note(d, "prepared: setup.raw and floppy.img, key number %d" % number)


def patch_boot_ini(d, fs):
    b = get(fs, "/boot.ini")
    if b is None: return
    s = b.decode("latin-1"); new = re.sub(r"(?m)^(multi\(.*?=\".*?\"(?!.*NoSerialMice)[^\r\n]*)", r"\1 /NoSerialMice", s); new = re.sub(r"(?mi)^timeout=\d+", "timeout=1", new)
    if new != s: run("mattrib", "-r", "-s", "-h", "-i", fs, "::/boot.ini"); text(fs, "/boot.ini", new); run("mattrib", "+r", "+s", "+h", "-i", fs, "::/boot.ini"); note(d, "boot.ini: /NoSerialMice, 1 second")


def set_active(disk):
    with open(disk, "r+b") as f: f.seek(446); f.write(b"\x80")


def keep_texts(d, fs, names, prefix=""):
    out = os.path.join(d, "texts"); os.makedirs(out, exist_ok=True)
    for n in names:
        b = get(fs, n)
        if b is not None: open(os.path.join(out, prefix + os.path.basename(n).lower()), "w", encoding="latin-1", newline="").write(blank(b.decode("latin-1")))
    return out


def watch(m, d, serial, start, limit, quiet, hello=0, refusal=None):
    """Waits for the end of one start. Returns why: reboot, down, cut, expired, silent, quiet, limit, nothing (no word from our service in `hello` seconds),
    refused (the screen stays the `refusal` picture of setup's key page)."""
    looked, same = 0, 0
    t0 = last = beat = time.time(); before, size, down = -1, start, None
    while True:
        time.sleep(1); now = time.time()
        if m.p.poll() is not None: return "reboot"
        a, s = m.activity(), os.path.getsize(serial)
        if a != before: before, last = a, now
        new = lines(serial, start)
        if s != size: size, beat = s, now
        t = "\n".join(new)
        if " CUT now" in t: m.ask("stop"); return "cut"
        if " EXPIRED" in t: return "expired"
        if " DOWN " in t:
            down = down or now
            if now - max(last, down) >= 10 or now - down > 120: return "down"       # Windows still writes after "down"
        elif "HELLO" in t and now - beat > 30: return "silent"
        if refusal and now - looked >= 10:
            looked = now; same = same + 1 if m.shows(refusal) else 0
            if same == 3: return "refused"
        if now - t0 > limit: return "limit"
        if hello and "HELLO" not in t and now - t0 > hello: return "nothing"
        if quiet and "HELLO" not in t and now - last > quiet: return "quiet"


def install(name, stages=STAGES, limit=INSTALL_LIMIT, quiet=QUIET, cds=None):
    o = OS[name]; d = os.path.join(LAB, name); disk, floppy = d + "/system.raw", d + "/floppy.img"; serial = d + "/serial.log"; refusal = d + "/refused.png"
    if os.path.exists(d + "/base.raw"): sys.exit("installed already: " + d)
    run("cp", "--sparse=always", d + "/setup.raw", disk); fs = at(disk); end = time.time() + limit
    open(serial, "w").close()
    cds = [os.path.join(MEDIA, o["disc"])] if cds is None else cds
    for i in range(stages):
        t = time.time(); size = os.path.getsize(serial); first = i == 0
        boot = "a" if first and name == "nt4" else "d" if first else "c"
        m = Machine(d, machine_args(o, [(disk, "raw")], cds, floppy if first or name == "w2k" else None, boot), serial); note(d, "start %d from %s" % (i + 1, {"a": "floppy", "d": "CD", "c": "disk"}[boot]))
        why = watch(m, d, serial, size, max(1, end - time.time()), quiet, 0, refusal if os.path.exists(refusal) else None); shot = m.screenshot("start-%d-%s" % (i + 1, why)) if why not in ("reboot", "refused") else ""
        code = m.end(); note(d, "start %d ended: %s after %d s %s" % (i + 1, why, time.time() - t, shot))
        keep_texts(d, fs, ["/HOST/DOS.TXT", "/HOST/CMDLINES.TXT", "/HOST/INSTALL.TXT", "/$WIN_NT$.~LS/SETUPLOG.TXT", "/$WIN_NT$.~BT/SETUPLOG.TXT", "/WINNT/SETUPLOG.TXT", "/WINNT/SETUPACT.LOG", "/WINNT/SETUPERR.LOG", "/WINNT/SETUPAPI.LOG"], "%d-" % (i + 1))
        if why == "down":
            if not any("RESULT OK" in l for l in lines(serial, size)): sys.exit("the service did not say OK: " + serial)
            os.rename(disk, d + "/base.raw"); os.chmod(d + "/base.raw", 0o444); h = sha(d + "/base.raw"); note(d, "installed; base.raw sha256 " + h); return 0
        if why == "refused": return 2
        if why != "reboot": sys.exit("installation stopped (%s). Look at %s and %s/texts; the disk is kept as system.raw" % (why, shot, d))
        if code: sys.exit("QEMU failed, see %s/qemu.err" % d)
        if first and name == "w2k": set_active(disk)        # left inactive until now, so that the CD does not ask for a key press
        patch_boot_ini(d, fs)
    sys.exit("more than %d starts" % stages)


def try_keys(name, first):
    todo = untried(name, first); d = os.path.join(LAB, name); print("keys to try, by number:", todo, flush=True)
    if not os.path.exists(d + "/refused.png"): sys.exit("no picture of a refusal to compare with")
    for n in todo:
        prepare(name, n); code = install(name)      # anything but a refusal ends here, with the key not marked as tried
        if code != 2: print("key number %d was taken" % n); return code
        mark_tried(name, n); keep = os.path.join(d, "refused-%d" % n); os.makedirs(keep); [shutil.move(os.path.join(d, x), keep) for x in ("host.log", "texts")]
        print("key number %d was refused" % n, flush=True)
    print("all keys were refused"); return 2


# ---- jobs ----
def job_words(text):
    out = {}
    for l in text.split("\n"):
        w = l.split()
        if w and w[0] in ("job", "base", "signature"): out[w[0]] = w[1]
    return out


def run_job(job, base_image=None, system=None, limit=1800, check=True, jobs=None):
    path = os.path.join(jobs or os.path.join(TOP, "jobs"), job + ".job"); content = open(path, encoding="utf-8").read(); w = job_words(content)
    name = next((x for x in job.split("-") if x in OS), None) or sys.exit("no nt4 or w2k in the job's name: " + job); o = OS[name]; base = system or os.path.join(LAB, name, "base.raw")
    if not os.path.exists(base): sys.exit("no base disk: " + base)
    if w.get("job") != job: sys.exit("the job calls itself " + str(w.get("job")))
    d = os.path.join(LAB, "runs", "%s-%s" % (job, time.strftime("%Y%m%d-%H%M%S"))); os.makedirs(d + "/cd"); os.chmod(d, 0o700)
    open(d + "/cd/JOBDISK.TAG", "w").close(); open(d + "/cd/JOB.TXT", "w", encoding="utf-8", newline="\n").write(content)
    run("genisoimage", "-quiet", "-V", "JOB", "-o", d + "/job.iso", d + "/cd")
    run("qemu-img", "create", "-q", "-f", "qcow2", "-b", base, "-F", "raw", d + "/system.qcow2")
    log = d + "/log.raw"; n = make_disk(log, 66 * 1008, 65 * 1008, 6, 0x4C4F4731, 16); make_fat(log, n, 16, 16, "LOG"); text(at(log), "/LOGDISK.TAG", "log disk\n")
    target, sig = d + "/target.raw", int(w["signature"], 16); start = TRACK
    if w.get("base"):
        base_image = base_image or newest(w["base"]); size = os.path.getsize(base_image)
        if size % SEC: sys.exit("the base image is not whole sectors")
        end = start + size // SEC; make_disk(target, (end + 1007) // 1008 * 1008 + 1008, end, 7, sig, 16)
        with open(target, "r+b") as f, open(base_image, "rb") as s: f.seek(start * SEC); shutil.copyfileobj(s, f)
        note(d, "target: a copy of %s, sha256 %s" % (base_image, sha(base_image)))
    else: end = SIZES.get(job, 32) * 1008; make_disk(target, end + 1008, end, 7, sig, 16)
    serial = d + "/serial.log"; t = time.time()
    fresh = sha(target)
    for again in (1, 0):        # NT 4.0 sometimes stops before any service runs; once more, but only if it left the target alone
        m = Machine(d, machine_args(o, [(d + "/system.qcow2", "qcow2"), (log, "raw"), (target, "raw")], [d + "/job.iso"]), serial); note(d, "started " + job)
        why = watch(m, d, serial, 0, limit, 0, 120)
        if why != "nothing" or not again: break
        note(d, "no word from the service: %s; once more" % m.screenshot("nothing")); m.end()
        if sha(target) != fresh: sys.exit("the start that hung wrote to the target: " + d)
        run("qemu-img", "create", "-q", "-f", "qcow2", "-b", base, "-F", "raw", d + "/system.qcow2")
    image = os.path.join(d, job + ".img")
    shot = "" if why in ("down", "cut") else m.screenshot(why)
    if why == "cut": run("cp", target, target + ".cut")
    code = m.end(); note(d, "ended: %s after %d s %s" % (why, time.time() - t, shot))
    if why == "cut": os.replace(target + ".cut", target)
    s = "\n".join(lines(serial)); names = ["LOG.TXT", "LIST.TXT", "MOUNTED.TXT", "SETUP1.TXT", "SETUP2.TXT", "SETUP3.TXT", "SETUP4.TXT", "SYSTEM.EVT", "APPLIC.EVT"]; texts = keep_texts(d, at(log), names)
    good = why == "cut" or (why == "down" and " RESULT OK" in s)
    with open(target, "rb") as f:       # by the partition table, so that the last sector with the boot copy is in it
        f.seek(446 + 8); first, count = struct.unpack("<II", f.read(8)); f.seek(first * SEC)
        with open(image, "wb") as g: g.write(f.read(count * SEC))
    result = dict(job=job, job_file=os.path.abspath(path), ended=why, good=good, seconds=round(time.time() - t), qemu=run("qemu-system-i386", "--version").decode().split("\n")[0], base=base, image=image, sha256=sha(image), signature=w["signature"], job_sha256=sha(path), log=texts + "/LOG.TXT".lower(), screenshot=shot, qemu_code=code, base_image=base_image)
    if good and check:
        result["checked"] = checks(d, image, path, content, base_image) == 0
    json.dump(result, open(d + "/result.json", "w"), indent=1); os.chmod(image, 0o444)
    if good: os.remove(d + "/system.qcow2")        # after a failure the system disk stays for its logs
    print(json.dumps(result, indent=1)); return 0 if good and result.get("checked", True) else 1


def check_again(d):
    """The outside checks once more on a finished run, after a change of the checks."""
    r = json.load(open(d + "/result.json")); path = r.get("job_file") or os.path.join(TOP, "jobs", r["job"] + ".job"); content = open(path, encoding="utf-8").read()
    if sha(r["image"]) != r["sha256"]: sys.exit("the image changed")
    r["checked"] = checks(d, r["image"], path, content, r.get("base_image")) == 0; json.dump(r, open(d + "/result.json", "w"), indent=1); return 0 if r["checked"] else 1


def checks(d, image, path, content, base_image):
    w, texts = job_words(content), d + "/texts"
    c = [PYTHON, "-I", os.path.join(HERE, "check-image.py"), image, path, "--log", texts + "/log.txt"] + (["--listing", texts + "/list.txt"] if re.search(r"(?m)^list LIST\.TXT", content) else [])       # a listing that did not come out fails the check
    if w.get("base"): c += ["--base", "%s=%s" % (os.path.join(TOP, "jobs", w["base"] + ".job"), os.path.join(os.path.dirname(base_image), "texts", "log.txt"))]
    r = subprocess.run(c, capture_output=True, text=True, env=dict(os.environ, NTFS_READERS=READERS)); open(d + "/check.txt", "w").write(r.stdout + r.stderr); print(r.stdout + r.stderr); return r.returncode


def newest(job):
    for d in sorted(glob.glob(os.path.join(LAB, "runs", job + "-2*")), reverse=True):
        r = json.load(open(d + "/result.json")) if os.path.exists(d + "/result.json") else {}
        if r.get("job") == job and r.get("checked"): return r["image"]
    sys.exit("no checked image of " + job)


if __name__ == "__main__":
    p = argparse.ArgumentParser(); s = p.add_subparsers(dest="do", required=True)
    for n in ("prepare", "install", "show", "try-keys"): q = s.add_parser(n); q.add_argument("os", choices=list(OS)); n in ("prepare", "try-keys") and q.add_argument("--key", type=int, default=1)
    q = s.add_parser("run"); q.add_argument("job"); q.add_argument("--base-image"); q.add_argument("--jobs")
    q = s.add_parser("check"); q.add_argument("run")
    a = p.parse_args(); os.umask(0o077)
    if os.geteuid(): sys.exit("run as root in WSL (KVM)")
    if a.do == "prepare": prepare(a.os, a.key)
    elif a.do == "install": sys.exit(install(a.os))
    elif a.do == "try-keys": sys.exit(try_keys(a.os, a.key))
    elif a.do == "check": sys.exit(check_again(a.run))
    elif a.do == "run": sys.exit(run_job(a.job, a.base_image, jobs=a.jobs and os.path.abspath(a.jobs)))
    else:
        for f in sorted(glob.glob(os.path.join(LAB, a.os, "*"))): print(os.path.getsize(f), f)
        print("keys of the right form in Keys.txt:", len(keys(a.os)))
