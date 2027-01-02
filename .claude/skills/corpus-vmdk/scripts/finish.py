#!/usr/bin/env python3
"""finish.py WORK [SLUG ...]: (on Windows: Python 3.14 has zstd) the finished files of WORK/out into the image store, the sidecars of each fixture into images/vmdk, and its rows
of readers.tsv and expect.tsv; the rows of other fixtures stay as they are. Run by fixture.py, which holds the lock. WORK is the WSL folder as a \\wsl.localhost path. After build.py and
readers.py; then mistakes.py and expect.py. --remove SLUG ...: takes these fixtures out again (sidecars, stored images, rows)."""
import datetime, hashlib, json, os, sys
from pathlib import Path
import place
import casebook, designs, forms, pages, records, seekzstd
import fixturelib as fl
from fixturelib import atomic_write_text
QEMU = {"name": "qemu", "version": "11.2.0", "role": "driver"}
TOOLS = {"qemu-img": {"name": "qemu-img", "version": "11.2.0", "pin": "v11.2.0", "role": "format-tool"}, "vmdk-convert": {"name": "vmdk-convert", "version": "0.3.13", "pin": "v0.3.13", "role": "format-tool"}}
CATALOG, FOLDER = place.ROOT / "catalog/vmdk", place.ROOT / "images/vmdk"


def stamp(t): return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
def js(o): return json.dumps(o, ensure_ascii=False, indent=2) + "\n"
def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 22): h.update(b)
    return h.hexdigest()


def stored(src, name):
    """the file in the store as .zst, unpacked once to see that it is the same; (bytes, sha256)"""
    dest = fl.image_dir("vmdk", True) / (name + ".zst"); sha = digest(src); same = lambda p: hashlib.sha256(b"".join(seekzstd.content(p))).hexdigest() == sha if src.stat().st_size < 1 << 28 else digest_of(p) == sha
    if not (dest.is_file() and same(dest)):
        tmp = dest.with_name(dest.name + ".tmp"); seekzstd.compress(str(src), str(tmp), seekzstd.LEVEL, seekzstd.FRAME, 8); assert same(tmp), name; os.replace(tmp, dest)
    return src.stat().st_size, sha
def digest_of(p): h = hashlib.sha256(); [h.update(b) for b in seekzstd.content(p)]; return h.hexdigest()


BLIND = {"child": "7-Zip reads no child disk, sound or not", "flat": "vmdkmount reads no monolithicFlat disk, sound or not", "stream": "7-Zip reads no stream without a marker before its tables, sound or not"}
def blind(x, a, image):
    """why a refusal says nothing about the case: the reader refuses the sound disk of this kind too"""
    if a["role"] != "reader" or a["result"] != "refuses": return ""
    if a["reader"] == "7zip" and "parent" in (*x["files"].values(), *x["gone"].values()): return BLIND["child"]
    if a["reader"] == "libvmdk" and "Unsupported disk type" in a["shows"]: return BLIND["flat"]
    number = lambda at, n: int.from_bytes(image.get(at, n), "little")
    if a["reader"] == "7zip" and image.get(0, 4) == b"KDMV" and number(8, 4) >> 17 & 1 and (gd := number(56, 8)) != (1 << 64) - 1 and number(gd * 512 - 500, 4) != 2: return BLIND["stream"]
    return ""
def result(x): return "refuses" if x["refuses"] else "error-on-access" if any(r[2] == "error" for r in x["disk"].runs) else "reads-as-valid"
def drop(slugs):
    """takes the files of fixtures out of images/vmdk and the store"""
    for folder in (FOLDER, fl.image_dir("vmdk")):
        for s in slugs:
            for p in [*folder.glob(s + ".*"), *folder.glob(s + "-img*")]: p.unlink()


def sidecars(work, slug, cases, answers):
    x = designs.FIX[slug]; d = x["disk"]; route = json.load(open(work / "routes" / f"{slug}.json", encoding="utf-8")); images = []; writers = [w for w in TOOLS if any(s["argv"][0] == w for s in route["log"])]; FOLDER.mkdir(parents=True, exist_ok=True)
    for k, (p, role) in enumerate(x["files"].items()):
        n, sha = stored(work / "out" / slug / p, f"{slug}-img{k}.vmdk"); images.append({"file": f"{slug}-img{k}.vmdk", "role": role, "container": "none", "place": p, "bytes": n, "sha256": sha})
    if x["full"]: images[0]["full_path"] = designs.full_path(x, {p: pages.Image.load(work / "out" / slug / p) for p in x["files"]})
    missing = [{"device": len(images) + k, "role": role} for k, role in enumerate(x["gone"].values())]
    head = {"format": "vmdk", **({"bytes": d.size, **({} if d.sector_open else {"sector_size": d.sector})} if d else {})}
    if up := [i["file"] for i in images if i["role"] == "parent"]: head["parent_chain"] = up
    put = lambda ext, text: atomic_write_text(FOLDER / f"{slug}.{ext}", text)
    put("view.jsonl", "".join(json.dumps(l, ensure_ascii=False) + "\n" for l in [{"fixture": slug, "disk": head}, *(designs.listing(d) if d else ())]))
    put("tally.json", js({"$schema": "../../schemas/fixture-tally-5.schema.json", "fixture": slug, "catalog": "vmdk", "images": [
        {"file": i["file"], "role": i["role"], "tallied": not k, **({} if k else {"volume": {}, "objects": {}, "errors": []})} for k, i in enumerate(images)], "cases": {c: {"at": "volume"} for c in x["cases"]}}))
    log = [{"timestamp": stamp(s["time"]), "on": "linux-host", "kind": "run", "argv": s["argv"], "exit": 0, "ended": stamp(s["time"]), **({} if route["edits"] else {"cases_introduced": x["cases"]})} for s in route["log"]]
    if route["edits"]:
        log.append({"timestamp": stamp(route["time"]), "on": "linux-host", "kind": "note", "text": "build.py edits: " + "; ".join(map(forms.tell, route["edits"]))})
        log.append({"timestamp": stamp(route["time"]), "on": "linux-host", "kind": "run", "argv": ["python3", "$REPO/.claude/skills/corpus-vmdk/scripts/build.py", "$WORK", slug], "exit": 0, "ended": stamp(route["time"]), "cases_introduced": x["cases"]})
    if missing: log.append({"timestamp": stamp(route["time"]), "on": "linux-host", "kind": "note", "text": "devices: " + ", ".join(f"{slug}-img{m['device']}.dd {m['role']} missing" for m in missing)})      # the form that fixturelib reads
    put("build.json", js({"$schema": "../../schemas/fixture-build-5.schema.json", "fixture": slug, "catalog": "vmdk", "dependencies": [TOOLS[w] for w in writers] or [TOOLS["qemu-img"]], "log": log}))
    told = records.sentences(x, cases)
    text = f"# {slug}\n\n**Facts:** files " + ", ".join(f"`{i['place']}` ({i['role']}, {i['bytes']} bytes)" for i in images) + ". " + ("It is refused" + (", or read as " if d else ". It is ") if x["refuses"] else "It is ") + designs.shows(d) + ".\n\n" + (f"Left out: {', '.join(f'`{p}` ({r})' for p, r in x['gone'].items())}.\n\n" if x["gone"] else "")
    if x["full"]: text += f"**A full path:** the disk names its parent by a full path alone, and the stored file has a placeholder there (`full_path` in the manifest). `lay-out.py` puts the real path in; or intercept the lookup, see `docs/using-the-sets.md`.\n\n"
    for c in x["cases"]:
        r = cases[c]; text += f"{c}: {r['scenario']}. {r['mistake']}.\n\n"
        if x["refuses"] and d: text += f"**Two answers are right:** to refuse the disk, or the listing: {told[c]['lenient']}.\n\n"
        elif x["may_refuse"]: text += f"**Two answers are right:** the listing, or to refuse the disk: {x['may_refuse']}.\n\n"
        elif x["lenient"]: text += f"**Two answers are right:** the listing, or: {told[c]['lenient']}.\n\n"
    read = {a["reader"]: a["result"] for a in answers if a["role"] == "reader"}; what = {a["reader"]: a["shows"] for a in answers}; good = [a["reader"] for a in answers if a["role"] == "reader" and a["result"] == result(x) and not a["blind"]]; own = tuple({"qemu-img": "qemu", "vmdk-convert": "open-vmdk"}[w] for w in writers); others = [n for n in good if not n.startswith(own)]
    text += "Confirmed by " + (", ".join(good) or "no outside reader") + (". qemu is the writer too" + ("" if others else ": only the writer itself read it back") if len(others) < len(good) else "") + "."
    text += "".join(f" {n}: {w} ({next((a['blind'] for a in answers if a['reader'] == n and a['blind']), what[n])})." for n, w in read.items() if n not in good) + "".join(f" {c}: no outside reader shows {w}; they confirm the data and the size only." for c, w in x["unread"].items()) + " No VMware program has read it.\n"; put("readme.md", text)
    def part(ext, **more): f = FOLDER / f"{slug}.{ext}"; return [{"file": f.name, "bytes": f.stat().st_size, "sha256": digest(f), **more}]
    put("manifest.json", js({"$schema": "../../schemas/fixture-manifest-7.schema.json", "fixture": slug, "catalog": "vmdk", "images": images, **({"missing_devices": missing} if missing else {}), "views": part("view.jsonl", driver="qemu", mount=[]), "dumps": [], "tally": part("tally.json"), "dependencies": [QEMU]}))


def table(name, head, rows, mine):
    """the rows of the finished fixtures replaced, the others kept; mine(row): whether a row is theirs"""
    path = CATALOG / name; old = [l.split("\t") for l in path.read_text(encoding="utf-8").splitlines()[1:]] if path.is_file() else []; clean = lambda v: " ".join(str(v).split())
    atomic_write_text(path, "".join("\t".join(r) + "\n" for r in [head.split(), *sorted({tuple(map(clean, r)) for r in [*(o for o in old if not mine(o)), *rows]})]))


def main(work, slugs):
    whole = not slugs; slugs = designs.chosen(slugs); cases = {r["id"]: r for l in open(CATALOG / "cases.jsonl", encoding="utf-8") for r in [json.loads(l)]}; rows, expect = [], []; answers = {}
    for s in slugs: answers[s] = [json.loads(l) for l in open(work / "readers" / f"{s}.jsonl", encoding="utf-8")]
    for slug in slugs:
        x = designs.FIX[slug]; image = pages.Image.load(work / "out" / slug / next(iter(x["files"])))
        for a in answers[slug]: a["blind"] = blind(x, a, image)
        sidecars(work, slug, cases, answers[slug])
        told = records.sentences(x, cases); route = json.load(open(work / "routes" / f"{slug}.json"))
        for c in x["cases"]:
            rows += [(c, slug, a["reader"], a["version"], "tool", a["role"], a["result"], a["shows"] + (f"; {a['blind']}" if a["blind"] else "") + (f"; does not show {x['unread'][c]}" if c in x["unread"] and a["role"] == "reader" and a["result"] == "reads-as-valid" else ""), a["seconds"], a["memory_mb"], "readers.py") for a in answers[slug]]; t = told[c]
            if "-VAL-" in c: expect.append((slug, c, "form", cases[c]["scenario"], "the record's sentence"))
            else:
                text = x["say"].get("edit") or "; ".join(map(forms.tell, route["edits"])); text = text if len(text) <= 600 else "; ".join(f"{e['structure']} ({e['field']})" for e in route["edits"]); assert len(text) <= 600, f"{slug}: say=dict(edit=...) in 600 characters"
                expect.append((slug, c, "edit", text or cases[c]["scenario"], "the build's exact edits" if text else "made by the writer's own steps"))
            if x["refuses"]: expect.append((slug, c, "result", "refuses", "the disk is refused" + (", or read as the listing says" if x["disk"] else "")))
            if (changes := designs.lenient(slug)) is not None: expect.append((slug, c, "lenient", json.dumps(changes), t["lenient"]))
            if x["may_refuse"]: expect.append((slug, c, "may_refuse", x["may_refuse"], "the record's second answer"))
            expect += [(slug, c, k, t[k], "the record's sentence, without the byte values of its example run") for k in ("fails", "still_reads") if "-VAL-" not in c and t[k] != cases[c]["expected"].get(k)]
    mine = lambda s: s in slugs or whole and s not in designs.FIX
    table("readers.tsv", "\t".join(casebook.READER_COLUMNS), rows, lambda o: mine(o[1])); table("expect.tsv", "fixture case key value why", expect, lambda o: mine(o[0]))
    table("tally-rules.tsv", "id rule note", [(c, "-", "the form is in the design and its check, and in the build's exact edits; no dump tool states it") for c in cases], lambda o: True)
    if not (CATALOG / "facts.md").is_file(): atomic_write_text(CATALOG / "facts.md", "# Facts of the `vmdk` tally\n\nNone: no dump tool states the forms. What an image holds is asserted by its design's check before it is stored, and stands in its build record (`images/vmdk/<fixture>.build.json`) and in `readers.tsv`.\n")
    done = {c for x in designs.FIX.values() for c in x["cases"]}; print("finish:", len(slugs), "fixture(s);", len(set(cases) - done), "of", len(cases), "cases have no design yet")


def remove(slugs):
    assert slugs; drop(slugs)
    for name, head, k in (("readers.tsv", "\t".join(casebook.READER_COLUMNS), 1), ("expect.tsv", "fixture case key value why", 0), ("proof-kinds.tsv", "image case mistake kind shows", 0)): table(name, head, [], lambda o: o[k] in slugs)


if __name__ == "__main__": remove(sys.argv[2:]) if sys.argv[1] == "--remove" else main(Path(sys.argv[1]), sys.argv[2:])
