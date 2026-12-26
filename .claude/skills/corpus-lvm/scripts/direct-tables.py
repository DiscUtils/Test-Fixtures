#!/usr/bin/env python3
"""What the kernel reads through a dm-integrity table that lvm2 does not make, loaded anew from the stored image.

    direct-tables.py [SLUG...]      default: SLUGS. Writes catalog/lvm/direct-tables.tsv; exit 1 when a volume does not read as what was written,
                                    or, of a rule's image, when the kernel takes the table

The table is the one of the design's own `dmsetup create`, with the LV that holds those sectors now in the place of the one they were written
through. A copy of the image is the disk, the table is loaded with --readonly, and nothing else starts the group. In WSL as root, from the
repository root."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(REPO / "tools" / "corpus" / "common")]
import content  # noqa: E402
import fixturelib as fl  # noqa: E402
import lvmdisk as ld  # noqa: E402

SLUGS = ("lvm-integrity-internal", "lvm-integrity-refused", "lvm-integrity-inline", "lvm-inv-integ-010", "lvm-integrity-large")
OUT = REPO / "catalog" / "lvm" / "direct-tables.tsv"
HEAD = "fixture\tvolume\ttable\tanswer\tkernel\n"


def linear(stack, vg, name):
    """The dm table of a linear LV: [(sectors, disk number, first sector)]."""
    disks = {pv.uuid: n for n, pv in enumerate(stack.pvs)}
    out = []
    for s in vg.lvs[name].segments:
        images = s.get("stripes").value
        if len(images) != 2:
            raise ld.Unsupported(f"{name} is not linear")
        pv = vg.pvs[images[0]]
        out.append((s.val("extent_count") * vg.extent // 512, disks[pv.val("id")], pv.val("pe_start") + images[1] * vg.extent // 512))
    return out


def jobs(slug, disks):
    design = json.loads((REPO / "catalog" / "lvm" / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
    stack = ld.Stack([ld.Disk(str(d)) for d in disks])
    group, vg = next(iter(stack.vgs.items()))
    tables = {a[2]: a[a.index("--table") + 1] for a in (s["argv"] for s in design["steps"]) if a[:2] == ["dmsetup", "create"]}
    if any("-low" in t for t in tables.values()):      # a table over a table (mode I)
        name = next(n for n in tables if n.endswith("-low")).removesuffix("-low")
        want = content.stream(design.get("seed", slug), f"/{group}/{name}", 0, 1 << 20, 2)
        yield {"volume": f"/{group}/{name}", "table": tables[f"{name}-i"], "parts": {f"{name}_iorig_iorig": linear(stack, vg, f"{name}_iorig_iorig")},
               "want": "refused" if "-inv-" in slug else hashlib.sha256(want).hexdigest(),
               "under": (f"{name}-low", re.sub(r"/dev/\S+", f"/dev/mapper/{name}_iorig_iorig", tables[f"{name}-low"]))}
        return
    for argv in (s["argv"] for s in design["steps"] if s["argv"][:2] == ["dmsetup", "create"]):
        name = argv[2].removesuffix("-i")
        table = argv[argv.index("--table") + 1]
        legs = [""] if f"{name}_iorig" in vg.lvs else ["_rimage_0", "_rimage_1"]
        for leg in legs:
            use = {f"/dev/main/{name}.{x}": f"{name}{leg}_{'imeta' if x == 't' else 'iorig'}" for x in "dst"}
            t = re.sub(r"/dev/main/\S+", lambda m: "/dev/mapper/" + use[m[0]], table)
            want = content.stream(design.get("seed", slug), f"/main/{name}", 0, int(table.split()[1]) * 512, 2)
            yield {"volume": f"/main/{name}{leg}", "table": t, "parts": {n: linear(stack, vg, n) for n in re.findall(r"/dev/mapper/(\S+)", t)}, "want": hashlib.sha256(want).hexdigest()}


def script(todo):
    """The shell lines of the VM: a line `= N ANSWER` per table and the kernel's lines after it."""
    out = []
    for n, j in enumerate(todo):
        out.append("dmesg -C")
        for name, parts in j["parts"].items():
            at, rows = 0, []
            for sectors, disk, start in parts:
                rows.append(f"{at} {sectors} linear /dev/vd{chr(97 + disk)} {start}")
                at += sectors
            out.append(f"printf '%s\\n' {' '.join(repr(r) for r in rows)} | dmsetup create {name}")
        under, low = j.get("under", (None, None))
        out += [f"dmsetup create {under} --table '{low}'"] if under else []
        out.append(f"if dmsetup create t{n} --readonly --table '{j['table']}' 2>/dev/null; then echo \"= {n} $(dd if=/dev/mapper/t{n} bs=64k iflag=direct 2>/dev/null | sha256sum | cut -d' ' -f1)\"; dmsetup remove t{n}; else echo '= {n} refused'; fi")
        out.append("dmesg --level err,warn,notice,info | grep -i integrity | sed 's/^/+ /'")
        out += [f"dmsetup remove {name}" for name in ([under] if under else []) + list(j["parts"])]
    return "\n".join(out) + "\n"


def main():
    good, lines = True, []
    for slug in sys.argv[1:] or SLUGS:
        work = Path("/root") / f"direct-{slug}"
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir()
        try:
            names = json.loads((REPO / "images" / "lvm" / f"{slug}.manifest.json").read_text(encoding="utf-8"))["images"]
            disks = [work / f"{n}.dd" for n in range(len(names))]
            for e, d in zip(names, disks):
                fl.unpack_image(fl.image_dir("lvm") / e["file"], d)
            todo = list(jobs(slug, disks))
            (work / "run.sh").write_text(script(todo))
            r = subprocess.run(["sh", str(HERE.parents[1] / "corpus-base-setup" / "scripts" / "vm" / "vm-run.sh"), "--kernel", "7.3-all", "--quiet", *[x for d in disks for x in ("--disk", str(d))],
                                "--", "sh", "-c", f"mount -t devtmpfs dev /dev; export PATH=/opt/corpus/tools/lvm2-2.03.44/sbin:$PATH; mkdir -p /run/lvm; sh {work}/run.sh"], capture_output=True, text=True, errors="replace", timeout=400)
            said, at = {}, None
            for x in r.stdout.splitlines():
                if x.startswith("= "):
                    at = int(x.split()[1])
                    said[at] = [x.split()[2], []]
                elif x.startswith("+ ") and at is not None:
                    said[at][1].append(re.sub(r"^\[[ .\d]+\] ", "", x[2:]))
            for n, j in enumerate(todo):
                got, log = said.get(n, ["no answer: " + r.stdout[-300:].replace("\n", " / "), []])
                answer = "reads what was written" if got == j["want"] != "refused" else got if got == "refused" or got.startswith("no answer") else f"other data: {got}"
                good &= got == j["want"]
                if "under" in j:
                    j["table"] = f"{j['under'][1]}; over it, as {j['under'][0]}: {j['table']}"
                lines.append("\t".join((slug, j["volume"], j["table"], answer, " / ".join(log))))
        finally:
            shutil.rmtree(work, ignore_errors=True)
    text = HEAD + "".join(x + "\n" for x in lines)
    print(text, end="")
    if not sys.argv[1:]:
        OUT.write_text(text, encoding="utf-8", newline="\n")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
