"""records.py WORK: writes what was built into the records of catalog/vhd and catalog/vhdx: the route with its exact edits (the finished file against its
base), what the disk shows, the files, and the second accepted answer. Run after build.py; the sentences of a case stay as they are."""
import hashlib, json, os, re, struct, sys
import build, designs, forms as f, pages
from bases import WIN, HOLD, OPEN, SHELL, FULL
from forms import K, M, G, T
ROOT = os.path.join(build.HERE, "../../../..")
OPTION = {"vhd": "hyperv:", "vhdx": "hyper-v:"}


def size(n):
    for u, w in ((T, "TiB"), (G, "GiB"), (M, "MiB"), (K, "KiB")):
        if n >= u and n % u == 0: return f"{n // u} {w}"
    return f"{n} bytes"


def structures(i, vhdx):
    """[(start, end, name)] of a file, the small ones first"""
    out = []
    if not vhdx:
        end = i.length - 512
        out.append((end, end + 512, "footer"))
        try:
            h = f.head(i)
            if i.get(h, 8) != b"cxsparse": return out
            out += [(0, 512, "footer copy"), (h, h + 1024, "dynamic header")]; t, n, size_ = f.table(i), f.be(i, h + 28, 4), f.be(i, h + 32, 4)
            for k, s in enumerate(f.slots(i)):
                if any(s): at, room = struct.unpack(">Q", s[16:])[0], struct.unpack(">I", s[4:8])[0]; out.append((at, at + max(room if room >= 512 else room * 512, 512), f"parent locator data of entry {k}"))
            out.append((t, t + (4 * n + 511) // 512 * 512, "BAT")); bits = (size_ // 512 // 8 + 511) // 512 * 512
            for k in range(min(n, 100000)):
                e = f.be(i, t + 4 * k, 4)
                if e != 0xFFFFFFFF and e: out += [(e * 512, e * 512 + bits, f"sector bitmap of block {k}"), (e * 512 + bits, e * 512 + bits + size_, f"block data of block {k}")]
        except (struct.error, ValueError, OverflowError): pass
        return out
    out = [(0, 64 * K, "file type identifier"), (64 * K, 68 * K, "header 1"), (128 * K, 132 * K, "header 2"), (192 * K, 256 * K, "region table 1"), (256 * K, 320 * K, "region table 2")]
    try:
        base, n = f.log_place(i); out.append((base, base + n, "log")); m, t = f.region(i, f.META), f.bat(i)
        out += [(m, m + 64 * K, "metadata table"), (m + 64 * K, m + M, "metadata region"), (t, t + next(r[2] for r in f.regions(i) if r[0] == f.BAT), "BAT")]
        at, _ = f.item_at(i, f.PARAMS); block = f.le(i, at, 4); s, _ = f.item_at(i, f.SIZE); a, _ = f.item_at(i, f.LOGICAL); ratio = (1 << 23) * f.le(i, a, 4) // block
        count = (f.le(i, s, 8) + block - 1) // block
        for k in [*range(min(count + count // ratio + 2, 70000)), 4096]:
            e = f.entry(i, k)
            if e >> 20: out.append((e >> 20 << 20, (e >> 20 << 20) + M, f"sector bitmap block {k // (ratio + 1)}") if k % (ratio + 1) == ratio else (e >> 20 << 20, (e >> 20 << 20) + block, f"payload block {k - k // (ratio + 1)}"))
    except (struct.error, StopIteration, ValueError, ZeroDivisionError, TypeError): pass
    return out


def value(b):
    return "fill 0x%02x" % b[0] if len(b) > 8 and b.count(b[0]) == len(b) else "bytes " + b.hex() if len(b) <= 64 else f"{len(b)} bytes with the SHA-256 {hashlib.sha256(b).hexdigest()}"


def edits(old, new, vhdx, place):
    """the edits that make `new` of `old`, one for each structure that differs"""
    names = structures(new, vhdx); there = {(a, n) for a, _, n in names}; names += [(a, b, n if (a, n) in there else n + " (its old place)") for a, b, n in structures(old, vhdx)]; found = {}; what = f" of {place}" if place else ""
    Z = bytes(pages.PAGE)
    for p in sorted(set(old.pages) | set(new.pages)):
        a, b = bytes(old.pages.get(p, Z)), bytes(new.pages.get(p, Z)); at = p * pages.PAGE
        if a == b or at >= new.length: continue
        d = [k for k in range(min(pages.PAGE, new.length - at)) if a[k] != b[k] or at + k >= old.length]
        for k in d:
            s = next(((x, n) for x, y, n in names if x <= at + k < y), None) or (0, "file")
            lo, hi = found.get(s, (at + k, 0)); found[s] = (min(lo, at + k), max(hi, at + k))
    out = [{"structure": n + what, "field": "the bytes that change", "offset": lo - x, "size": hi - lo + 1, "value": value(new.get(lo, hi - lo + 1))} for (x, n), (lo, hi) in sorted(found.items(), key=lambda q: q[1])]
    if new.length < old.length: out.append({"structure": "file" + what, "field": "its end", "offset": new.length, "size": old.length - new.length, "value": "truncate"})
    return out


def steps(name):
    """how the writer made the base, and the writer"""
    if name in OPEN:
        o = OPEN[name]; who = "vhd-util" if name in designs_shell() else "qemu-img"
        return who, f"A raw file of {o['size']} bytes with content at " + ", ".join(f"{r[0]}+{r[1]}" for r in o["runs"]) + f"; `qemu-img convert -f raw -O {o['fmt']} -o {o['options']}` (11.2.0)" + ("; then " + shell(name) if who == "vhd-util" else "")
    if name in ("vhd-val-bat-008", "vhd-dmg-bitmap-009"): return "vhd-util", shell(name)
    words = {"create": lambda s: f"create {s[1]}: {s[2]} bytes, " + ("fixed" if s[6] else f"block {s[3]}, sector {s[4]}"), "child": lambda s: f"create {s[1]} as a child of {s[2]}" + (f", block {s[3]}" if s[3] else ""),
             "write": lambda s: f"write {s[1]} at {s[2]}+{s[3]}", "every": lambda s: f"write {s[1]} from {s[2]} on every {s[3]} bytes {s[4]}, {s[5]} times", "zero": lambda s: f"write zeros to {s[1]} at {s[2]}+{s[3]}",
             "resize": lambda s: f"resize {s[1]} to {s[2]}", "bytes": lambda s: f"write another disk file into {s[1]} at {s[2]}", "mkdir": lambda s: f"folder {s[1]}", "move": lambda s: f"move {s[1]} to {s[2]}", "copy": lambda s: f"copy {s[1]} to {s[2]}"}
    text = "virtdisk on Windows Server 2025 (what New-VHD calls): " + "; ".join(words[s[0]](s) for s in WIN[name])
    if name in FULL: text = text.replace(FULL[name], "the far parent").replace(FULL[name].rpartition("\\")[0], "for it on another drive, X:, whose path fills the parent's full path up to 200 characters")
    if name in HOLD: text += "; attach it for writing; write through at " + ", ".join(f"{s[1]}+{s[2]}" for s in HOLD[name][:6]) + (f" and so on, {len(HOLD[name])} writes" if len(HOLD[name]) > 6 else "") + "; cut the machine's power with the disk attached, so that the log waits"
    return "hyper-v", text
def shell(name): return "; ".join(x.split("; ", 1)[-1] for x in SHELL.split("\n") if name + '"' in x).replace("$VHDUTIL", "vhd-util").replace("$QEMU", "qemu-img")
def designs_shell(): return SHELL


def shows(d, slug):
    who = lambda r: "the content of " + {"/image": "the disk", "/parent": "the parent", "/base": "the base", "/middle": "the middle disk"}.get(r[4], str(r[4])) if r[2] == "content" else "given bytes"
    runs = [r for r in d.runs if r[2] in ("content", "bytes")]
    text = f"a disk of {size(d.size)} with {d.sector}-byte sectors: "
    if len(runs) > 12:
        text += f"{len(runs)} stretches of content, " + " and ".join(sorted({who(r) for r in runs}))
    else: text += "; ".join(f"{who(r)} at {r[0]}+{r[1]}" for r in runs)
    parts = [text] if runs else []; bad = lost(d, slug)
    if bad: parts.append(("" if runs else text) + f"an error for every sector of {bad}")
    if slug in designs.UNSAID: parts.append("no right value, so none in the listing, for " + ", ".join(f"{a}+{n}" for a, n in designs.UNSAID[slug]) + f" ({designs.WHY[slug]})")
    if any(r[2] == "zero" for r in d.runs): parts.append("zeros elsewhere" if parts else text + "zeros everywhere")
    return "; ".join(parts)


def lost(d, slug):
    """the bytes that have to give an error, without the ones that have no right value"""
    out = []; runs = d.runs
    for a, n in designs.UNSAID.get(slug, []): runs = [p for r in runs for p in ([r] if a + n <= r[0] or r[0] + r[1] <= a else [[r[0], a - r[0], *r[2:]], [a + n, r[0] + r[1] - a - n, *r[2:]]]) if p[1] > 0]
    for r in runs:
        if r[2] == "error":
            if out and out[-1][0] + out[-1][1] == r[0]: out[-1][1] += r[1]
            else: out.append([r[0], r[1]])
    return ", ".join(f"{a}+{n}" for a, n in out)


NONE = {"VHD-CHK-FOOTER-007": "a fixed disk has no other footer", "VHD-CHK-HEADER-002": "the dynamic header has no copy", "VHDX-CHK-REGION-003": "no table is left with a right checksum",
        "VHDX-CHK-HEADER-004": "the disk reads by the other header, whose checksum is right", "VHDX-CHK-LOG-038": "to show the state in place without a word is wrong"}      # why a wrong checksum has one answer


def route(slug, base, old_sum, given):
    """(how an image is made as a build entry, the writer)"""
    x = designs.FIX[slug]; vhdx = slug.startswith("vhdx")
    if x.get("given"): return given, "virtual-pc"
    if not x["base"]: return {"by": "writer", "writer": "qemu-img", "options": ["convert", "-f", "raw", "-O", "raw"], "era": "latest", "how": f"A raw file of 64 KiB of content, copied under the name {x['files'][0]}: it holds nothing of the format."}, None
    who, how = steps(x["base"])
    if slug == "vhd-chk-parent-009": how += "; other.vhd is another disk of qemu-img, with content at 0+2097152"
    if not x["edit"]: return {"by": "writer", "writer": who, "options": [], "era": "latest", "how": how}, who
    files = {p: base[f"{x['base']}/{p}"] for p in x["files"]}; done = {p: i.copy() for p, i in files.items()}; x["edit"](done); ed = []
    for p in x["files"]: ed += edits(files[p].clean(), done[p].clean(), vhdx, p if len(files) > 1 else None)
    return {"by": "field-edit", "base": "fresh image", "checksum": old_sum or "none", "edits": ed, "how": how}, who


def main(work):
    base = build.bases(work); designs.prepare(work); of = {}; routes = {}
    for s, x in designs.FIX.items():
        for c in x["cases"]: of.setdefault(c, []).append(s)
    for cat in ("vhd", "vhdx"):
        path = f"{ROOT}/catalog/{cat}/cases.jsonl"; recs = [json.loads(l) for l in open(path, encoding="utf-8")]
        for r in recs:
            if r["id"] not in of: print("no design", r["id"]); continue
            slug = of[r["id"]][0]      # a case with two images: the record's sentences are about both, `shows` about the first
            x = designs.FIX[slug]; d = x["disk"]; e = r["expected"]; broken = r["class"] != "VAL"; old_sum = "recompute" if r["id"] == "VHD-CHK-FOOTER-001" else next((b["checksum"] for b in r["build"] if b.get("checksum")), None)
            given = r["build"][0]; r["build"] = []
            for s in of[r["id"]]: routes[s], w = route(s, base, old_sum, given); r["build"].append(routes[s]); who = w if s == slug else who
            win = WIN.get(x["base"], []) if x["base"] else []; q = []
            if any(s[0] == "child" for s in win): q.append((OPTION[cat] + "-Differencing", "true"))
            if any(s[0] == "create" and s[4] == 4096 for s in win): q.append((OPTION[cat] + "-LogicalSectorSizeBytes", "4096"))
            if who == "qemu-img" and x["base"] in OPEN: q += [("qemu-img:" + o.split("=")[0], o.split("=")[1]) for o in OPEN[x["base"]]["options"].split(",")]
            r.pop("requires", None); r.pop("variants", None)
            if q: r["requires"] = [{"option": a, "value": b} for a, b in q]
            if len(x["files"]) > 1: r["files"] = [{"role": w} for w in build.roles(slug)]
            else: r.pop("files", None)
            opens = designs.OPENS.get(slug)
            if d: e["shows"] = shows(d, slug)
            strict = slug in designs.STRICT or slug in designs.OPENS
            if strict:
                e["result"] = "refuses"; part = lost(opens or d, slug); e["fails"] = "the whole disk"
                e["still_reads"] = "nothing: the disk does not open" ; e["lenient_answer"] = "A reader that opens the disk all the same gives " + (f"an error for every sector of {part} (bytes), never zeros or other data, and the rest as listed." + (f" What it gives for {', '.join(f'{a}+{n}' for a, n in designs.UNSAID[slug])} is not compared: {designs.WHY[slug]}." if slug in designs.UNSAID else "") if part else "the content that was written.")
                if opens: e["shows"] = shows(opens, slug)
            elif slug in designs.MAY_REFUSE:
                e["result"] = "reads-as-valid"
                e["lenient_answer"] = f"A reader may refuse the disk with a clear message: {designs.MAY_REFUSE[slug]}."
            elif (r.get("check") or {}).get("kind") == "checksum": e["lenient_answer"] = "none: " + NONE[r["id"]]
            elif slug != "vhdx-val-bat-002": e.pop("lenient_answer", None)
            if slug == "vhdx-val-bat-002": e["lenient_answer"] = "The undefined block at 1048576+1048576 reads as zeros or as any data, and is not compared."
            if broken and e["result"] == "reads-as-valid": e["fails"] = "none"; e["still_reads"] = "the whole disk"
            n = re.sub(r"[^.]*\b([Uu]nobserved|until step 7|[Nn]o open reader proves|no outside reader proves)[^.]*\.?", "", r.get("notes", "")).strip(" .;")
            if n: r["notes"] = n + "."
            else: r.pop("notes", None)
        open(path, "w", encoding="utf-8", newline="\n").writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in recs)
        json.dump(routes, open(work + "/routes.json", "w", encoding="utf-8"), ensure_ascii=False)
        print(cat, len(recs), "records", max(len(b.get("edits", [])) for r in recs for b in r["build"]), "edits at most")


if __name__ == "__main__": main(sys.argv[1])
