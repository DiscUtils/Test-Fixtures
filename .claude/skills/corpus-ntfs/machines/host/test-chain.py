"""Rehearses machine.py with FreeDOS in place of Windows (P3). Needs no Windows file and no key. Run as root in WSL.

  test-chain.py SCRATCH [WATCOM]
"""
import hashlib, os, shutil, struct, subprocess, sys, time
S = os.path.abspath(sys.argv[1])
if os.path.exists(S): sys.exit("the folder must not exist: " + S)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import machine as M
W = sys.argv[2] if len(sys.argv) > 2 else M.SOURCES + "/open-watcom/2026-12-05/root"
build = M.LAB + "/build/job.exe"; os.makedirs(S + "/build"); os.makedirs(S + "/media")
# the rehearsal has a lab and media of its own; the readers stay those of the real lab
os.environ.update(LAB=S, MEDIA=S + "/media"); M.LAB, M.MEDIA = S, S + "/media"
here, bad = M.HERE, 0


def expect(what, ok):
    global bad; bad += not ok; print("ok  " if ok else "FAIL", what, flush=True)


def ends(f, *a, **k):
    try: return f(*a, **k)
    except SystemExit as e: return str(e.code)


shutil.copy(build, S + "/build/job.exe"); key = "111-1111111"
open(S + "/media/Keys.txt", "w").write("NT 4.0 Workstation:\r\n%s\r\n00000-111-1111111-00000\r\n\r\nWindows 2000 Professional:\r\nABCDE-FGHIJ-KLMNO-PQRST-UVWXY\r\n" % key)
expect("the keys are found by heading and form", M.keys("nt4") == [key] and len(M.keys("w2k")) == 1)
expect("keys are blanked", M.blank("a 111-1111111 b 1111111 abcdefghijklmnopqrstuvwxy") == "a <key> b <key> <key>")
env = dict(os.environ, WATCOM=W, PATH=W + "/binl64:" + os.environ["PATH"], INCLUDE=W + "/h")
subprocess.run(["wcl", "-q", "-bt=dos", "-ml", "-fe=WINNT.EXE", here + "/standin.c"], cwd=S + "/build", env=env, check=True, stdout=subprocess.DEVNULL)
src = S + "/source"; os.makedirs(src + "/I386/SUB"); shutil.copy(S + "/build/WINNT.EXE", src + "/I386/"); open(src + "/I386/SUB/DEEP.TXT", "w").write("x")
for i in range(200): open(src + "/I386/FILE%03d.DL_" % i, "wb").write(bytes([i]) * 50000)
M.prepare("nt4", 1, source=src)
d, fs = S + "/nt4", M.at(S + "/nt4/setup.raw"); con = "> COM1\n"
hd = lambda *l: "@echo off\n" + "".join("echo T %s %s" % (x, con) if not x.startswith("!") else x[1:] + "\n" for x in l)
M.text(fs, "/FDCONFIG.SYS", "SHELL=C:\\COMMAND.COM C:\\ /P=C:\\FDAUTO.BAT\n")
M.text(fs, "/FDAUTO.BAT", hd("HELLO job.exe", "RESULT OK", "DOWN x"))
M.text(fs, "/BOOT.INI", '[boot loader]\ntimeout=30\ndefault=multi(0)disk(0)rdisk(0)partition(1)\\WINNT\n[operating systems]\nmulti(0)disk(0)rdisk(0)partition(1)\\WINNT="Windows NT"\nC:\\ = "DOS"\n')
r = ends(M.install, "nt4", cds=[], quiet=60, limit=400); expect("installation chain: %s" % r, r == 0)
print(open(d + "/serial.log", encoding="latin-1").read()); base = M.at(d + "/base.raw"); w = (M.get(base, "/HOST/WINNT.TXT") or b"").decode(); print(w)
expect("setup got its arguments, answer file, key and folders", all(x in w for x in ("/B", "/S:C:\\I386", "/U:C:\\HOST\\UNATTEND.TXT", "answer file read, key put in", "cmdlines.txt read", "subfolder read")))
ini = M.get(base, "/BOOT.INI").decode(); expect("boot.ini has /NoSerialMice once and 1 second", ini.count("/NoSerialMice") == 1 and "timeout=1\r" in ini)
print((M.get(base, "/HOST/MEM.TXT") or b"").decode("latin-1")[:900])

jobs = S + "/jobs"; os.makedirs(jobs)
open(jobs + "/nt4-test.job", "w").write("job nt4-test\nsignature 4e54aaaa\n"); open(jobs + "/nt4-child.job", "w").write("base nt4-test\njob nt4-child\nsignature 4e54bbbb\n")


def job(name, *l, **k):
    s = S + "/child.raw"; subprocess.run(["cp", "--sparse=always", d + "/base.raw", s], check=True); os.chmod(s, 0o600); M.text(M.at(s), "/FDAUTO.BAT", hd(*l)); time.sleep(1.1)
    r = ends(M.run_job, name, system=s, jobs=jobs, **dict(dict(check=False), **k)); g = max(os.listdir(S + "/runs"), key=lambda x: x[-15:]); return r, S + "/runs/" + g


r, g = job("nt4-test", "HELLO x", "!echo ran with 111-1111111 > D:\\LOG.TXT", "RESULT OK", "DOWN x"); log = open(g + "/texts/log.txt").read()
expect("a job that ends well; its log comes out with the key blanked: %s" % log.strip(), r == 0 and log.strip() == "ran with <key>")
img = g + "/nt4-test.img"; expect("the image is the partition, last sector included", os.path.getsize(img) == (32 * 1008 - 63) * 512)
with open(g + "/target.raw", "r+b") as f: f.seek((32 * 1008 - 1) * 512); f.write(b"LAST"); f.seek(63 * 512); f.write(b"FIRST")
os.chmod(img, 0o600); data = bytearray(os.path.getsize(img)); data[:5] = b"FIRST"; data[-512:-508] = b"LAST"; open(img, "wb").write(data)
r, g2 = job("nt4-child", "HELLO x", "RESULT OK", "DOWN x", base_image=img); t = open(g2 + "/target.raw", "rb").read(512)
expect("a job on a copy: same volume, new disk signature", r == 0 and open(g2 + "/nt4-child.img", "rb").read() == bytes(data) and struct.unpack_from("<I", t, 0x1B8)[0] == 0x4E54BBBB)
# a volume made with ntfs-3g stands for the finished base image; the run then calls the outside checks by itself
open(jobs + "/nt4-made.job", "w").write('job nt4-made\nsignature 4e54cccc\nfile hello.txt str "Hello."\nmay file never.txt str "failed"\n'); made = S + "/made"; os.makedirs(made + "/texts")
open(jobs + "/nt4-look.job", "w").write('base nt4-made\njob nt4-look\nsignature 4e54dddd\n#: untouched | label MADE | resident hello.txt | boot-copy last\nquery\n')
open(made + "/texts/log.txt", "w").write("T END 1 error=0 exit=0 ms=1\nT END 2 error=5 exit=0 ms=1 allowed\n"); vol = made + "/nt4-made.img"; open(vol, "wb").truncate(16 << 20)
sb = os.path.join(M.READERS, "..", "sbin"); q = dict(check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
subprocess.run([sb + "/mkntfs", "-F", "-q", "-L", "MADE", "-c", "512", "-s", "512", vol], **q); open(S + "/part", "w").write("Hello."); subprocess.run([sb + "/ntfscp", "-f", vol, S + "/part", "hello.txt"], **q)
say = ("HELLO x", "!echo T END 1 error=0 exit=0 ms=1 > D:\\LOG.TXT", "RESULT OK", "DOWN x"); M.TOP, top = S, M.TOP      # the jobs of this test
r, g = job("nt4-look", *say, base_image=vol, check=True); expect("a finished run is checked, with the base job's own log: %s" % open(g + "/check.txt").read()[-60:].strip(), r == 0)
subprocess.run([sb + "/ntfscp", "-f", vol, S + "/part", "uninvited.txt"], **q); r, g = job("nt4-look", *say, base_image=vol, check=True)
expect("and a wrong image is refused", r == 1 and "uninvited.txt" in open(g + "/check.txt").read()); M.TOP = top
r, g = job("nt4-test", "HELLO x", "CUT now"); expect("a cut", r == 0 and "ended: cut" in open(g + "/host.log").read())
r, g = job("nt4-test", "HELLO x", "RESULT FAILED", "DOWN x"); expect("a job that fails is reported and its system disk kept", r == 1 and os.path.exists(g + "/system.qcow2"))
r, g = job("nt4-test", "HELLO x", "EXPIRED step 3"); expect("a step over its time limit: screenshot", r == 1 and os.path.exists(g + "/expired.png"))
r, g = job("nt4-test", "HELLO x"); expect("no heartbeat: screenshot", r == 1 and os.path.exists(g + "/silent.png")); shot = g + "/silent.png"
r, g = job("nt4-test", limit=25); expect("a machine that never speaks: limit, screenshot", r == 1 and os.path.exists(g + "/limit.png"))
os.remove(d + "/base.raw"); M.text(fs, "/I386/WINNT.EXE", "not a program"); M.text(fs, "/HOST/NOTE.TXT", "x")
M.text(d + "/floppy.img", "/AUTOEXEC.BAT", "@echo off\npause\n"); r = ends(M.install, "nt4", cds=[], quiet=20, limit=200)
expect("a setup that waits at a question is noticed: %s" % r, "quiet" in str(r) and "start-1-quiet.png" in str(r)); print("screenshot to look at:", shot)
print("processes left:", subprocess.run("pgrep -af 'qemu.*%s' || echo none" % S, shell=True, capture_output=True, text=True).stdout.strip()); print("RESULT", bad, "wrong"); sys.exit(bool(bad))
