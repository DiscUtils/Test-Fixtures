"""Tests the outside checks before any old Windows has run (P2). Works on scratch copies.

  test-checks.py KITCHEN_VOLUME SCRATCH     KITCHEN_VOLUME: the NTFS volume cut out of dataset/ntfs/w2025-kitchen-512.vhdx

1. The raw reader against Sleuth Kit and ntfs-3g on every plain stream of a volume that Windows Server 2025 wrote.
2. The form checks on it: true ones must pass, false ones must fail.
3. check-image.py on a volume that holds exactly a small job (made with ntfs-3g), then with faults planted: each must be found.
"""
import os, shutil, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import jobmodel, rawntfs
ORIGIN = os.path.join(here, "check-image.py")
src = open(os.path.join(here, "check-image.py"), encoding="utf-8").read().replace("\nsys.exit(main())\n", "\n")
ci = type(sys)("ci"); ci.__file__ = ORIGIN; exec(compile(src, ORIGIN, "exec"), ci.__dict__)
kitchen, scratch = sys.argv[1:3]; os.makedirs(scratch, exist_ok=True); bad = 0


def expect(what, ok):
    global bad; bad += not ok; print("ok  " if ok else "FAIL", what)


v = rawntfs.Volume(kitchen); seen = 0; differ = []
for n in v.files:
    if n < 24 or v.recs[n].folder or v.paths[n][0].startswith("$Extend"): continue      # ntfs-3g does not open the streams of $Repair
    at = [a for a in v.files[n] if a.type == 0x80]
    if any(a.flags & 0x40FF for a in at) or any(a.type == 0xC0 for a in v.files[n]): continue
    for name in sorted({a.name for a in at}):
        parts = v.attrs(n, 0x80, name)
        if parts[0].size > 20 << 20: continue
        d = v.content(parts); seen += 1
        for tool in (ci.tsk, ci.ntfs3g):
            r = tool(kitchen, 0, v, n, parts[0])
            if r.stdout != d: differ.append((tool.__name__, n, name, len(r.stdout), len(d)))
expect("raw reader, %d streams, against two readers; different: %s" % (seen, differ[:5]), seen > 100 and not differ)

true = """version 3.1|cluster 512|label w2025-kitchen-512|fixups-at 30|record 9 $Secure|record 11 $Extend|boot-copy last|log clean|resident plain/small.txt|index-root sparse|index-blocks largedir/many 5
runs frag/grow-a.bin 3|sparse sparse/ranges.bin|attribute-list frag/streams.bin|stream frag/streams.bin stream01 resident|stream frag/streams.bin stream06 nonresident
attribute links/junction C0|attribute objid/file1.bin 40|no-attribute plain/small.txt 50|flags plain/readonly.txt 1|flags plain/hidden.txt 2|names plain/small.txt 1|names "plain/docs/MiXeD Case.TXT" 2|info-size plain/small.txt 72
index-block-size largedir/many 4096|descriptor plain/small.txt 3|same-security plain/small.txt plain/readonly.txt""".replace("\n", "|").split("|")
false = """version 1.2|cluster 4096|fixups-at 2A|no-file $Secure|record 9 $Quota|log unclean|resident frag/grow-a.bin|index-root largedir/many|index-blocks sparse 1|runs plain/small.txt 1|compressed plain/small.txt|compressed compressed/dir/mixed.bin|compressed compressed/dir/text.txt|sparse frag/grow-a.bin
attribute-list plain/small.txt|attribute plain/small.txt 40|no-attribute objid/file1.bin 40|flags plain/small.txt 1|links plain/small.txt 2|resident no/such.txt|descriptor-outside plain/small.txt|descriptor plain/small.txt 4|case plain/small.txt PLAIN/small.txt""".replace("\n", "|").split("|")
for words, want in ((true, True), (false, False)):
    for c in words:
        r = ci.form(v, ci.shlex.split(c)); expect("%s: %s %s" % ("holds" if want else "fails", c, r or ""), (r is None) == want)

job = os.path.join(scratch, "test.job"); img = os.path.join(scratch, "test.vol"); b = ci.BIN; s = os.path.join(b, "..", "sbin")
open(job, "w").write('file hello.txt str "Hello from the root folder."\nfile big.bin rand 5 200000\nfile big.bin:extra rand 6 9000\nfile text.txt text 5000\n#: | version 3.1 | label TEST | boot-copy last | resident hello.txt | stream big.bin extra nonresident\nlist x\n')
open(img, "wb").truncate(16 << 20)
q = dict(check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
subprocess.run([s + "/mkntfs", "-F", "-q", "-L", "TEST", "-c", "512", "-s", "512", img], **q)
m = jobmodel.load(job)
for p, node in m.files.items():
    for name, d in node.streams.items():
        t = os.path.join(scratch, "part"); open(t, "wb").write(d)
        subprocess.run([s + "/ntfscp", "-f"] + (["-N", name] if name else []) + [img, t, p], **q)


def check(image):
    r = subprocess.run([sys.executable, "-I", os.path.join(here, "check-image.py"), image, job], capture_output=True, text=True); return r.returncode, r.stdout + r.stderr


rc, out = check(img); print(out); expect("the good volume passes", rc == 0)
v = rawntfs.Volume(img); big = v.by_path["big.bin"]; lcn = v.attrs(big, 0x80, "")[0].runs[0][1]


def fault(what, sign, change):
    c = os.path.join(scratch, "fault.vol"); shutil.copy(img, c); change(c); rc, out = check(c)
    expect("found: " + what, rc == 1 and any("FAIL" in l and sign in l for l in out.split("\n")))


def poke(o, d):
    def f(c):
        with open(c, "r+b") as h: h.seek(o); h.write(d)
    return f


def add(c):
    subprocess.run([s + "/ntfscp", "-f", c, job, "uninvited.txt"], **q)


fault("one changed byte of content", "(b)", poke(lcn * v.cluster + 777, b"\xAA\x55"))
fault("a file nobody asked for", "(c)", add)
fault("a boot copy that differs", "boot-copy", poke(v.length - 100, b"zz"))
fault("a stream nobody asked for", "(c) no stream", lambda c: subprocess.run([s + "/ntfscp", "-f", "-N", "odd", c, job, "text.txt"], **q))
print("RESULT", bad, "wrong"); sys.exit(bool(bad))
