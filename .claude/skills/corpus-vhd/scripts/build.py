"""build.py WORK: from the bases in WORK (made.pkg, held.pkg, open/) the finished files in WORK/out/<fixture>/<place>, and read.pkg with plan.jsonl
for machine.ps1 -Phase read. build.py WORK judge: the answers of Windows against what was written."""
import hashlib, json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "../../../../tools/corpus/common")]
import content, designs, pages
from forms import M
Z = {}


def slices(disk):
    """what is read of a disk, (offset, length, holds, sha256): every range whole, but of zeros or an error over 256 MiB the two ends"""
    for at, n, holds, h in disk.ranges():
        if n > 256 * M: yield at, M, holds, h; yield at + n - M, M, holds, h
        else: yield at, n, holds, h


def zeros(n):
    if n not in Z:
        h = hashlib.sha256(); [h.update(bytes(min(M, n - i))) for i in range(0, n, M)]; Z[n] = h.hexdigest()
    return Z[n]


def bases(work):
    base = pages.unpack(work + "/made.pkg") | {k: v for k, v in pages.unpack(work + "/held.pkg").items() if not k.endswith(".jsonl")}
    for folder in os.listdir(work + "/open"):
        if os.path.isdir(f"{work}/open/{folder}"):
            for n in os.listdir(f"{work}/open/{folder}"): base[f"{folder}/{n}"] = pages.Image.load(f"{work}/open/{folder}/{n}")
    return base


def roles(slug):
    """what each file is for the first one, which a reader opens"""
    x = designs.FIX[slug]
    return ["image", *("extent" if x.get("given") else "decoy" if p in x.get("decoys", ()) else "parent" for p in x["files"][1:])]


def main(work):
    base = bases(work)
    designs.prepare(work); send = {}; plan = []
    os.makedirs(work + "/out", exist_ok=True)
    for slug, x in designs.FIX.items():
        if x.get("given"):      # the pieces of a split disk, as Virtual PC read them (WORK/split); Windows does not know the form
            os.makedirs(f"{work}/out/{slug}", exist_ok=True)
            for p in x["files"]: shutil.copyfile(f"{work}/split/{p}", f"{work}/out/{slug}/{p}")
            continue
        files = {p: base[f"{x['base']}/{p}"].copy() if x["base"] else None for p in x["files"]}
        if x["edit"]: x["edit"](files)
        for p, i in files.items():
            os.makedirs(os.path.dirname(f"{work}/out/{slug}/{p}"), exist_ok=True); i.save(f"{work}/out/{slug}/{p}"); send[f"{slug}/{p}"] = i
        ranges = "".join(f"{at} {n}\n" for at, n, *_ in slices(x["disk"])) if x["disk"] else "0 1048576\n"
        plan.append({"id": slug, "file": f"{slug}/{x['files'][0]}".replace("/", "\\"), "modes": ["ro", "rw"], "ranges": ranges})
    open(work + "/plan.jsonl", "w", encoding="utf-8", newline="\n").writelines(json.dumps(p, ensure_ascii=False) + "\n" for p in plan)
    pages.pack(work + "/read.pkg", send); print(len(plan), "fixtures,", len(send), "files,", os.path.getsize(work + "/read.pkg"), "bytes to send")


def short(text):
    """a reader's message with the names of the files and not their paths; what was cut off at its start is marked or, where it is known, completed"""
    text = re.sub(r"^(open: \d+ )(?![A-Z\[])(?!lib|qemu|mount|vhdi)(?=\S)", r"\1...", text); text = re.sub(r"^(open: \d+ )\.\.\.\w*le_open_read:", r"\1libvhdi_internal_file_open_read:", text)
    text = re.sub(r"(?:(?<=\.\.\.)|(?<![\w.])/)[^\s':]*/(?=[^\s/':]+)", "", text)
    return re.sub(r"(\S+\.vhdx?) \1\b", r"\1", text)


def verdict(x, a):
    """one mode's answer in a word and what differs"""
    if not isinstance(a, dict): return "broken", str(a)
    for step in ("open", "attach"):
        if a.get(step) != "ok": return "refuses", f"{step}: {a[step]['win32']} {a[step]['text']}"
    if "fault" in a: return "broken", a["fault"]
    if not x["disk"]: return "opens", f"{a['bytes']} bytes"
    d = x["disk"]; bad = []; errors = 0
    if a["bytes"] != d.size or a["sector"] != d.sector: bad.append(f"size {a['bytes']}/{a['sector']} not {d.size}/{d.sector}")
    for (at, n, holds, h), got in zip(slices(d), a["ranges"]):
        want = zeros(n) if holds == "zeros" else h; err = isinstance(got, dict); errors += err; word = " (zeros)" if got == zeros(n) else ""
        if holds == "error" and not err: bad.append(f"{at}+{n} no error{word}")
        elif holds != "error" and err: bad.append(f"{at}+{n} error {got['win32']} in {got['sectors']} of {got['of']}")
        elif holds != "error" and got != want: bad.append(f"{at}+{n} other data{word}")
        elif err and got["sectors"] != got["of"]: bad.append(f"{at}+{n} error only in {got['sectors']} of {got['of']}")
    return ("differs" if bad else "error-on-access" if errors else "reads"), "; ".join(bad[:4]) + (f" (+{len(bad) - 4})" if len(bad) > 4 else "")


def right(slug, word):
    """whether an answer is one of the accepted ones"""
    x = designs.FIX[slug]
    if not x["disk"]: return word == "refuses"
    if slug in designs.STRICT: return word in ("refuses", "error-on-access")
    return word == "reads" or slug in designs.PENDING and word == "refuses"


def judge(work):
    designs.prepare(work)
    for l in open(work + "/answers.jsonl", encoding="utf-8-sig"):
        a = json.loads(l); s = a["id"]; ro, rw = verdict(designs.FIX[s], a["ro"]), verdict(designs.FIX[s], a["rw"])
        good = right(s, ro[0]) and right(s, rw[0]) and (s not in designs.PENDING or rw[0] == "reads")
        print(f"{'ok  ' if good else 'LOOK'} {s}: ro {ro[0]} {ro[1]}" + ("" if rw == ro else f" | rw {rw[0]} {rw[1]}"))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); judge(sys.argv[1]) if sys.argv[2:] == ["judge"] else main(sys.argv[1])
