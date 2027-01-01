"""The dry run of make-designs.py: a design's steps on a scratch copy, no fixture and no build record. See `try` in its usage."""
import subprocess
import os
import contextlib
import io
import json
import re
import shutil
import sys
import types
from pathlib import Path

import envlib as el
import oldkernel
import prepare as pp
import breaks
import build
import casebook
import recordedits
import tally
import tally_udf as tu
import udfedit
import recipesteps as rs
import wrongreaders


FINDING = re.compile(r"udfinfo: (?:Warning|Error): ")
LINES = Path(__file__).resolve().parents[4] / "catalog" / "udf" / "checker-lines.tsv"


UDFINFO = None


def edit(img, argv):
    """One host step on the image; the reason when it fails"""
    if argv[0] == "truncate" and argv[1] == "--size" and argv[3] == "$IMG":
        with open(img, "r+b") as f:
            f.truncate(el.parse_size(argv[2]))         # shorter for a step with "cut"
        return None
    if argv[0] == "mkudffs":
        tool = next(Path("/opt/corpus/tools/udftools-2.3").glob("*bin/mkudffs"))
        r = subprocess.run([str(tool), *(str(img) if w == "$IMG" else w for w in argv[1:])], capture_output=True, text=True)
        return (r.stdout + r.stderr).strip()[-300:] if r.returncode else None
    if argv[0] != "$UDFEDIT" or argv[1] != "$IMG":
        return f"a host step this dry run does not know: {argv[0]}"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            udfedit.main([str(img), *argv[2:]])
    except (udfedit.Missing, udfedit.Usage, tu.Unreadable, ValueError, KeyError, IndexError, rs.struct.error) as x:
        return f"{type(x).__name__}: {x}"
    return None


def held(img, rules):
    f = tally.file_facts(tu, img, [])
    return tally.found_all(dict(f, objects=recordedits.listed(f)), rules, tu.VOLUME_PREFIXES)


def own(cid, where, folder=False):
    """Whether one of the places a rule holds at is the case's: the volume, its folder, or, for a case without one (`folder`), an object
    outside every case's folder"""
    if not where:
        return False
    homes = [f"/cases/{n}" for n in casebook.folders(breaks.CAT, cid)]      # a disk may hold an older name
    return where == "volume" or any(p in homes or p.startswith(tuple(h + x for h in homes for x in "/:")) or not folder and not p.startswith("/cases/") for p in where)


def last_boot(d):
    """The number of steps up to the last one in the VM"""
    return max((n + 1 for n, s in enumerate(d["steps"]) if s.get("where") != "host"), default=0)


def vm(d, img, folder):
    """The VM steps, as the engine runs them: the volume opened once by prepare, then a boot for each group. The host steps before the last
    boot are made here: they are of the volume that the driver then writes to. Returns the kernel's lines."""
    cfg, said = d["configuration"], []
    old = oldkernel.needed(el.kernel())
    one = pp.one_boot(d)                                       # the first group makes /cases itself
    if one:
        res = {"dmesg": []}
    elif old:
        res = oldkernel.boot(img, oldkernel.steps_of([{"argv": ["mkdir", "$MOUNT/cases"]}], cfg["mount"], None, d["slug"]), el.kernel(), folder, "prepare")
    else:
        res = el.vm_job(img, ["prepare", *pp.mount_args(cfg)], work=folder, label="prepare")
    said += el.kernel_problems(res["dmesg"])
    for n, (where, group) in enumerate(build.phases(d["steps"][:last_boot(d)])):
        if n == 0 and one:
            group = [{"argv": ["mkdir", "$MOUNT/cases"]}, *group]
        if where != "vm":
            for s in group:
                why = edit(img, s["argv"])
                if why:
                    raise el.Fatal(f"{' '.join(s['argv'][2:])[:70]}: {why}")
            continue
        if old:
            res = oldkernel.boot(img, oldkernel.steps_of(group, cfg["mount"], None, d["slug"]), el.kernel(), folder, f"steps-{n}")
        else:
            f = folder / f"steps-{n}.jsonl"
            f.write_text("".join(json.dumps({"case": s.get("case") or [], "argv": build.crash_argv(s) if "crash" in s else s["argv"]}) + "\n" for s in group), encoding="utf-8")
            res = el.vm_job(img, ["steps", *pp.mount_args(cfg), "--seed", d["slug"], "--file", f], work=folder, label=f"steps-{n}", crash="crash" in group[-1])
        said += el.kernel_problems(res["dmesg"])
    return said


def broken(w, img, base, host, tried, accepted):
    """[(cases, reason)] of the descriptors the edits leave with a wrong checksum or CRC, but for those of the CHECKSUM_CASES and what
    the design accepts"""
    def wrong(p):
        return tally.file_facts(tu, p, [])["volume"].get("udf:vol.wrong_checksums") or []
    known, out = wrong(base), []
    for x in wrong(img):
        if x in known or any(a["text"] in x for a in accepted):
            continue
        cases = []
        for c in dict.fromkeys(c for s in host for c in s.get("case") or []):
            el.copy_sparse(base, tried)
            for s in host:
                if c in (s.get("case") or []):
                    edit(tried, s["argv"])
            cases += [c] if x in wrong(tried) else []
        if not set(cases) & set(tu.CHECKSUM_CASES):
            out.append((",".join(cases) or "-", f"wrong checksum: {x}"))
    return out


def on_disk(d, cid):
    """The name of the case's folder in this design"""
    text = json.dumps(d["steps"])
    return next((n for n in casebook.folders(breaks.CAT, cid) if f"/cases/{n}" in text), cid)


def checks(w, cid, img, folder, home):
    """(checks of the recipe that hold on the image, [those that do not]); paths by the names they have in the design"""
    x = w.recipes.get(w.store.get(cid, {}).get("from"))
    names = w.store.get(cid, {}).get("paths")
    if not x:
        return 0, []
    view = folder / "view"
    view.mkdir(exist_ok=True)
    link = view / "img.img"
    link.unlink(missing_ok=True)
    link.symlink_to(img)
    good, bad = 0, []
    image, real = w.bc.Image, w.bc.Image.get

    def moved(self, loc):                                      # the recipe's name of the object -> the design's
        kind, _, path = loc.partition(":")
        if "!" not in loc and path.startswith("/") and not path.startswith("/cases/"):
            hit = next(((a, b) for a, b in names or [] if path == a or path.startswith(a.rstrip("/") + "/") or path.startswith(a + ":")), None)
            if hit:
                loc = kind + ":" + hit[1].replace("$C", f"/cases/{home}") + ("/" if hit[0] == "/" and path != "/" else "") + path[len(hit[0]):]
        return real(self, loc)
    image.get = moved
    for loc, off, size, want in x["CHECKS"]:
        if isinstance(want, bytes) and len(want) > 15 and not want.strip(b"A"):
            continue                                           # the recipe's file content
        if "!" in loc:
            continue
        path = loc.partition(":")[2]
        if path.startswith("/") and not any(path.startswith(a) for a, _ in names or []):
            continue
        try:
            verdict = w.bc.check(str(view), [(loc, off, size, want)], {})
        except Exception as e:                                 # a check that asks for what this volume does not have
            verdict = ("error", f"{loc}: {e}")
        if verdict[0] == "made":
            good += 1
        else:
            bad.append(verdict[1][:110])
    image.get = real
    return good, bad


def findings(img, name=None):
    """The checker's warnings and errors about a volume, as the observation's run prints them; `name`: the image a copy stands for"""
    code = sys.modules[type(el.FMT).__module__]
    facts = tally.file_facts(tu, str(img), [])["volume"]
    argv = code.info_argv(types.SimpleNamespace(tool=lambda name: UDFINFO), img.name, facts)      # the pinned one, whoever formatted
    return [x.replace(img.name, name or img.name) for x in el.run_tool(argv, cwd=img.parent)["output"] if FINDING.match(x)]


def attribute(slug, ids, edited, img, base, host, tried):
    """Writes whose each finding of the checker is to checker-lines.tsv: the case whose edits alone bring it about, beside the steps of no case; the only case without
    an edit, when the volume shows it before any; `-`, when that volume is no case. Returns [(case, reason)] of what is nobody's."""
    every, before, rows, bad = findings(img), findings(base, img.name), [], []
    alone = {}
    for c in edited if every else ():
        el.copy_sparse(base, tried)
        for s in host:
            if c in (s.get("case") or [c]):
                edit(tried, s["argv"])
        alone[c] = [x for x in findings(tried, img.name) if x not in before]
    plain = [c for c in ids if c not in edited]
    for x in dict.fromkeys(every):
        who = plain or ["-"] if x in before else [c for c in edited if x in alone[c]]
        if not who or x in before and len(plain) > 1:
            bad.append((",".join(who) or "-", f"the checker's line is no one case's: {x}"))
        rows += [(slug, c, x) for c in who]
    old = [tuple(x.split("\t")) for x in LINES.read_text(encoding="utf-8").splitlines()[1:]] if LINES.is_file() else []
    rows = sorted([x for x in old if x[0] != slug] + rows)
    LINES.write_text("fixture\tcase\tline\n" + "".join("\t".join(x) + "\n" for x in rows), encoding="utf-8", newline="\n")
    return bad


def one(w, d, folder, breaks=None):
    """True when every case of the design holds, or for the design of `breaks` when its edits give the break files' bytes"""
    slug = d["slug"]
    el.use_writers(d)
    img, base = folder / f"{slug}-img0.dd", folder / "base.dd"
    w.format(d["configuration"], d.get("writers") or {}, img)
    try:
        said = [] if d["configuration"].get("read_only") else vm(d, img, folder)
    except el.Fatal as x:
        print(f"{slug}\tthe VM steps: {str(x)[-300:]}")
        return False
    el.copy_sparse(img, base)
    host = [s for s in d["steps"][last_boot(d) if not d["configuration"].get("read_only") else 0:] if s.get("where") == "host"]
    ids = list(dict.fromkeys(c for s in (d.get("source") or []) + d["steps"] for c in s.get("case") or []))
    edited = [c for c in ids if any(c in (s.get("case") or []) for s in host if s["argv"][0] == "truncate" or s["argv"][0] == "$UDFEDIT" and s["argv"][2] != "show")]
    bad, left = [], breaks.broken_by(slug) if breaks else None
    unbroken = folder / "unbroken.dd"                          # the volume before the break: a wrong reader must read it right
    for n, s in enumerate(host):
        if left == len(host) - n:
            el.copy_sparse(img, unbroken)
        why = edit(img, s["argv"])
        if why:
            bad.append((",".join(s.get("case") or []), f"{' '.join(s['argv'][2:])[:70]}: {why}"))
    rules = {c: w.rules[c] for c in ids if c in w.rules and w.rules[c][0] != "-"}
    after = held(img, rules)
    folders = {c for c in ids for s in d["steps"] if f"$MOUNT/cases/{on_disk(d, c)}" in s.get("argv", ())}
    for c in ids:
        if c not in rules and breaks is None:
            print(f"{slug}\t{c}\tno rule: only its recipe's checks are read")
        elif c in rules and not own(c, after.get(c), c in folders):
            bad.append((c, f"its rule does not hold{' at its own folder but at ' + after[c][0] if after.get(c) else ''}: {rules[c][0][:140]}"))
    tried = folder / "without.dd"
    for c in edited if rules else ():
        el.copy_sparse(base, tried)
        for s in host:
            if c not in (s.get("case") or []):
                edit(tried, s["argv"])
        if c in rules and own(c, held(tried, {c: rules[c]}).get(c), c in folders):
            bad.append((c, "its rule holds without its edits"))
    bad += broken(w, img, base, host, tried, d.get("accepted") or [])
    if breaks is None:
        bad += attribute(slug, ids, edited, img, base, host, tried)
        bad += [(c, f"a reader with the mistake {r} reads the same") for c, r in wrongreaders.same(img, ids)[0]]
    else:
        bad += breaks.differs(slug, base, img, edit, d) + attribute(slug, ids, edited, img, base, host, tried)
        bad += [(c, f"a reader with the mistake {r} reads the same") for c, r in wrongreaders.same(img, ids, slug, unbroken)[0]]
    n = 0
    for c in ids:
        good, off = checks(w, c, img, folder, on_disk(d, c))
        n += good
        if off:
            print(f"{slug}\t{c}\tcheck\t{good} hold, {len(off)} do not: {'; '.join(off[:3])}")
    for c, why in bad:
        print(f"{slug}\t{c}\t{why}")
    said = [x for x in dict.fromkeys(said) if not any(a["text"] in x for a in d.get("accepted") or [])]
    for x in said:
        print(f"{slug}\tkernel\t{x[:160]}")
    print(f"{slug}: {len(ids)} cases, {len(edited)} edited, {len({c for c, _ in bad})} do not hold; {n} checks of the recipes hold", flush=True)
    return not bad and (not said or bool(d.get("kernel_warnings_expected")))


def main(w, names, have):
    global UDFINFO
    el.use("udf")
    UDFINFO = el.tool("udfinfo")
    good = True
    broken_forms = breaks.homes()
    made = breaks.Breaks(w) if set(names) & set(broken_forms) else None
    for slug in names:
        folder = w.a.work / "try" / slug
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        try:
            good &= one(w, have[slug], folder, made if slug in broken_forms else None)
        except (rs.Cannot, el.Fatal, OSError) as x:
            print(f"{slug}\t{x}")
            good = False
        if os.environ.get("CORPUS_UNBROKEN") and (folder / "unbroken.dd").exists():      # set: where the volumes before their breaks are kept, for wrongreaders.py --unbroken=
            el.copy_sparse(folder / "unbroken.dd", Path(os.environ["CORPUS_UNBROKEN"]) / f"{slug}.raw")
        for f in folder.glob("*.dd") if not os.environ.get("CORPUS_KEEP_TRY") else ():   # set: the images stay, to be looked at
            f.unlink()
    return good


if __name__ == "__main__":
    sys.exit("run make-designs.py try SLUG")
