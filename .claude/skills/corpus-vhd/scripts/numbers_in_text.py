"""numbers_in_text.py WORK [all]: every number in the sentences of the records (scenario, mistake, notes, cause, fails) that is no number of the case's finished files: a field, a place
or a length there, also as sectors, KiB or MiB, or a range of the design. What it prints is to be looked at: a note may count something else. After build.py."""
import json, re, struct, sys
import build, designs, forms as f, pages, records
from forms import K, M, G, T
SKIP = re.compile(r"\S+:\S+:\d+( \w+)?|\([\w.]+\.[ch](pp)?:\d+\)|[\w.]+\.[ch](pp)?:\d+|(probes? )?P-\d+\w?|\d{4}-\d\d-\d\d|\d+\.\d+[\d.]*|\bv\d[\d.]*|v0[12]|Server 2025|PC 2004|libvhdi \d+|UTF-\d+\w*|CRC-32C|W2\w\w|\b\d+-bit|\b\d+ bits\b|-S \d+")


def facts(files, x):
    n = set()
    def add(*vs):
        for v in vs: n.update({v} | {v // u for u in (512, 4096, K, M, G, T) if v % u == 0})
    for p, i in files.items():
        vhdx = p.endswith("x"); add(i.length, i.length - 512)
        try: names = records.structures(i, vhdx)
        except Exception: names = []
        for a, b, s in names: add(a, b, b - a); n.update(int(d) for d in re.findall(r"\d+", s))
        if vhdx:
            try:
                for h in f.HEADERS: add(f.le(i, h + 8, 8), f.le(i, h + 64, 2), f.le(i, h + 68, 4), f.le(i, h + 72, 8))
                for e in f.items(i): at = f.region(i, f.META) + f.le(e_ := pages.Image(data=e), 16, 4); add(f.le(e_, 16, 4), f.le(e_, 20, 4), f.le(i, at, 4), f.le(i, at, 8))
                for e in f.entries(i): add(*e[:3], *e[4:7], len(e[7]), *(a for a, _ in e[7]))
                for k in range(4200): add(f.entry(i, k), f.entry(i, k) & 7)
            except (StopIteration, struct.error, ValueError): pass
        else:
            for at in (0, i.length - 512):
                b = i.get(at, 512)
                if len(b) == 512 and b[:8] == b"conectix": add(*struct.unpack(">IIQ", b[8:24]), *struct.unpack(">QQHBBI", b[40:64])); n.add(struct.unpack(">H", b[56:58])[0] * b[58] * b[59])
            if i.get(512, 8) == b"cxsparse":
                h = i.get(512, 1024); add(*struct.unpack_from(">QIII", h, 16)); add(*(f.be(i, f.table(i) + 4 * k, 4) for k in range(min(5000, f.be(i, 540, 4)))))
                for s in f.slots(i): add(*struct.unpack(">IIIIQ", s))
    d = x["disk"] or designs.OPENS.get(x["slug"])
    for r in d.runs if d else (): add(r[0], r[1], r[0] + r[1], r[0] + r[1] - 512)
    if d: add(d.size, d.sector)
    return n


def main(work, everything):
    designs.prepare(work); of = {}
    for s, x in designs.FIX.items():
        x["slug"] = s
        for c in x["cases"]: of.setdefault(c, []).append(s)
    for cat in ("vhd", "vhdx"):
        for l in open(f"{records.ROOT}/catalog/{cat}/cases.jsonl", encoding="utf-8"):
            r = json.loads(l); known = set()
            for s in of[r["id"]]: known |= facts({p: pages.Image.load(f"{work}/out/{s}/{p}") for p in designs.FIX[s]["files"]}, designs.FIX[s])
            c = r.get("cause") or {}; text = {"scenario": r["scenario"], "mistake": r["mistake"], "notes": r.get("notes", ""), "written": c.get("written", ""), "not written": c.get("not_written", ""), "fails": r["expected"].get("fails", "")}
            for k, t in text.items():
                t = SKIP.sub(" ", t); left = []
                for w in re.finditer(r"0x([0-9A-Fa-f]+)|(?<![\w.])(\d+)(?: (KiB|MiB|GiB|TiB))?(?![\w.]*\d)", t):
                    v = int(w[1], 16) if w[1] else int(w[2]) * {None: 1, "KiB": K, "MiB": M, "GiB": G, "TiB": T}[w[3]]
                    if v > (0 if everything else 8) and v not in known: left.append(w[0])
                if left: print(f"{r['id']} {k}: {', '.join(left)}   <- {t.strip()[:230]}")


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); main(sys.argv[1], "all" in sys.argv)
