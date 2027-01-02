"""finish.py WORK [SLUG ...]: the finished files of WORK/out into the image store, the sidecars of every fixture into images/vhd and images/vhdx, and readers.tsv, expect.tsv
and tally-rules.tsv of the two catalogs. With slugs only their sidecars are
written, and the tables whole. After build.py, machine.ps1 read and readers.py. Then expect.py images/<catalog>."""
import datetime, hashlib, json, os, shutil, sys
from pathlib import Path
import build, designs, pages, records
import fixturelib as fl, seekzstd
from forms import M
ROOT = Path(build.HERE).parents[3]
WINDOWS = {"name": "windows", "version": "Server 2025, 10.0.26100.32230 (vhdmp.sys 10.0.26100.1591)", "role": "driver"}
VPC = {"name": "virtual-pc", "version": "2004 SP1, 5.3.582.27", "role": "driver"}
TOOL = {"hyper-v": {"name": "windows-virtdisk", "version": WINDOWS["version"], "role": "format-tool"}, "qemu-img": {"name": "qemu-img", "version": "11.2.0", "pin": "v11.2.0", "role": "format-tool"},
        "vhd-util": {"name": "vhd-util", "version": "4.0.8", "pin": "v4.0.8", "role": "format-tool"}, "virtual-pc": {**VPC, "role": "format-tool"}}


def both(slug): return slug in designs.STRICT or slug in designs.OPENS or slug in designs.MAY_REFUSE
def stamp(t): return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
def put(path, text): path.write_bytes(text.encode())
def js(o): return json.dumps(o, ensure_ascii=False, indent=2) + "\n"


def listing(slug, d):
    """the range lines: what designs.py says the disk holds, without the bytes that have no right value"""
    for at, n, holds, h in d.ranges():
        for a, k in [u for u in designs.UNSAID.get(slug, []) if at <= u[0] < at + n]:
            assert holds != "data"
            if a > at: yield at, a - at, holds, h
            n -= a + k - at; at = a + k
        if n: yield at, n, holds, h


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 22): h.update(b)
    return h.hexdigest()


def sidecars(work, slug, x, cases):
    cat = slug.split("-")[0]; folder = ROOT / "images" / cat; folder.mkdir(parents=True, exist_ok=True); store = fl.image_dir(cat, True); images = []
    for k, (p, role) in enumerate(zip(x["files"], build.roles(slug))):
        src = Path(work, "out", slug, p); name = f"{slug}-img{k}.{cat}"; sha = digest(src); zst = store / (name + ".zst")
        if not (zst.is_file() and hashes.get(name) == sha):
            tmp = store / (name + ".zst.tmp"); seekzstd.compress(str(src), str(tmp), seekzstd.LEVEL, seekzstd.FRAME, 8); h = hashlib.sha256(); [h.update(b) for b in seekzstd.content(tmp)]
            assert h.hexdigest() == sha, name
            os.replace(tmp, zst); hashes[name] = sha
        images.append({"file": name, "role": role, "container": "none", "place": p, "bytes": src.stat().st_size, "sha256": sha})
    if slug in designs.FULL_PATH: images[0]["full_path"] = build.full_path(slug, pages.Image.load(f"{work}/out/{slug}/{x['files'][0]}"))
    d = x["disk"] or designs.OPENS.get(slug); driver = VPC if x.get("given") else WINDOWS
    head = {"format": cat} if d is None else {"format": cat, "bytes": d.size, "sector_size": d.sector}
    if d and (up := [i["file"] for i in images if i["role"] == "parent"]): head["parent_chain"] = up
    lines = [{"fixture": slug, "disk": head}]
    for at, n, holds, h in listing(slug, d) if d else (): lines.append({"range": [at, n], **({"sha256": h} if holds == "data" else {"zeros": True} if holds == "zeros" else {"errors": {"read": "EIO"}})})
    put(folder / f"{slug}.view.jsonl", "".join(json.dumps(l, ensure_ascii=False) + "\n" for l in lines))
    put(folder / f"{slug}.tally.json", js({"$schema": "../../schemas/fixture-tally-5.schema.json", "fixture": slug, "catalog": cat, "images": [
        {"file": i["file"], "role": i["role"], "tallied": not k, **({} if k else {"volume": {}, "objects": {}, "errors": []})} for k, i in enumerate(images)], "cases": {c: {"at": "volume"} for c in x["cases"]}}))
    rec = cases[x["cases"][0]]; route = routes[slug]; who = TOOL[records.steps(x["base"])[0]] if x["base"] and not x.get("given") else TOOL["virtual-pc" if x.get("given") else "qemu-img"]
    made = Path(work, "split" if x.get("given") else "made.full.pkg" if slug in designs.FULL_PATH else "made.pkg").stat().st_mtime; out = Path(work, "out", slug, x["files"][0]).stat().st_mtime
    on = {"windows-virtdisk": "hyperv-vm", "virtual-pc": "build-vm"}.get(who["name"], "linux-host")
    put(folder / f"{slug}.build.json", js({"$schema": "../../schemas/fixture-build-5.schema.json", "fixture": slug, "catalog": cat, "dependencies": [who], "log": sorted([
        {"timestamp": stamp(min(made, out)), "on": on, "kind": "note", "text": route["how"]},
        {"timestamp": stamp(out), "on": "windows-host", "kind": "run", "argv": ["python", "$REPO/.claude/skills/corpus-vhd/scripts/build.py", "$WORK"], "exit": 0, "ended": stamp(out), "cases_introduced": x["cases"]}],
        key=lambda e: e["timestamp"])}))
    e = rec["expected"]; facts = "files " + ", ".join(f"`{i['place']}` ({i['role']}, {i['bytes']} bytes)" for i in images)
    text = f"# {slug}\n\n**Facts:** {facts}. " + (f"It is {records.shows(d, slug)}." if d else "It is no disk that opens.") + "\n\n"
    if slug in designs.MAY_REFUSE: text += f"**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error ({designs.MAY_REFUSE[slug]}).\n\n"
    elif both(slug): text += "**Two answers are right:** the disk is refused with an error, or it reads exactly as the listing.\n\n"
    elif d is None: text += f"**Refused:** {e['fails']}.\n\n"
    if slug in designs.FULL_PATH: text += "**A full path:** the disk names its parent by a full Windows path alone, and the stored file has a placeholder there (`full_path` in the manifest). `lay-out.py` puts the real path in; or intercept the lookup, see `docs/using-the-sets.md`.\n\n"
    text += "".join(f"{c}: {cases[c]['scenario']}. {cases[c]['mistake']}.\n\n" for c in x["cases"]) + "".join(cases[c]["notes"] + "\n\n" for c in x["cases"] if slug in designs.TOLD) + ("Read by Virtual PC 2004 SP1" if x.get("given") else "Read by Windows Server 2025") + (", with an error, as expected.\n" if d is None or slug in designs.STRICT + list(designs.OPENS) else designs.READ.get(slug, ", with the data that was written") + ".\n")
    put(folder / f"{slug}.readme.md", text)
    def part(ext, **more): f = folder / f"{slug}.{ext}"; return [{"file": f.name, "bytes": f.stat().st_size, "sha256": digest(f), **more}]
    put(folder / f"{slug}.manifest.json", js({"$schema": "../../schemas/fixture-manifest-7.schema.json", "fixture": slug, "catalog": cat, **({"sector_size": 4096} if d and d.sector == 4096 else {}), "images": images,
        "views": part("view.jsonl", driver=driver["name"], mount=[]), "dumps": [], "tally": part("tally.json"), "dependencies": [driver]}))


def windows(slug, x, a):
    """the answer of the read-only open; where Windows gives none, since it would have to write (access denied), that of the writable one"""
    ro, rw = build.verdict(x, a["ro"]), build.verdict(x, a["rw"]); writable = slug in designs.PENDING or ro[1].startswith("open: 5 "); word, text = rw if writable else ro
    return RESULT[word], (text or "every range as written") + (f"; opened read-only: {ro[1]}" if writable and ro != rw else "")
RESULT = {"reads": "reads-as-valid", "error-on-access": "error-on-access", "refuses": "refuses", "opens": "not-detected", "timeout": "hangs", "crash": "crashes"}


def main(work, only=()):
    designs.prepare(work); routes.update(json.load(open(work + "/routes.json", encoding="utf-8"))); answers = build.answers(work); others = {}
    for l in open(work + "/readers.jsonl", encoding="utf-8"): r = json.loads(l); others.setdefault(r["id"], []).append(r)
    for cat in ("vhd", "vhdx"):
        folder = ROOT / "catalog" / cat; cases = {r["id"]: r for l in open(folder / "cases.jsonl", encoding="utf-8") for r in [json.loads(l)]}; rows, expect = [], []
        for slug, x in designs.FIX.items():
            if slug.split("-")[0] != cat: continue
            if not only or slug in only: sidecars(work, slug, x, cases)
            if x.get("given"): got = [("virtual-pc", VPC["version"], "system", "reader", *(("error-on-access", "the information page opens, the conversion of the disk ends with an error") if "dmg" in slug else ("reads-as-valid", "every sector as written, in the disk it was converted to")), "")]
            else: got = [("windows", "Server 2025 10.0.26100.32230", "system", "reader", *windows(slug, x, answers[slug]), "")]
            if slug in designs.FULL_PATH: assert build.verdict(x, answers[slug + " as stored"]["ro"])[0] == "refuses"; got = [(*got[0][:5], got[0][5] + ", the path replaced by the real one; as stored: refuses", "")]
            for r in others[slug]:
                if r["result"] == "checked": code = r["shows"].split(":")[0]; got.append((r["reader"], r["version"], "tool", "checker", "not-detected" if code == "exit 0" else "report-only", "" if x["cases"][0].find("-VAL-") < 0 and code == "exit 0" else build.short(r["shows"])[:160], r["seconds"])); continue
                if r["result"] == "too large": continue
                word, text = r["result"], build.short(r["shows"]); broken = "-VAL-" not in x["cases"][0]
                if word == "differs": word, text = "error-on-access" if " error " in text else "not-detected" if broken else "error-on-access", "differs: " + text
                else: word = RESULT[word]
                got.append((r["reader"], r["version"], "tool", "reader", word, text[:320] or "every range as written", r["seconds"]))
            if slug in designs.FULL_PATH: got[1:] = [(*g[:5], "as stored, for no Windows path is true where it runs: " + g[5], g[6]) for g in got[1:]]
            for c in x["cases"]:
                rows += [(c, slug, *g[:6], str(g[6]), "", "readers.py" if g[2] == "tool" else "machine.ps1" if g[0] == "windows" else "the disk wizard") for g in got]
                why = cases[c]["expected"].get("lenient_answer"); edits = "; ".join(f"{e['structure']} at {e['offset']}+{e['size']}" for e in routes[slug].get("edits", []))
                if slug in designs.STRICT or slug in designs.OPENS: expect += [(slug, c, "result", "refuses", why), (slug, c, "lenient", "[]", why)]
                elif both(slug): expect.append((slug, c, "may_refuse", designs.MAY_REFUSE[slug], why))
                if "-VAL-" in c: expect.append((slug, c, "form", cases[c]["scenario"], "the record's sentence"))
                elif len("; ".join(f"{e['structure']}: {e['field']} = {e['value']}" for e in routes[slug].get("edits", []))) not in range(1, 601): expect.append((slug, c, "edit", edits or cases[c]["scenario"], "the bytes are in the record's build" if edits else "made by the writer's own steps"))
        clean = lambda v: " ".join(str(v).split())
        def table(name, head, rs): put(folder / name, "\n".join("\t".join(map(clean, r)) for r in [head.split(), *sorted(rs)]) + "\n")
        table("readers.tsv", "case image reader version origin role result shows seconds memory_mb run", rows); table("expect.tsv", "fixture case key value why", expect)
        table("tally-rules.tsv", "id rule note", [(c, "-", "the form is in the design and the build's exact edits; no dump tool states it") for c in cases])
        done = {c for s, x in designs.FIX.items() for c in x["cases"]}; g = folder / "gaps.tsv"; put(g, "".join(l + "\n" for l in g.read_text(encoding="utf-8").split("\n") if l and not (l.split("\t")[0] in done and l.split("\t")[1] in ("image", "readers"))))
        print(cat, len(cases), "cases,", len({r[1] for r in rows}), "fixtures; without one:", sorted(set(cases) - done))


if __name__ == "__main__":
    routes = {}; keep = Path(sys.argv[1], "stored.json"); hashes = json.loads(keep.read_text()) if keep.is_file() else {}
    try: main(sys.argv[1], sys.argv[2:])
    finally: keep.write_text(json.dumps(hashes))
