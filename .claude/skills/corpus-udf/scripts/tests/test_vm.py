#!/usr/bin/env python3
"""The reader's word and the view of small volumes, sound and broken, in the build VM: the plug-in's read_case, KERNEL_PROBLEMS and oracle.
Each volume is made by mkudffs and, when broken, by one edit of udfedit.py; the word wanted is read from the driver's source (v7.3
fs/udf), not from a run. Boots one VM at a time, about 30. Nothing is kept.
Run in WSL as root with the build environment of tools/corpus/phase2/build-design.sh: python3 .../test_vm.py [NAME...]   (exit 1 on a failure)"""
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
TOOLS = SCRIPTS.parents[3] / "tools" / "corpus"
sys.path[:0] = [str(TOOLS / "phase2"), str(TOOLS / "common")]
import envlib as el  # noqa: E402
import tally_udf as tu  # noqa: E402

el.use("udf")
CASE = "UDF-VAL-TEST-001"                    # no folder in the volume: its state is the case
FILE = [["take", "0:200:1"],
        ["make", "lb:0:200", "efe", "--tag", "both", "icb.strategy=4", "icb.max_entries=1", "icb.file_type=5", "icb.flags=3", "links=1",
         "permissions=0x1484", "unique_id=40", *[f"{t}=hex:0010ea070c15000000000000" for t in ("atime", "mtime", "btime", "ctime")]], ["fid-add", "/", "-1", "8:hand", "200:0"]]
BAD_FILE = FILE + [["set", "path:/hand", "--tag", "none", "tag.crc=0"]]          # misc.c udf_read_tagged: the CRC is checked
READ_ONLY = [["set", "both:pd", "--tag", "both", "access=1"]]                     # super.c check_partition_desc: RW_INCOMPAT
hd = lambda bs: ["--media-type=hd", "--udfrev=0x0201", f"--blocksize={bs}"]       # noqa: E731
VOLUMES = {                              # name: (mkudffs options, MiB, edits, the word)
    "bs512": (hd(512), 4, [], "reads-as-valid"),
    "bs4096": (hd(4096), 16, [], "reads-as-valid"),
    "file": (hd(2048), 4, FILE, "reads-as-valid"),
    "sparable": (["--media-type=cdrw", "--udfrev=0x0201", "--blocksize=2048"], 12, [], "reads-as-valid"),
    "sparable-remapped": (["--media-type=cdrw", "--udfrev=0x0201", "--blocksize=2048"], 12,
                          [["set", "sparing:0", "--tag", "both", "entry0.original=640"], ["set", "sparing:1", "--tag", "both", "entry0.original=640"]], "reads-as-valid"),
    "refuses": (hd(2048), 4, [["zero", "both:pd"]], "refuses"),                   # super.c udf_load_logicalvol / no partition descriptor
    "error-on-access": (hd(2048), 4, BAD_FILE, "error-on-access"),
    "error-read-only": (hd(2048), 4, BAD_FILE + READ_ONLY, "error-on-access"),    # the case's own problem before the volume's state
    "read-only-only": (hd(2048), 4, READ_ONLY, "read-only-only"),
    "wrong-domain": (hd(2048), 4, [["set", "both:lvd", "--tag", "both", "domain.ident=*NOT UDF"]], "read-only-only"),    # super.c:814 warns, then force_ro
    "uses-redundant-copy": (hd(2048), 4, [["zero", "main:pvd"]], "uses-redundant-copy"),
}
failures = 0


def check(cond, what, seen=""):
    global failures
    print(f"{'ok  ' if cond else 'FAIL'} {what}{'' if cond else ': ' + str(seen)[:900]}", flush=True)
    failures += 0 if cond else 1


with tempfile.TemporaryDirectory(prefix="udf-vm-") as d:
    for name, (opts, mib, edits, want) in VOLUMES.items():
        if sys.argv[1:] and name not in sys.argv[1:]:
            continue
        sub = Path(d) / name
        sub.mkdir()
        img = sub / f"udf-test-{name}.img"
        with open(img, "wb") as f:
            f.truncate(mib << 20)
        subprocess.run(["mkudffs", "--utf8", "--uuid=0123456789abcdef", *opts, str(img)], check=True, capture_output=True)
        for e in edits:
            subprocess.run([sys.executable, str(SCRIPTS / "udfedit.py"), str(img), *e], check=True, capture_output=True)
        facts = tu.facts(str(img))
        bs = next(x.split("=")[1] for x in opts if x.startswith("--blocksize"))
        copy = sub / "r" / img.name
        copy.parent.mkdir()
        subprocess.run(["cp", "--sparse=always", str(img), str(copy)], check=True)
        r = el.vm_job(copy, ["read", "--opts", f"bs={bs}", "--case", CASE])
        lines = el.kernel_problems(r["dmesg"])
        word = r["words"][CASE]
        if lines and word == "reads-as-valid":                # observe.py `warned`
            word = "warn-continue"
        check(word == want, f"{name}: {want}", (word, lines, r["dmesg"][-6:]))
        if want in ("refuses", "error-on-access"):
            continue
        for given in ([f"bs={bs}"], []) if not edits else ([f"bs={bs}"],):
            subprocess.run(["cp", "--sparse=always", str(img), str(copy)], check=True)
            v = el.vm_job(copy, ["view", "--opts", ",".join(given)])
            dis = el.FMT.oracle(v["view"], facts, v["volume"])
            check(not dis, f"{name}: the view with {given or 'no bs='} and the tally agree on {len(v['view'])} entries", dis)
print(f"{failures} failed")
sys.exit(1 if failures else 0)
