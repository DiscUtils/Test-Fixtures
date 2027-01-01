#!/usr/bin/env python3
"""The designs of planned images (catalog/udf/designs/<slug>.json), written from the plan, the build check's recipes and the field editor.

Each case of a design has its steps in catalog/udf/case-steps.json: what is done on the mounted volume (`vm`) and what the field editor
does afterwards (`host`), with `$C` for the case's folder. `by` says where they come from: `recipe` (made here from the recipe that the
build check ran: recipesteps.py), `form` (the empty volume is the case) or `hand` (written by a person, never changed here). `of` holds a
short hash of each part of the case's record, of its rule and of its recipe as they were then. A design is put together from its cases'
steps, so a second run writes the same file. A design with no steps in that file (the first five) was written whole by hand: only its
records are watched.

Usage (in WSL as root: it formats volumes, and runs recipes in the VM):
  make-designs.py write SLUG... [--add ID,...] [--without ID,...]   the design of a planned image with the plan's cases, or an existing one anew with its own.
                                --add takes a case that the plan has elsewhere, --without leaves one out
  make-designs.py shows         the designs' `shows` and `stale` anew from catalog/udf/case-shows.tsv (a reader's likely mistake with a case and what differs then),
                                and the `content` of files that the field editor makes
  make-designs.py stale         the designs whose records, rules or recipes changed since their steps were written, with the parts; exit 1 if any.
                                Removed cases that a design still has steps of are listed and do not count. Writes no file of the catalog
  make-designs.py refresh [SLUG...]   make the steps of the changed cases again and write their designs. Steps written by hand stay, and
                                stay listed as stale until `accept`; a removed case leaves its design
  make-designs.py accept ID...  the hand-written steps, or a hand-made design's case, still fit the changed record
  make-designs.py breaks [ID...]      the designs of the broken cases that have a break file, from the break files of the build check's folder (breaks.py: which
                                of them), and catalog/udf/break-plan.tsv. Without names: those of every file that is new or changed
  make-designs.py try SLUG...   dry run on a scratch copy, no fixture: format, the VM steps in one boot, then each case's edits. Every case's rule must hold
                                at its own folder (or for the volume) after its edits; without them, with every other case's edits made, it must not. Then
                                the checks of its recipe are read with the build check's own reader, where its paths have the same names here
Options: --catalog DIR and --recipes DIR (the build check's folder), when another branch has the newer ones; --work DIR (default
/root/udf-designs: the recipes' images, kept for the next run). Exit 0, or 1 when something was refused, does not hold or is stale."""
import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
for p in (ROOT / "tools" / "corpus" / "phase2", ROOT / "tools" / "corpus" / "common", HERE):
    sys.path.insert(0, str(p))
import tally  # noqa: E402
import tally_udf as tu  # noqa: E402
import udfedit  # noqa: E402
import recipesteps as rs  # noqa: E402


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


mp = module("make_plan", HERE / "make-plan.py")
CAT = ROOT / "catalog" / "udf"
STORE = CAT / "case-steps.json"
PLAIN = {"f", "a", "file1", "dev0", "node", "link", "cdev", "subject", "f1"}    # names that a recipe gave for want of a better one
HOST_PROGRAMS = ("truncate", "mkudffs")          # a host step of a case that is no edit names the image itself
REVISION = {"0x0102": "1.02", "0x0101": "1.01", "0x0150": "1.50", "0x0200": "2.00", "0x0201": "2.01", "0x0250": "2.50", "0x0260": "2.60"}
MEDIA = {"hd": "a hard disk", "cdr": "a CD-R with a virtual partition", "cdrw": "a CD-RW with a sparable partition", "dvdrw": "a DVD-RW with a sparable partition",
         "bdr": "a BD-R", "worm": "a write-once disk", "dvdr": "a DVD-R"}


def short(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


def text_of(d):
    text = json.dumps(d, indent=1, ensure_ascii=False)
    return json.dumps(d, indent=1) if re.search("[\ud800-\udfff]", text) else text      # an argument that is no UTF-8


def edited_content(d):
    """What the files hold that the field editor makes: `vat-file NAME BLOCK HEX`, and the data in an entry's block that `fid-add` names."""
    out, made = {}, {}
    for s in d["steps"]:
        c = s["argv"][2:] if s.get("argv", [""])[0] == "$UDFEDIT" else []
        if c[:1] == ["vat-file"]:
            out["/" + c[1]] = bytes.fromhex(c[3])
        elif c[:2] == ["fid-set", "/"] and "characteristics=4" in c and out:   # deleted; the root of such a volume holds these files only
            out.pop(list(out)[int(c[2]) - 1])
        elif c[:1] == ["make"]:
            made[c[1].partition(":")[2]] = next((bytes.fromhex(w[5:]) for w in c if w.startswith("@216=")), None)
        elif c[:1] == ["fid-add"] and c[3].startswith("8:"):
            part = c[4].split(":")
            data = made.get(":".join(part[::-1]))
            if data:
                out[c[1].rstrip("/") + "/" + c[3][2:]] = data
    return {p: [{"offset": 0, "length": len(b), "kind": "other", "what": "the text the field editor put into the file's entry",
                 "sha256": hashlib.sha256(b).hexdigest()}] for p, b in out.items()}


class Work:
    mp = mp

    def __init__(self, a):
        self.a = a
        self.live, self.cases = mp.load(a.catalog)
        self.rules = tally.load_rules("udf")
        _, _, _, self.rows, self.fixtures, _ = mp.plan(a.catalog)
        self.store = json.loads(STORE.read_text(encoding="utf-8")) if STORE.is_file() else {}
        sys.dont_write_bytecode = True
        self.bc = module("buildcheck", a.recipes / "buildcheck.py")
        self.recipes = {r["name"]: r for r in self.bc.load([str(a.recipes / "recipes")])}

    def save(self):
        STORE.write_text(json.dumps(dict(sorted(self.store.items())), indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # -- what a design was made from
    def recipe(self, cid):
        """(name, recipe) of the route the plan builds the case by"""
        r = self.cases[cid]
        method = self.rows[cid][1]
        for i, b in enumerate(mp.builds(r)):
            x = self.recipes.get(f"{cid}-r{i}")
            if x and "NOTCHECKABLE" not in x and (b.get("by") == "field-edit") == (method == "field-edit") and \
                    (method.startswith("older")) == bool(x["WRITER"]):
                return x["name"], x
        return None, None

    @staticmethod
    def hash(x):
        return short({k: x[k] for k in ("HOST", "GUEST", "JOB", "WRITER") if k in x} | {"EDITS": repr(x.get("EDITS"))})

    def is_run(self, x):
        folder = self.a.work / x["name"]
        return (folder / "done").exists() and (folder / "of").exists() and (folder / "of").read_text() == self.hash(x)

    def stamp(self, x):
        (self.a.work / x["name"] / "done").write_text("made")
        (self.a.work / x["name"] / "of").write_text(self.hash(x))

    def ran(self, x):
        """The folder with the images of a recipe's HOST script, NAME.img and before its edits pre/NAME.img"""
        if not self.is_run(x):
            if "GUEST" in x:
                raise rs.Cannot(f"the base {x['name']} was not made in the VM")
            print(f"  running {x['name']}", flush=True)
            rs.run(self.bc, x, self.a.work / x["name"], self.bc.rows_of_env())
            self.stamp(x)
        return self.a.work / x["name"]

    def of(self, cid):
        r = self.cases[cid]
        name, x = self.recipe(cid)
        return {"scenario": short(r["scenario"]), "build": short(r.get("build")), "requires": short(r.get("requires")), "reader": short(r["expected"].get("result")),
                "rule": short(self.rules[cid][0] if cid in self.rules else "-"),
                "recipe": self.hash(x) if x else None}

    def changed(self, cid):
        """The parts of the record that changed since the case's steps were written"""
        if cid not in self.cases:
            return ["removed"]
        now, then = self.of(cid), self.store.get(cid, {}).get("of") or {}
        return [k for k in now if now[k] != then.get(k)]

    # -- the steps of one case
    def steps(self, cid):
        """The stored steps of a case, made anew when they are not there or their record changed. Raises Cannot."""
        had = self.store.get(cid)
        if had and (had["by"] == "hand" or not self.changed(cid)):
            return had
        new = self.make(cid)
        kept = {k: v for k, v in self.store.get(cid, {}).items() if k in ("accept", "warns")}   # written by hand, whatever made the steps
        self.store[cid] = {**kept, **new, "of": self.of(cid)}
        return self.store[cid]

    def is_volume(self, cid):
        return cid.split("-")[2] not in mp.OBJECTS and "objects-edit" not in self.rows[cid][0] or all(n.startswith(tu.VOLUME_PREFIXES) for form in tally.parse(self.rules[cid][0]) for _, n, _, _ in form)

    def make(self, cid):
        name, x = self.recipe(cid)
        if x is None:
            raise rs.Cannot("no recipe of the planned route")
        script = x.get("HOST", "") if "EDITS" in x or "GUEST" not in x else x["GUEST"]
        if "JOB" in x:
            raise rs.Cannot("a job of a 2.6 kernel: written by hand")
        edited = self.rows[cid][1] == "field-edit"
        images = {"img": ([], [])}
        if edited:
            folder = self.ran(x)
            entry = None
            for p in sorted((folder / "pre").glob("*.img")):
                if not (folder / p.name).exists():             # only a source of blocks for the case's image
                    continue
                entry = entry or rs.form(p)
                cmds, fixed = rs.derive(p, folder / p.name, self.a.work / "scratch.img")
                images[p.stem] = rs.relative_counts(cmds, p), fixed
        if self.is_volume(cid) or edited and all(c[0] == "set" and c[1] == "vat" for x in images.values() for c in x[0]):
            if not edited:
                if rs.vm_phases(script):
                    raise rs.Cannot("a state of the volume that the driver makes: written by hand")
                return {"by": "form", "from": name, "vm": [], "host": []}
            if len(images) > 1:
                print(f"  {cid}: the recipe makes {len(images)} images; the first is taken")
            return {"by": "recipe", "from": name, "vm": [], "host": next(iter(images[k] for k in ("img", *images) if k in images))[0]}
        phases = [p for p in rs.vm_phases(script) if p[1]]
        if not edited and not phases:                          # an object that the format program makes
            return {"by": "form", "from": name, "vm": [], "host": []}
        if any(c[0] == "write" and c[3] for _, do in phases for c in do):
            raise rs.Cannot("an append: written by hand")
        phases = self.scaled(cid, script, phases, [c for x in images.values() for c in x[0]])
        one = {"by": "recipe", "from": name, **self.own_folder(cid, phases, images)}
        if any(re.search(r"^@|crc_length=|ad_length=", w) for h in one["host"] for w in h if h[0] == "set"):
            one["entry"] = entry                               # its offsets are those of this form of file entry
        return one

    def scaled(self, cid, script, phases, cmds):
        """Files that were too large for their entry stay so when the design's blocks are larger than the recipe's: as many blocks as there"""
        said = re.findall(r"--blocksize=(\d+)", script)
        times = int(self.fixtures[self.rows[cid][0]]["opts"].get("--blocksize", "2048")) // int(said[-1] if said else 512)
        if times < 2 or any(re.match(r"(size|object_size|blocks|ad\d+\..*)=", w) for c in cmds for w in c):
            return phases
        return [(o, [["write", c[1], c[2] * times, *c[3:]] if c[0] == "write" and c[2] > 336 else c for c in do]) for o, do in phases]

    def own_folder(self, cid, phases, images, rename=True):
        """The steps moved from the root of the recipe's volume to the case's folder; the images after the first (the case's other values)
        become more objects, `subject-2` ..."""
        first = images["img"] if "img" in images else next(iter(images.values()))
        for c, where in images.values():
            if where:
                raise rs.Cannot(f"the edits name blocks of the recipe's own image ({', '.join(map(str, where[:4]))}): written by hand")
        cmds = [c for h, _ in images.values() for c in h]
        for c in cmds:
            if not (c[0] in ("ea", "ads", "data", "fid-set", "fid-add", "fid-remove") or c[1].startswith(("path:", "next:"))):
                raise rs.Cannot(f"an object's case edits the volume ({' '.join(c)[:60]}): written by hand")
        made = [w for _, do in phases for c in do for w in ([c[1]] if c[0] in ("write", "mknod") else c[1:] if c[0] in ("touch", "mkdir") else [c[2]] if c[0] in ("symlink", "ln") else [])]
        paths = [c[1].split(":", 1)[1] if c[1].startswith(("path:", "next:")) else c[1] for c in cmds]
        on_root = any(p == "/" and (c[0] != "fid-set" or c[2] == "0") for p, c in zip(paths, cmds))
        if on_root and re.search(r"udf:inode\.root|udf:sys\.root", self.rules.get(cid, "-")[0]):
            raise rs.Cannot("about the root itself: written by hand")
        if on_root:
            return {**self.placed(phases, images, lambda p, k: "$C/subject" + k + (p if p != "/" else ""), [["mkdir", "$C/subject"]]), "paths": [["/", "$C/subject"]]}
        main = next((p for p in paths if p != "/"), None)
        if main is None and paths:
            main = "/" + [m for m in made if m.count("/") == 1][int(first[0][0][2]) - 1].lstrip("/")
        main = main or (made[0] if made else None)
        if main is None:
            raise rs.Cannot("the recipe makes no object: written by hand")
        top = "/" + main.split("/")[1]
        rename = rename and top[1:] in PLAIN and cid.split("-")[2] != "NAME"

        apart = len(images) > 1 and any(c[0].startswith("fid") for c in cmds)   # the other values each need the name for themselves

        def to(p, k):
            if apart and k:
                return "$C/value" + k + to(p, "")[2:]
            if p == "/":
                return "$C"
            if p == top or p.startswith(top + "/"):
                return "$C/" + ("subject" if rename else top[1:]) + k + p[len(top):]
            return "$C" + p + k if p.count("/") == 1 else "$C/" + p.split("/")[1] + k + "/" + p.split("/", 2)[2]
        return {**self.placed(phases, images, to, [], [["mkdir", "$C/value"]] if apart else []), "paths": [[top, to(top, "")], ["/", "$C"]]}

    def placed(self, phases, images, to, before, later=()):
        vm, host = [], []
        for n, (key, (cmds, _)) in enumerate(images.items()):
            k = "" if n == 0 else f"-{n + 1}"
            for i, (opts, do) in enumerate(phases or [("", [])]):
                while len(vm) <= i:
                    vm.append({"mount": opts, "do": []})
                if i == 0:
                    vm[0]["do"] += [[b[0], b[1] + k] for b in (later if n and later else before)]
                for c in do:
                    if c == ["sync"]:
                        continue
                    if c[0] == "write":
                        c = ["write", to(c[1], k), c[2]]
                    elif c[0] in ("mknod",):
                        c = ["mknod", to(c[1], k), *c[2:]]
                    elif c[0] in ("truncate", "chmod", "chown", "symlink"):
                        c = [c[0], c[1], to(c[2], k)]
                    elif c[0] in ("touch", "mkdir", "rm", "rmdir", "ln"):
                        c = [c[0], *[to(p, k) for p in c[1:]]]
                    vm[i]["do"].append(c)
            for c in cmds:
                w = c[1]
                w = w.split(":", 1)[0] + ":" + to(w.split(":", 1)[1], k) if w.startswith(("path:", "next:")) else to(w, k)
                host.append([c[0], w, *[rs.within(x, lambda p: to(p, k)) for x in c[2:]]])
        return {"vm": [p for p in vm if p["do"]], "host": host}

    # -- a design
    def configuration(self, slug, method):
        o = dict(self.fixtures[slug]["opts"])
        if "volume" in o:                                      # another design's volume, with these cases' edits after its own
            cfg = json.loads((CAT / "designs" / f"{o['volume']}.json").read_text(encoding="utf-8"))["configuration"]
            label = "--label=" + "-".join(slug.split("-")[2:])[:30]
            cfg["format"] = [label if w.startswith("--label=") else w for w in cfg["format"]]
            media = next((w[13:] for w in cfg["format"] if w.startswith("--media-type=")), "hd")
            return cfg, media
        bs = int(o.get("--blocksize", "2048"))
        size = mp.SIZE_MIB[str(bs)] << 20
        if o.get("--media-type") == "worm":                    # mkudffs 2.3 stops at 3072 blocks and more
            size >>= 1
        if o.get("--closed") == "true":                        # the table comes 256 blocks after the second anchor, whatever the disk's size
            size = 514 * bs
        old = method[6:].split() if method.startswith("older") else []
        release = old[1] if old and old[0] in ("mkudffs", "wrudf", "cdrwtool") else None
        media = o.pop("--media-type", "hd")
        plain = release and release.startswith("1.0")
        coding = next((k for k in ("--u8", "--u16", "--utf8") if o.pop(k, None)), "" if release else "--utf8")   # goes first
        argv = ["mkudffs", *([coding] if coding else []), *([] if media == "hd" else [f"--media-type={media}"]), *([f"--udfrev={o.pop('--udfrev')}"] if "--udfrev" in o else []),
                f"--blocksize={o.pop('--blocksize', 2048)}"]
        argv += [k if v == "true" else f"{k}={v}" for k, v in sorted(o.items()) if (k, v) not in (("--ad", "inicb"),)]
        if not {"--vid", "--lvid", "--label", "--fullvsid"} & set(o) and not plain:
            argv += ["--label=" + "-".join(slug.split("-")[2:])[:30], "--uuid=0123456789abcdef"]
        if media in mp.READ_ONLY_MEDIA and not release:
            argv += [] if "--closed" in argv else [f"--minblocks={size // bs}"]
        if media == "hd" and not old and method == "writer" and mp.refuses_writes(o) and "--space" not in o:
            argv.append("--read-only")                         # make-plan leaves the option out of a volume's options
        cfg = {"size": f"{size >> 20}M" if size % (1 << 20) == 0 else f"{size >> 10}K", "exact_size": True}
        if method.startswith("older linux"):                   # that driver writes on it, whatever today's does
            pass
        elif media in (*mp.READ_ONLY_MEDIA, "worm") or mp.refuses_writes(o) and method == "writer" or \
                o.get("--space") in ("freedbitmap", "freedtable"):
            cfg["read_only"] = True
        if "empty" in slug.split("-")[2:3]:                    # never mounted for writing
            cfg["read_only"] = True
        cfg.update(format=argv, mount=[f"bs={bs}"])
        return cfg, media

    def write(self, slug, ids):
        p = CAT / "designs" / f"{slug}.json"
        had = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
        parts, bad = {}, []
        entry = "fe" if self.fixtures[slug]["opts"].get("--udfrev", "0x0201") < "0x0200" else "efe"
        for c in ids:
            try:
                parts[c] = self.steps(c)
                if parts[c].get("entry", entry) != entry:
                    raise rs.Cannot(f"its edits are by the offsets of the other form of file entry ({parts.pop(c)['entry']}): written by hand")
            except rs.Cannot as x:
                bad.append((c, str(x)))
        for c, why in bad:
            print(f"{slug}\t{c}\t{why}")
        if not parts:
            return False
        method = self.rows[ids[0]][1]
        cfg, media = (had["configuration"], None) if had else self.configuration(slug, method)
        d = {"slug": slug, "purpose": had["purpose"] if had else self.purpose(slug, method, media, parts)}
        writers = had.get("writers") if had else {"linux": method.split(" v")[1]} if " linux v" in method else {"udftools": method.split()[2]} if method.startswith("older") else None
        if writers:
            d["writers"] = writers
        d["configuration"] = cfg
        if any(x.get("warns") for x in parts.values()):        # a kernel line that comes with the form: `warns` says why
            d["kernel_warnings_expected"] = True
        accepted = [a for x in parts.values() for a in x.get("accept") or []]
        if accepted:
            d["accepted"] = accepted
        if had and had.get("content"):                         # what a person wrote of files that the commands do not tell
            d["content"] = had["content"]
        named = [c for c, x in parts.items() if not x["host"]] if cfg.get("read_only") else []
        if named:                                              # a step has to name them: a host step would say that an edit makes them
            d["source"] = [{"case": named, "argv": ["mkdir", "$SRC/made-by-the-format"]}]
        d["steps"] = self.assemble(cfg, writers or {}, parts)
        other = self.fixtures[slug]["opts"].get("volume")
        if other:
            made = json.loads((CAT / "designs" / f"{other}.json").read_text(encoding="utf-8"))
            d["steps"] = [{k: v for k, v in x.items() if k != "case"} for x in made["steps"]] + d["steps"]
        if not other and self.v_media(cfg) and not all(self.cases[c]["expected"]["result"] == "refuses" or self.store[c].get("own_file") for c in ids):
            # mkudffs' table maps every block to itself over an empty root: a reader that leaves it out would read the same
            d["steps"].append({"where": "host", "argv": ["$UDFEDIT", "$IMG", "vat-file", "file", "8", VAT_TEXT.hex()]})
        self.put_shows(d)
        p.write_text(text_of(d), encoding="utf-8", newline="\n")
        n = sum(x["by"] == "hand" for x in parts.values())
        print(f"{slug}: {len(parts)} cases, {len(d['steps'])} steps" + (f", {n} by hand" if n else "") + (f"; {len(bad)} left out" if bad else ""))
        return not bad

    @staticmethod
    def v_media(cfg):
        return any(w in ("--media-type=cdr", "--media-type=dvdr", "--media-type=bdr") for w in cfg["format"])

    @staticmethod
    def put_shows(d):
        """`shows` of a design from catalog/udf/case-shows.tsv: a reader's likely mistake with the case and what differs then"""
        lines = {c: s for c, s in SHOWS.items() if c in held_by(d)}
        d.pop("shows", None)
        if lines:
            d["shows"] = lines
        d.pop("stale", None)
        old = {f"/cases/{c}/subject": STALE[c] for c in held_by(d) if c in STALE}
        if old:
            d["stale"] = old
        d["content"] = {**(d.get("content") or {}), **edited_content(d)}
        if not d["content"]:
            del d["content"]

    def purpose(self, slug, method, media, parts):
        o = self.fixtures[slug]["opts"]
        rev = REVISION.get(o.get("--udfrev", "0x0201"), "?")
        text = f"UDF {rev} with {o.get('--blocksize', '2048')}-byte blocks as {'mkudffs' if not method.startswith('older mk') else method[6:]} formats {MEDIA.get(media, media)}"
        more = [f"{k.lstrip('-')} {v}" for k, v in o.items() if k in ("--strategy", "--space", "--ad", "--bootarea", "--spartable", "--startblock")]
        text += f" ({', '.join(more)})" if more else ""
        areas = sorted({c.split("-")[2] for c in parts})
        if method.startswith("older linux"):
            text += f", written by the driver of Linux {method.split(' v')[1]}"
        what = "each changed by the field editor to the form of its case" if method == "field-edit" else "as that program leaves them"
        if all(self.is_volume(c) for c in parts):
            return text + f". The volume's own structures, {what}: {', '.join(areas)}."
        return text + f". Objects in a folder of their own for each case, {what}: {', '.join(areas)}."

    def geometry(self, cfg, writers):
        """Blocks of the volume the design formats: {"last", "main", "reserve", "lvid"}"""
        img = self.a.work / "geometry.img"
        img.unlink(missing_ok=True)
        self.format(cfg, writers, img)
        with contextlib.closing(tu.Disk(str(img))) as d:
            v = tu.Volume(d)
            out = {"last": d.size // v.bs - 1, **{w: v.sequences[w]["seq"][0]["block"] for w in ("main", "reserve") if v.sequences.get(w, {}).get("seq")}}
            if getattr(v, "lvids", None):
                out["lvid"] = v.lvids[0]["block"]
            if v.vat:
                out["vat"] = int.from_bytes(v.vat["entry"]["data"][12:16], "little")   # its tag's location
            if v.fsd:
                f = v.fsd["data"]
                out.update(B=v.bs, fsd=v.fsd["block"], root=tu.get(f, "fsd", "root")[1], sysstreams=tu.get(f, "fsd", "streams")[1],
                           part=tu.get(v.maps[0]["pd"], "pd", "length") - 1)
        img.unlink()
        return out

    def format(self, cfg, writers, img):
        with open(img, "wb") as f:
            f.truncate(int(cfg["size"][:-1]) << {"K": 10, "M": 20}[cfg["size"][-1]])
        argv = cfg["format"]
        folder = Path(f"/opt/corpus/tools/udftools-{writers.get('udftools', '2.3')}")
        tool = next(p for p in (folder / "sbin" / argv[0], folder / "bin" / argv[0]) if p.exists())
        r = subprocess.run([str(tool), *(str(img) if w == "$IMG" else w for w in argv[1:]), *([] if "$IMG" in argv else [str(img)])], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "TZ": "UTC", **cfg.get("format_env", {})})
        if r.returncode:
            raise rs.Cannot(f"{' '.join(argv)}: {(r.stdout + r.stderr).strip()[-300:]}")

    def assemble(self, cfg, writers, parts):
        steps = []
        ro = cfg.get("read_only")
        bare = [c for c, x in parts.items() if not x["vm"] and (not x["host"] or ro)]
        volume = [c for c, x in parts.items() if not x["vm"] and x["host"] and not ro and not any("$C" in w for h in x["host"] for w in h)]
        folders = [c for c, x in parts.items() if x["vm"] or c in volume or any("$C" in w for h in x["host"] for w in h)]
        old = str(writers.get("linux", "")).startswith("2.")
        if bare and not ro:
            steps.append({"case": bare, "argv": ["sync"]})
        if folders and not ro:
            steps += [{"case": [c], "argv": ["mkdir", f"$MOUNT/cases/{c}"]} for c in folders] if old else [{"case": folders, "argv": ["mkdir", *[f"$MOUNT/cases/{c}" for c in folders]]}]
        now = ""
        todo = {c: (parts[c]["vm"] or [{"mount": "", "do": [["write", "$C/subject", 3000]]}] if c in folders else []) for c in parts}
        for n in range(max([len(x) for x in todo.values()] or [0])):
            groups = {}
            for c, x in todo.items():
                if n < len(x):
                    groups.setdefault(x[n].get("mount", ""), []).append((c, x[n]["do"]))
            for opts in sorted(groups, key=lambda o: (o != now, o)):
                words = opts.split(",") if opts else []        # the driver keeps what a remount does not name: every choice is named
                if not {"noadinicb", "adinicb"} & set(words):
                    words.insert(0, "adinicb")
                if not {"shortad", "longad"} & set(words):
                    words.insert(1, "longad")                  # linux:fs/udf/ialloc.c udf_new_inode: long unless shortad is set
                words.sort(key=lambda x: x == "nostrict")
                left = [(c, x) for c, do in groups[opts] for x in do]
                for n_, (c, x) in enumerate(left):
                    if x == ["unmount"]:                       # a host step between two VM steps ends the boot, and with it the options
                        steps.append({"where": "host", "case": [c], "argv": ["$UDFEDIT", "$IMG", "show", "lvid"]})
                        now = ""
                        continue
                    if now != opts:
                        steps.append({"case": list(dict.fromkeys(k for k, _ in left[n_:])), "argv": ["mount", "-o", "remount," + ",".join(words), "$DEV", "$MOUNT"]})
                        now = opts
                    each = [["write-at", x[1], k * x[3], x[2]] for k in range(x[4])] if x[0] == "stripes-each" else [x]  # stripes, the file opened again for each piece
                    steps += [{"case": [c], "argv": self.vm_argv(c, y)} for y in each]
        g = None
        for c, x in parts.items():
            for h in x["host"]:
                if any(re.search(r"LAST|sector:[a-z]|<", w) for w in h):
                    g = g or self.geometry(cfg, writers)
                    h = [re.sub(r"^sector:([a-z]+)\+(\d+)$", lambda m: f"sector:{g[m[1]] + int(m[2])}", re.sub(r"^anchor:LAST(-256)?$", lambda m: f"anchor:{g['last'] - (256 if m[1] else 0)}", w))
                         for w in h]
                    h = [re.sub(r"<(\w+)(?:\+(\d+))?>", lambda m: str(g[m[1]] + int(m[2] or 0)), w) for w in h]
                edit = [] if h[0] in HOST_PROGRAMS else ["$UDFEDIT", "$IMG"]
                step = {"where": "host", "case": [c], "argv": [*edit, *[w.replace("$C", f"/cases/{c}") for w in h]]}
                same = next((s for s in steps if s["argv"] == step["argv"] and h[0] == "set"), None)
                if same:                                       # one edit that is two cases
                    same["case"] += [c] if c not in same["case"] else []
                else:
                    steps.append(step)
        return steps

    @staticmethod
    def vm_argv(cid, c):
        c = [w.replace("$C", f"$MOUNT/cases/{cid}") if isinstance(w, str) else w for w in c]
        at = lambda p: p.replace("$MOUNT", "", 1)  # noqa: E731
        if c[0] == "write":
            return ["$CONTENT", "write", c[1], "--seed", "$SEED", "--identity", at(c[1]), "--size", str(c[2])]
        if c[0] == "stripes":                                  # COUNT pieces of BYTES, STEP apart, with holes between them
            return ["$CONTENT", "write", c[1], "--seed", "$SEED", "--identity", at(c[1]), "--ranges", ",".join(f"{k * c[3]}:{c[2]}" for k in range(c[4]))]
        if c[0] == "write-at":                                 # BYTES more at an offset of a file that is there
            return ["$CONTENT", "write", c[1], "--seed", "$SEED", "--identity", at(c[1]), "--ranges", f"{c[2]}:{c[3]}"]
        if c[0] == "symlink":
            return ["ln", "-s", c[1], c[2]]
        if c[0] == "truncate":
            return ["truncate", "-s", c[1], c[2]]
        return [str(w) for w in c]


def designs():
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((CAT / "designs").glob("*.json"))}


def held_by(d):
    return list(dict.fromkeys(c for s in [*d["steps"], *(d.get("source") or [])] for c in s.get("case") or []))


def told(path, column=1):
    rows = [x.split("\t") for x in path.read_text(encoding="utf-8").splitlines()[1:] if x] if path.is_file() else []
    return {r[0] if r[0].startswith("UDF-") else "UDF-" + r[0]: r[column] for r in rows}               # the third column is for wrongreaders.py


SHOWS = told(CAT / "case-shows.tsv")
STALE = {c: s for c, s in told(CAT / "case-shows.tsv", 3).items() if s}     # what lies under the blocks of /subject that no read returns
VAT_TEXT = b"The entry of this file is a virtual block that the table maps to block 8 of the partition below it.\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("write", "shows", "stale", "refresh", "accept", "breaks", "try"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--add", default="")
    ap.add_argument("--without", default="")
    ap.add_argument("--catalog", type=Path, default=CAT)
    ap.add_argument("--recipes", type=Path, default=ROOT / "tools" / "corpus" / "udf" / "buildcheck")
    ap.add_argument("--work", type=Path, default=Path("/root/udf-designs"))
    a = ap.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    w = Work(a)
    have, good = designs(), True
    broken = set(module("breaks", HERE / "breaks.py").homes())      # breaks.py's
    if a.what == "write":
        for slug in a.names:
            ids = (held_by(have[slug]) if slug in have else [c for c, r in w.rows.items() if r[0] == slug]) + [c for c in a.add.split(",") if c]
            ids = [c for c in ids if c in w.cases and c not in a.without.split(",")]
            if not ids or slug not in w.fixtures:
                sys.exit(f"{slug}: not in the plan and no design")
            if slug in have and not set(held_by(have[slug])) <= set(w.store) | set(a.without.split(",")):
                sys.exit(f"{slug}: written whole by hand; it is not made here")
            try:
                good &= w.write(slug, ids)
            finally:
                w.save()
    elif a.what == "shows":                                    # after a change of case-shows.tsv
        have = {s: d for s, d in have.items() if s not in broken}      # breaks.py writes theirs
        for slug, d in have.items():
            old = json.dumps(d)
            w.put_shows(d)
            if json.dumps(d) != old:
                (CAT / "designs" / f"{slug}.json").write_text(text_of(d), encoding="utf-8", newline="\n")
        print(f"make-designs: {sum(len(d.get('shows') or ()) for d in have.values())} lines in {sum('shows' in d for d in have.values())} designs")
    elif a.what == "accept":
        for c in a.names:
            w.store.setdefault(c, {"by": "design"})["of"] = w.of(c)
        w.save()
    elif a.what == "stale":
        n = 0
        for slug, d in have.items():
            if slug in broken:
                continue
            hits = {c: w.changed(c) for c in held_by(d)}
            if gone := [c for c, x in hits.items() if x == ["removed"]]:   # the steps that built the disk: no change to act on
                print(f"{slug}\tstill holds the steps of removed {', '.join(gone)}")
            hits = {c: x for c, x in hits.items() if x and c not in gone}
            n += bool(hits)
            if hits:
                print(slug + "\t" + "; ".join(f"{c} {'+'.join(x)}{' (by hand)' if w.store.get(c, {}).get('by') in ('hand', 'design') else ''}" for c, x in hits.items()))
        print(f"make-designs: {n} of {len(have)} designs have a changed record")
        good = not n
    elif a.what == "refresh":
        for slug in a.names or [s for s in have if s not in broken]:
            ids = held_by(have[slug])
            hits = [c for c in ids if w.changed(c)]
            if not hits or not all(w.store.get(c, {}).get("by") in ("recipe", "form", "hand") for c in ids):
                continue
            before = json.dumps(have[slug])
            good &= w.write(slug, [c for c in ids if c in w.cases])
            w.save()
            if json.dumps(designs()[slug]) == before:
                print(f"{slug}: the steps stay as they were")
    elif a.what == "breaks":
        good = module("breaks", HERE / "breaks.py").Breaks(w).make(a.names)
    else:
        good = module("trydesign", HERE / "trydesign.py").main(w, a.names, have)
    return 0 if good else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except rs.Cannot as x:
        sys.exit(f"make-designs: {x}")
