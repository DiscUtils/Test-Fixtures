#!/usr/bin/env python3
"""build.py WORK [SLUG ...]: (in WSL) the writer's steps of the designs in WORK/made/<base>, then the edits; the finished files in WORK/out/<slug>/<place>, and
WORK/routes/<slug>.json with the commands and the exact edits. A base that is there is kept (qemu draws a new CID each time) as long as its steps are the same: remove its folder to
make it again. Every finished fixture passes its own checks; an edit changes the named bytes and nothing else."""
import hashlib, json, os, shutil, subprocess, sys, tempfile, time
import place
import content, designs, forms, pages
MOST = 1 << 30                          # bytes of real data that one base may hold


def given(name, r):
    """(offset, bytes, words) of a run"""
    if isinstance(r[1], bytes): return r[0], r[1], f"{len(r[1])} given bytes at {r[0]}, SHA-256 {hashlib.sha256(r[1]).hexdigest()}"
    at, n, who, which = (*r, 2)[:4]; return at, content.stream(name, who, at, n, which), f"{n} bytes of content {which} of {who} at {at}"


def raw(path, name, size, runs):
    words = []
    with open(path, "wb") as f:
        f.truncate(size)
        for r in runs: at, b, w = given(name, r); assert at + len(b) <= size; f.seek(at); f.write(b); words.append(w)
    return f"<raw file of {size} bytes: " + ("; ".join(words) if len(words) <= 12 else f"{len(words)} runs of content, as in the design") + ">"


def make(work, name):
    final = f"{work}/made/{name}"; told = hashlib.sha256(repr([tuple(v for v in s if not callable(v)) for s in designs.BASES[name]]).encode()).hexdigest()
    if os.path.isdir(final):
        kept = json.load(open(final + ".json"))
        if isinstance(kept, list): kept = {"steps": told, "log": kept}; json.dump(kept, open(final + ".json", "w"))      # of the pilot's build
        if kept["steps"] == told: return kept["log"]
        sys.exit(f"{name}: the steps are not the ones that made {final}: remove the folder and its .json to make the base again")
    tmp = final + ".tmp"; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp); log = []
    inside = ["unshare", "-rm", "sh", "-c", 'mount --bind . /srv && exec "$@"', "sh"] if "'/srv/" in repr(designs.BASES[name]) else []
    def run(argv, show=None):
        if inside: show = [*inside, *(show or [os.path.basename(argv[0]), *argv[1:]])]; argv = [*inside, *argv]
        r = subprocess.run(argv, cwd=tmp, capture_output=True, text=True)
        if r.returncode or "failed" in r.stdout + r.stderr: sys.exit(f"{name}: {' '.join(argv)}: {r.stdout}{r.stderr}")
        log.append({"time": time.time(), "argv": show or [os.path.basename(argv[0]), *argv[1:]]})
    img, io = place.QEMU + "/qemu-img", place.QEMU + "/qemu-io"
    for what, to, *s in designs.BASES[name]:
        os.makedirs(os.path.dirname(f"{tmp}/{to}") or tmp, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as d:
            if what == "create": run([img, "create", "-q", "-f", "vmdk", "-o", s[1], *(["-b", s[2], "-F", "vmdk"] if s[2] else []), to, *([str(s[0])] if s[0] is not None else [])])
            elif what == "write":
                args, show = [], []
                for k, r in enumerate(s[0]): at, b, w = given(name, r); open(f"{d}/{k}", "wb").write(b); args += ["-c", f"write -s {d}/{k} {at} {len(b)}"]; show += ["-c", f"write -s <{w}> {at} {len(b)}"]
                run([io, "-f", "vmdk", *args, to], ["qemu-io", "-f", "vmdk", *show, to])
            elif what == "zero": run([io, "-f", "vmdk", *(a for at, n in s[0] for a in ("-c", f"write -z {at} {n}")), to])
            elif what == "convert": w = raw(d + "/raw", name, s[0], s[2]); run([img, "convert", "-f", "raw", "-O", "vmdk", "-o", s[1], d + "/raw", to], ["qemu-img", "convert", "-f", "raw", "-O", "vmdk", "-o", s[1], w, to])
            elif what == "vmdk-convert":
                w = raw(d + "/raw", name, s[0], s[2]); test = s[3] if len(s) > 3 else lambda i: True; n = 1
                while run([place.CONVERT, *s[1], d + "/raw", to], ["vmdk-convert", *s[1], w, to]) or not test(pages.Image.load(f"{tmp}/{to}")):
                    os.remove(f"{tmp}/{to}"); log.pop(); n += 1
                    if n > 50: sys.exit(f"{name}: 50 runs of vmdk-convert, none as the design wants it")
            elif what == "text": open(f"{tmp}/{to}", "w", encoding="utf-8", newline="").write(s[0]); log.append({"time": time.time(), "argv": ["write-text", to, s[0]]})
            elif what == "extend": run(["truncate", "-s", str(s[0]), to])
            elif what in ("copy", "move"): run(["cp" if what == "copy" else "mv", s[0], to])
            else: sys.exit(f"{name}: no such step: {what}")
    real = sum(os.stat(f"{a}/{x}").st_blocks * 512 for a, _, c in os.walk(tmp) for x in c)
    if real > MOST: sys.exit(f"{name}: {real} bytes of real data, above {MOST}")
    json.dump({"steps": told, "log": log}, open(final + ".json", "w")); os.rename(tmp, final); return log


def main(work, only):
    for d in ("made", "out", "routes"): os.makedirs(f"{work}/{d}", exist_ok=True)
    for slug in designs.chosen(only):
        x = designs.FIX[slug]; log = make(work, x["base"]); home = f"{work}/made/{x['base']}"; made = {os.path.relpath(f"{a}/{n}", home) for a, _, c in os.walk(home) for n in c}; named = {*x["files"], *x["gone"]}
        assert made == named, f"{slug}: made {sorted(made)}, and the design names {sorted(named)}"
        files = {p: pages.Image.load(f"{home}/{p}") for p in x["files"]}; old = {p: i.copy().clean() for p, i in files.items()}; edits = x["edit"](files) if x["edit"] else []
        for check in x["checks"]: check(files)
        edits += [{"structure": f"file {p}", "field": "presence", "offset": 0, "size": os.path.getsize(f"{home}/{p}"), "value": "left out", "was": None} for p in x["gone"]]; undone = forms.undo_all(files, edits)
        for p in files: assert undone[p].clean().pages == old[p].pages and undone[p].length == old[p].length, f"{slug}: {p}: more changed than the edits say"
        shutil.rmtree(f"{work}/out/{slug}", ignore_errors=True)
        for p, i in files.items(): os.makedirs(os.path.dirname(f"{work}/out/{slug}/{p}"), exist_ok=True); i.save(f"{work}/out/{slug}/{p}")
        json.dump({"log": log, "edits": edits, "time": time.time()}, open(f"{work}/routes/{slug}.json", "w"), indent=1); print(slug, "built,", len(files), "file(s),", len(edits), "edit(s)")


if __name__ == "__main__": main(sys.argv[1], sys.argv[2:])
