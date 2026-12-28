#!/usr/bin/env python3
"""The designs of FAT's fixtures from the tables beside this file (cases_*.py: valid forms, breaks_*.py: broken ones), each tried first.

    make-designs.py try [SLUG|PREFIX* ...] [--keep]    build each image in WSL on a loop mount (seconds, no log), check it, and write
                                              catalog/fat/designs/<slug>.json when it is right. Prints a line for each problem:
         rule      a case's rule does not hold on its own object, or held there before the edits
         reader    a reader with the case's mistake reads the same (fatread.py, mistakes.txt)
         fsck      fsck.fat's result is not the word of the catalog's record
         right     fatread.py's reader and the mounted driver differ (WSL's kernel: only a hint, the fixture's own view is the judge)
    make-designs.py tables                    catalog/fat/case-rules.tsv, case-shows.tsv and break-shows.tsv from the tables
    make-designs.py registry                  rules.md section 8 from phase2.py's REGISTRY
    make-designs.py plan                      catalog/fat/fixture-plan.tsv and .md: every case and break, its image, how it is shown, built or not
    make-designs.py readmes                   the purpose in the readmes of images/fat that still say `<fill:`, from the design
    make-designs.py judge                     proof-kinds.tsv for the images whose code page WSL's kernel lacks, from the stored image
    make-designs.py list                      slug, cases
In WSL as root (try). Python 3.9+, standard library only."""
import collections
import csv
import fnmatch
import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
COMMON = REPO / "tools" / "corpus" / "common"
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "phase2"), str(COMMON)]
import designlib as dl  # noqa: E402
import labels  # noqa: E402
import memlimit  # noqa: E402,F401

CATALOG = REPO / "catalog" / "fat"
WORK = Path(os.environ.get("CORPUS_WORK_ROOT", "/root")) / "fat-trial"
TOOLS = Path("/opt/corpus/tools")


def tables():
    for p in sorted(HERE.glob("cases_*.py")) + sorted(HERE.glob("breaks_*.py")):
        importlib.import_module(p.stem)
    return dl.IMAGES


def expected():
    out = {}
    for f in ("cases.jsonl", "invariants.jsonl"):
        for line in (CATALOG / f).read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            out[r["id"]] = r
    return out


WORDS = {w: (word, why) for w, word, why in (x.split("\t") for x in (HERE / "checker-words.tsv").read_text(encoding="utf-8").splitlines()[2:])}


class Trial:
    def __init__(self):
        import content
        import phase2
        import tally
        import tally_fat
        import wrongreaders
        from fatread import MISTAKES, Reader
        self.content, self.p2, self.tally, self.tf, self.wr, self.Reader, self.MISTAKES = content, phase2, tally, tally_fat, wrongreaders, Reader, MISTAKES
        self.fmt = phase2.FORMAT
        self.known, self.kinds, self.states, self.used = expected(), {}, collections.Counter(), set()
        self.labels = {}
        WORK.mkdir(exist_ok=True)
        self.pages = {"437"}                               # the pages that WSL's own kernel has; the VM's has all of rules.md section 8
        self.env = {**os.environ, "PATH": f"{TOOLS}/dosfstools-4.2/sbin:{TOOLS}/mtools-4.0.50/bin:{os.environ['PATH']}", **self.fmt.tool_env({})}

    def run(self, argv, ok=(0,)):
        r = subprocess.run(argv, capture_output=True, text=True, errors="replace", env=self.env, stdin=subprocess.DEVNULL)
        if ok is not None and r.returncode not in ok:
            raise RuntimeError(f"{' '.join(map(str, argv))[:200]}: exit {r.returncode}: {(r.stderr or r.stdout).strip()[-300:]}")
        return r

    def argv(self, step, mtype, names):
        import formats
        out = [str(a) for a in formats.case_steps(self.fmt, step["argv"], mtype)]
        word = out[0]
        if word in ("$CONTENT", "$FSOP", "$OPS") and "--seed" in out:
            out += ["--stream", "2"]
        head = {"$CONTENT": ["python3", str(COMMON / "content.py")], "$FSOP": ["python3", str(COMMON / "fsop.py")], "$OPS": ["python3", str(HERE / "ops.py")],
                "$FATEDIT": ["python3", str(HERE / "fatedit.py")], "$POKE": ["python3", str(COMMON / "poke.py")],
                "mkdosfs": [f"{TOOLS}/dosfstools-3.0.17/sbin/mkdosfs"]}.get(word, [word])
        out = head + out[1:]
        for k, v in names.items():
            out = [a.replace(k, v) for a in out]
        return out

    def base(self, d):
        """The image after everything before the first host step, kept by its key."""
        steps = d["steps"]
        n = next((i for i, s in enumerate(steps) if s.get("where") == "host"), len(steps))
        key = hashlib.sha256(json.dumps([d["configuration"], d.get("source"), steps[:n]], sort_keys=True).encode()).hexdigest()[:16]
        img, src = WORK / f"base-{key}.img", WORK / f"base-{key}.src"
        if not img.is_file():
            tmp = WORK / f"making-{os.getpid()}.img"
            shutil.rmtree(src, ignore_errors=True)
            src.mkdir()
            names = {"$IMG": str(tmp), "$SRC": str(src), "$SEED": dl.SEED}
            for s in d.get("source") or []:
                self.run(self.argv(s, None, names))
            cfg = d["configuration"]
            tmp.unlink(missing_ok=True)
            self.run(["truncate", "-s", cfg["size"], str(tmp)])
            if cfg["format"]:
                fmt = self.argv({"argv": cfg["format"]}, None, names)
                if not any(a == str(tmp) for a in fmt):
                    fmt.append(str(tmp))
                self.run(fmt)
            if not cfg.get("read_only"):
                self.mounted(tmp, d, [{"argv": ["mkdir", "$MOUNT/cases"]}] + steps[:n])
            tmp.rename(img)
        return img, src, n

    def mounted(self, img, d, steps):
        cfg = d["configuration"]
        mnt = WORK / f"mnt-{os.getpid()}"
        mnt.mkdir(exist_ok=True)
        opts = ["codepage=437" if o.startswith("codepage=") and o[9:] not in self.pages else o for o in cfg["mount"]]      # names in ASCII are the same
        self.run(["mount", "-t", cfg.get("mount_type") or "vfat", "-o", ",".join(["loop", *opts]), str(img), str(mnt)])
        try:
            for s in steps:
                self.run(self.argv(s, cfg.get("mount_type"), {"$MOUNT": str(mnt), "$SEED": dl.SEED}), None if s.get("may_fail") else (0,))
        finally:
            self.run(["umount", str(mnt)])

    def build(self, d, img, im):
        """The image; self.held: the cases whose rule holds already before their first step on the unmounted image, as build.py finds them."""
        self.held, asked = [], set()
        base, src, n = self.base(d)
        self.run(["cp", "--sparse=always", str(base), str(img)])
        steps, first = d["steps"][n:], True
        names = {"$IMG": str(img), "$SRC": str(src), "$SEED": dl.SEED}
        i = 0
        while i < len(steps):
            if steps[i].get("where") == "host":
                new = [c for c in steps[i].get("case") or [] if c not in asked and dl.RULES.get(c, ("-",))[0] != "-" and not any(x[:2] == ("held-before", c) for x in dl.OK)]
                asked |= set(new)
                facts = self.tf.facts(str(img)) if new and not im.page_only else None
                self.held += [c for c in new if facts and self.holds(c, facts, self.own(c, d, im))]
                self.run(self.argv(steps[i], d["configuration"].get("mount_type"), names), None if steps[i].get("may_fail") else (0,))
                i += 1
                continue
            j = i
            while j < len(steps) and steps[j].get("where") != "host":
                j += 1
            self.mounted(img, d, steps[i:j])
            i = j
        del first
        return base

    def own(self, cid, d, im):
        c = im.cases[cid]
        if c.at:
            return c.at
        return None if c.root else f"/cases/{self.fmt.case_folder(c.folder, d['configuration'].get('mount_type'))}"

    def holds(self, cid, facts, at):
        """Where the case's rule holds: `volume`, or the paths among the case's own (`at`; None: anywhere)."""
        rule = dl.RULES[cid][0]
        if rule == "-":
            return "volume"
        w = self.tally.evaluate_all(self.tally.parse(rule), facts, self.tf.VOLUME_PREFIXES)
        if w == "volume" or not w:
            return w or None
        low = (at or "").lower()
        return [p for p in w if at is None or p.lower() == low or p.lower().startswith(low + "/")] or None

    def fsck(self, img):
        class El:
            tool = staticmethod(lambda n: n)

            @staticmethod
            def run_tool(argv, cwd=None, shown=None):
                r = self.run(argv, None)
                return {"argv": argv, "exit": r.returncode, "output": (r.stdout + r.stderr).splitlines(), **({"ended": f"signal {-r.returncode}"} if r.returncode < 0 else {})}
        copy = img.with_suffix(".fsck")
        self.run(["cp", "--sparse=always", str(img), str(copy)])
        try:
            return self.fmt.check(El, copy, [], {}), copy
        finally:
            pass

    def contents(self, d, right, img):
        """The design's "content": what the log's commands do not say of the files that a reader finds (a changed name, chain or size)."""
        logged, first, out, big = {}, {}, {}, {}
        for s in (d.get("source") or []) + d["steps"]:
            a = [str(x) for x in s["argv"]]
            if a[0] == "$CONTENT":
                ident = a[a.index("--identity") + 1]
                first[ident] = 1
                if a[2].startswith("$MOUNT"):
                    r = a[a.index("--ranges") + 1] if "--ranges" in a else None
                    logged[a[2].replace("$MOUNT", "")] = (ident, None if r else int(a[a.index("--size") + 1]))
            if a[:2] == ["$OPS", "append"]:
                for f in a[4:a.index("--root")]:
                    logged[f.replace("$MOUNT", "")] = (f.replace("$MOUNT", ""), int(a[2]) * int(a[3]))
            if a[0] in ("touch",) and a[1].startswith("$MOUNT"):
                logged[a[1].replace("$MOUNT", "")] = (None, 0)
            if a[0] == "$FATEDIT" and a[2] in ("stream", "file", "big"):
                first[a[6]] = 1
            if a[0] == "$FATEDIT" and a[2] == "big":               # too large to hold here: the command says what it wrote
                at, big[a[6]] = 0, []
                for off, n in sorted(tuple(int(y, 0) for y in x.split(":")) for x in a[8:]):
                    big[a[6]] += ([{"offset": at, "length": off - at, "kind": "zero"}] if off > at else []) + [{"offset": off, "length": n, "kind": "content", "identity": a[6], "at": off}]
                    at = off + n
                if at < int(a[5]):
                    big[a[6]].append({"offset": at, "length": int(a[5]) - at, "kind": "zero"})
            if a[0] == "rm":
                for f in a[1:]:
                    logged.pop(f.replace("$MOUNT", ""), None)
        mtype = d["configuration"].get("mount_type")
        import formats
        logged = {formats.case_steps(self.fmt, [p], mtype)[0]: x for p, x in logged.items()}
        r = self.Reader(img, self.wr.design_options(d))
        r.mount()
        shown = {}
        for p, o in right["tree"].items():
            if o["type"] == "file":
                shown[p.encode("utf-8", "surrogateescape").decode("utf-8", "replace")] = o
        for p, o in shown.items():
            ident, size = logged.get(p, (None, 0))
            if o.get("sha") is None:
                continue                                       # the driver gives an error: no bytes
            want = b"" if not size else self.content.stream(dl.SEED, ident, 0, size, 2) if size else None
            if size is None or want is not None and hashlib.sha256(want).hexdigest() == o["sha"]:
                continue
            if o.get("bytes") is None and p not in big:
                raise ValueError(f"{p}: too large to tell its content from its bytes")
            out[p] = big[p] if o.get("bytes") is None else self.ranges(r, o, first)
        for a in (s["argv"] for s in d["steps"] if s["argv"][0] == "mcopy"):      # a copied file that an edit took away again
            logged.update({"/" + n: 0 for n in ([a[-1][2:]] if a[-1] != "::" else [Path(x).name for x in a[3:-1]])})
            if len(a) == 5 and a[3].startswith("$SRC/") and a[-1] != "::":        # copied under another name: the source's own is none of the volume
                logged.setdefault("/" + a[3][5:], 0)
        listed = {p.encode("utf-8", "surrogateescape").decode("utf-8", "replace") for p in right["tree"]}      # with an error too: the view has its line
        for p in logged:
            if p not in listed:
                out[p] = None
        return out

    def ranges(self, r, o, idents):
        """What the bytes of a file are, from its lines: the generator's lines name their file and offset."""
        data, out = o.get("bytes", b""), []
        cut = {i.encode("utf-8")[:46].ljust(46): i for i in idents}

        def add(off, n, kind, **k):
            last = out[-1] if out else None
            if last and last["kind"] == kind and (kind == "zero" or kind == "content" and last["identity"] == k["identity"] and last["at"] + last["length"] == k["at"]):
                last["length"] += n
            elif last and kind == last["kind"] == "other":
                last["length"] += n
            else:
                out.append({"offset": off, "length": n, "kind": kind, **k})
        for off in range(0, len(data), 64):
            b = data[off:off + 64]
            near = out[-1]["identity"] if out and out[-1]["kind"] == "content" else None      # a short last line names several files: the one before it first
            ident = next((i for c, i in sorted(cut.items(), key=lambda x: x[1] != near) if len(b) > 26 and b[26:63] == c[:37][:len(b) - 26]), None) if re.match(rb"[0-9a-f]{16} [0-9a-f]{8} ", b) else None
            if ident is None and out and out[-1]["kind"] == "content" and len(b) <= 26:
                ident = out[-1]["identity"]
            at = int(b[:16], 16) if ident and len(b) >= 16 else out[-1]["at"] + out[-1]["length"] if ident else 0
            if ident and self.content.stream(dl.SEED, ident, at, len(b), 2) == b:
                add(off, len(b), "content", identity=ident, at=at)
            elif not b.strip(b"\0"):
                add(off, len(b), "zero")
            else:
                add(off, len(b), "other")
        for x in out:
            if x["kind"] == "other":
                b = data[x["offset"]:x["offset"] + x["length"]]
                x["what"] = "what the edit of the image left there: " + (b[:40].decode("latin-1").strip() if b[:40].isascii() and b[:40].decode("latin-1").isprintable() else "bytes of a structure")
                x["sha256"] = hashlib.sha256(b).hexdigest()
            elif x["kind"] == "content" and x["at"] == x["offset"]:         # what the engine takes where nothing is said
                del x["at"]
        return out

    def kind_broken(self, right, whole, wrong, where, mended):
        """What the reader with the mistake makes of a broken volume, against the driver's way, a word for the plan, judged object by object (`where`: the places that
        differ and belong to the case). `the old data`: all that it shows there stood there before the break (or, an entry that the break wrote, stands there after
        the repair), so the check that it lacks protects nothing here. `too strict`: it refuses what the driver reads, which is sound with a broken volume."""
        def files(r):
            return {p: {k: o.get(k) for k in ("type", "size", "sha")} for p, o in r.get("tree", {}).items()
                    if not p.endswith("/") or o["type"] == "none"}                  # with "none" it is an entry without a name, else the listing of the folder

        def fails(r, p):
            up = [p[:i] for i, c in enumerate(p) if c == "/"] + [p.rstrip("/")]
            return any("error" in r["tree"].get(x, {}) or "error" in r["tree"].get(x + "/", {}) and r["tree"][x + "/"]["type"] == "dir" for x in up)      # else an empty name
        if wrong.get("stops") or any(o.get("endless") for o in wrong.get("tree", {}).values()):
            return "does not end"
        shown, old, later = files(wrong), files(whole), files(mended or {})
        stood = lambda p: shown.get(p) == old.get(p) or p not in old and shown.get(p) == later.get(p)  # noqa: E731
        if right.get("refused"):
            return "gate" + (", the old data" if all(map(stood, {*shown, *old})) else "")
        if wrong.get("refused"):
            return "too strict"
        if all(p.startswith("volume.") for p in where):
            return "label" if list(where) == ["volume.label"] else "volume numbers"
        if not files(right) and shown:
            return "nothing there" + (", the old data" if all(map(stood, {*shown, *old})) else "")
        found = {}
        for p in where:
            if not p.startswith("volume."):
                a, b = fails(right, p), fails(wrong, p)
                if wrong["tree"].get(p, {}).get("type") == "none" and (not a and p not in right["tree"] or p.endswith("/")):
                    found.setdefault("gate" if a else "other data", []).append(False)      # a name that is none, and opens nothing
                    continue
                if a and b:
                    continue
                found.setdefault("gate" if a and not b else "too strict" if b else "other data", []).append(
                    None if p not in shown and p not in old else shown.get(p) == old.get(p) if not a else stood(p))      # None: only the driver shows it
        k = next((k for k in ("other data", "gate", "too strict") if k in found), "too strict")
        return k + (", the old data" if k != "too strict" and True in found[k] and False not in found[k] else "")

    def kind(self, right, wrong, where):
        """What the reader with the mistake makes of a valid volume, against the driver's way: a word for the plan."""
        def files(r):
            return {p: {k: o.get(k) for k in ("type", "size", "sha")} for p, o in r.get("tree", {}).items()}
        if wrong.get("stops") or any(o.get("endless") for o in wrong.get("tree", {}).values()):
            return "does not end"
        if right.get("refused"):
            return "gate"
        times = ("mtime", "atime", "btime")
        if "refused" not in wrong and where and all(p in wrong["tree"] and p in right["tree"] and {k: v for k, v in wrong["tree"][p].items() if k not in times or v is not None}
                                                    == {k: v for k, v in right["tree"][p].items() if k not in times or wrong["tree"][p].get(k) is not None} for p in where):
            return "no time"
        if "refused" not in wrong and all(p.startswith("volume.") for p in where):
            return "label" if list(where) == ["volume.label"] else "volume numbers"
        if "refused" not in wrong and not any(p != "/" for p in files(right)) and any(p != "/" for p in files(wrong)):
            return "nothing there"
        return "too strict" if wrong.get("refused") or any("error" in o and "error" not in right["tree"].get(p, {"error": 0}) for p, o in wrong["tree"].items()) else "other data"

    def attempt(self, im, keep=False):
        """[problems] of one image; its design is written when there is none."""
        d, bad = im.design(self.p2.options), []
        img = WORK / f"{im.slug}.img"
        base = self.build(d, img, im)
        bad += [f"rule {c}: held before the edits" for c in self.held]
        facts = self.tf.facts(str(img))
        opts = self.wr.design_options(d)
        rd = self.Reader(img, opts)
        rd.keep = True
        right = rd.all()
        got, unseen, whole = {}, im.page_only, None
        res, copy = self.fsck(img)
        state = "crash" if any(r.get("ended") for r in res["runs"]) else res["state"]
        mended = self.Reader(copy, opts).all() if state == "fixed" else None
        for cid, c in im.cases.items() if not unseen else ():
            at = self.own(cid, d, im)
            if cid not in self.known:
                bad.append(f"rule {cid}: the catalog has no such record")
                continue
            if cid not in dl.RULES:
                bad.append(f"rule {cid}: none")
                continue
            w = self.holds(cid, facts, at)
            if not w:
                bad.append(f"rule {cid}: does not hold at {at or 'any object'}: {dl.RULES[cid][0]}")
            for m in c.mistakes.split() if c.mistakes != "-" else []:
                if m not in self.MISTAKES:
                    bad.append(f"reader {cid}: no mistake {m}")
                    continue
                diff = self.wr.differences(img, opts, [m], right)
                mine = list(diff) if at is None or right.get("refused") else [p for p in diff if p == at or p.startswith(at.rstrip("/") + "/") or p == "refused"]
                if not mine:
                    bad.append(f"reader {cid}: {m} reads the same{' there' if diff else ''}")
                else:
                    if "-INV-" not in cid:
                        self.kinds[im.slug, m] = self.kind(right, self.Reader(img, opts, [m]).all(), diff)
                    else:
                        whole = whole or self.Reader(base, opts).all()
                        if self.wr.differences(base, opts, [m], whole):
                            bad.append(f"reader {cid}: {m} reads the unbroken volume wrong too")
                        self.kinds[im.slug, m] = self.kind_broken(right, whole, self.Reader(img, opts, [m]).all(), mine, mended)
                    got.setdefault(cid, []).append(f"{m}: {self.wr.said(mine[0], diff[mine[0]])}")
            if not c.mistakes:
                bad.append(f"reader {cid}: no mistake named")
        if "refused" not in right:
            said, failed = labels.shown(img)
            mine = right.get("volume", {}).get("label")
            mine = bytes.fromhex(mine).split(b"\0")[0] if mine else None
            self.labels[im.slug] = mine, said, failed
            if labels.agree(mine, said) < 2:
                bad.append(f"label: the reader gives {mine!r}, the tools {said}")
        self.states[state, "-inv-" in im.slug] += 1
        off, lost = {}, {}
        if state == "fixed" and "refused" not in right:        # whether the repair took something away is judged by the views, as observe.py does
            files = lambda r: {p: {k: v for k, v in o.items() if k != "bytes"} for p, o in r.get("tree", {}).items()}  # noqa: E731
            mended.setdefault("volume", {})
            was, now = files(right), files(mended)
            later = labels.shown(copy)[0]
            label_kept = all(v is None or v == later[k] for k, v in said.items())         # the volume's record has the three tools' answers, and the engine compares them
            for cid in im.cases if not unseen else ():
                at = self.own(cid, d, im)
                one, two = ({p: o for p, o in t.items() if at is None or (p + "/").startswith(at.rstrip("/") + "/")} for t in (was, now))
                if not any("error" in o for o in one.values()):    # else the engine asks what the volume held before the break
                    lost[cid] = "fixed, nothing lost" if one == two and (at is not None or label_kept and right["volume"]["serial"] == mended["volume"].get("serial")) else "fixed, something lost"
        table = {"fixed, nothing lost": {"fix-no-loss"}, "fixed, something lost": {"fix-discards-data"}, "clean": {"no-change"}, "fixed": {"fix-no-loss", "fix-discards-data"}, "report-only": {"report-only"}, "abort": {"abort"}, "crash": {"abort", "crashes"}}
        for cid in im.cases if not unseen else ():
            want = self.known.get(cid, {}).get("expected") or {}
            want = want.get("checker")
            if isinstance(want, list):                         # an invariant's record: a word for each break
                k = int(re.search(r"-b(\d+)$", im.slug)[1])
                want = {x["action"] for x in want if x.get("element", k) == k}
            alts = {want} if isinstance(want, str) else set(want or ())
            alts |= {"no-change"} if "not-detected" in alts else set()
            words = table[lost.get(cid, state)]
            if alts and (not alts & words or WORDS.get(im.slug, ("",))[0] in words):   # a line for the image itself: the trial cannot tell, and the final image did
                who = next((w for w in (im.slug, cid) if w in WORDS and WORDS[w][0] in words), None)
                if who:                                        # checker-words.tsv says so: the design accepts this word and no other
                    d.setdefault("accepted", []).append({"text": f"checker word of {cid}: {WORDS[who][0]}", "reason": WORDS[who][1]})
                    self.used.add(who)
                else:
                    off.setdefault("/".join(sorted(alts)), []).append(cid)
        for want, ids in off.items():
            text = res["runs"][0]["output"][1:]
            lines = [x.strip() for i, x in enumerate(text) if "Not auto-correcting" not in x and not any("Not auto-correcting" in y for y in text[i + 1:i + 3])]
            bad.append(f"fsck {' '.join(ids[:3])}{f' and {len(ids) - 3} more' if len(ids) > 3 else ''}: {lost.get(ids[0], state)}, the record says {want}: " + " / ".join(lines)[:600])
        copy.unlink(missing_ok=True)
        shows = {}
        for cid, c in im.cases.items():
            text = c.shows or "; ".join(self.MISTAKES[m] for m in c.mistakes.split() if m in self.MISTAKES)
            shows[cid] = text + (" (" + "; ".join(got[cid]) + ")" if cid in got else "")
        d["shows"] = shows
        if "refused" not in right:
            content = self.contents(d, right, img)
            if content:
                d["content"] = {**content, **(d.get("content") or {})}
        if not keep:
            img.unlink()
        (CATALOG / "designs").mkdir(exist_ok=True)
        out = CATALOG / "designs" / f"{im.slug}.json"
        if not bad:
            text = dl.dump(d)
            if not out.is_file() or out.read_text(encoding="utf-8") != text:
                out.write_text(text, encoding="utf-8", newline="\n")
        return bad


def write_tables():
    images = tables()

    def tsv(name, head, rows):
        with (CATALOG / name).open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_NONE, lineterminator="\n", escapechar=None, quotechar=None)
            w.writerow(head)
            w.writerows(rows)
    tsv("case-rules.tsv", ["id", "rule", "note"], [[c, r, n] for c, (r, n) in sorted(dl.RULES.items())])
    tsv("rule-ok.tsv", ["check", "id", "reason"], sorted(dl.OK))
    valid, broken = {}, {}
    homes = collections.Counter(c for im in images.values() for c in im.cases)
    for im in images.values():
        for cid, c in im.cases.items():
            key = f"{cid}/{im.slug}" if homes[cid] > 1 else cid
            row = [key, c.mistakes or "-", c.shows]
            (broken if "-INV-" in cid else valid)[key] = row
    tsv("case-shows.tsv", ["case", "mistakes", "shows"], [valid[k] for k in sorted(valid)])
    tsv("break-shows.tsv", ["case", "mistakes", "shows"], [broken[k] for k in sorted(broken)])


def write_plan():
    """fixture-plan.tsv: one row for each image of a case or break; fixture-plan.md: the counts of that table and what has no image."""
    import finished
    images, known = tables(), expected()
    kinds = {}
    for x in (CATALOG / "proof-kinds.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        slug, m, k = x.split("\t")
        kinds[slug, m] = k
    near = {}
    for x in (CATALOG / "siblings.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        slug, m, _, sibling, _, refusal = x.split("\t")
        near[slug, m] = "Linux refuses" if sibling == "-" else "no sibling" if sibling == "NO SIBLING" or refusal.endswith("the same") else ""
    done, rows = {s: finished.why_not(s) is None for s in images}, []
    order = ("other data", "does not end", "too strict", "gate", "label", "volume numbers", "nothing there", "no sibling", "no time", "Linux refuses", "judged", "not run")
    choice = {"FAT-" + a: b for a, b in (x.split("\t") for x in (HERE / "linux-choice.tsv").read_text(encoding="utf-8").splitlines()[2:])}
    for s, im in images.items():
        d = json.loads((CATALOG / "designs" / f"{s}.json").read_text(encoding="utf-8")) if (CATALOG / "designs" / f"{s}.json").is_file() else {}
        for cid, c in im.cases.items():
            mine = [x["argv"] for x in d.get("steps", []) + d.get("source", []) if cid in (x.get("case") or [])]
            how = "edit" if any(a[0] == "$FATEDIT" for a in mine) else "tool" if any(a[0] not in ("$CONTENT", "$OPS", "$FSOP", "mkdir", "touch", "rm", "sync", "mv") for a in mine) else "driver" if not c.root else "format or driver"
            ks = sorted({kinds.get((s, m), "not run") for m in c.mistakes.split()} if c.mistakes != "-" else {"judged"}, key=lambda k: (order.index(k.split(",")[0]), k))
            if "-INV-" not in cid and c.mistakes != "-":        # a valid form: only what has a sibling proves something (siblings.py)
                ks = sorted({near.get((s, m), "no sibling") or kinds[s, m] if (s, m) in kinds else "not run" for m in c.mistakes.split()}, key=order.index)
            if "-INV-" in cid:                                  # with a broken volume a refusal proves least
                ks.sort(key=lambda k: k == "too strict")
            name = cid + (re.search(r"-b\d+$", s)[0] if "-INV-" in cid else "")
            why = choice.get(name, "") or choice.get(f"{name}/{s}", "") or ("a reader may refuse what is broken; the driver reads on" if "-INV-" in cid and ks[0] == "too strict" else "")
            rows.append((name, s, f"FAT{im.base}" if im.base else "-", how, ks[0], " ".join(c.mistakes.split()) if c.mistakes != "-" else "", "yes" if done[s] else "no", why))
    rows += [(c.replace("FAT-FAT-", "FAT-"), "", "", "", "none", "", "no", "") for c in dl.SKIPPED]
    rows.sort()
    (CATALOG / "fixture-plan.tsv").write_text("id\timage\tvolume\thow\tproof\tmistakes\tbuilt\tlinux_choice\n" + "".join("\t".join(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
    breaks = {f"{i}-b{k}" for i, r in known.items() if "-INV-" in i for k in range(len(r["break"]) if isinstance(r["break"], list) else 1)}
    cases = {i for i in known if "-INV-" not in i}
    have = {r[0] for r in rows}
    if have != cases | breaks:
        print("without a row:", *sorted((cases | breaks) - have), "; unknown:", *sorted(have - cases - breaks))
    out = ["# FAT fixture plan", "", "Written by `make-designs.py plan` from the tables (`cases_*.py`, `breaks_*.py`), `proof-kinds.tsv` and the store; one row for each image of a case or break is in",
           "[fixture-plan.tsv](fixture-plan.tsv). Not edited by hand.", "", "## Totals", "", "| | Cases | Breaks |", "|---|---|---|"]
    ids = lambda t, w: len({r[0] for r in rows if ("-INV-" in r[0]) == w and t(r)})  # noqa: E731
    line = lambda name, t: out.append(f"| {name} | {ids(t, False)} | {ids(t, True)} |")  # noqa: E731
    line("In the catalog", lambda r: True)
    line("With an image designed", lambda r: r[1])
    line("Built, all their images", lambda r: r[1] and all(x[6] == "yes" for x in rows if x[0] == r[0]))
    line("Without an image", lambda r: not r[1])
    out.append(f"| Images designed | {sum(1 for s in images if '-inv-' not in s)} | {sum(1 for s in images if '-inv-' in s)} |")
    out.append(f"| Images built | {sum(1 for s in images if '-inv-' not in s and done[s])} | {sum(1 for s in images if '-inv-' in s and done[s])} |")
    best = {}
    for r in rows:
        if r[1] and not r[7]:
            best[r[0]] = min(best.get(r[0], "not run"), r[4], key=lambda k: (order.index(k.split(",")[0]), "," in k))
    out += ["", "How a case or break is shown (the best of its images): a reader with one named mistake (`mistakes.txt`) gives, where the right one does not,", "",
            "| Proof | Cases | Breaks | Meaning |", "|---|---|---|---|"]
    for k, text in (("other data", "wrong names, data, sizes, times, label or space"), ("other data, the old data", "what stood there before the break: the driver's way differs from it, and no harm is done"),
                    ("does not end", "it goes round for ever, or stops on a division by zero"), ("too strict", "an error or no volume, where the driver reads"),
                    ("label", "another label: held against the tools of `labels.py`, no word of the driver's"), ("volume numbers", "the same files, with another serial number, state, size or free space"),
                    ("nothing there", "files, where the driver shows an empty root"), ("nothing there, the old data", "the files that stood there before the break, where the driver shows an empty root"),
                    ("gate", "a volume, a folder or a file, where the driver refuses it; names or data are wrong"), ("gate, the old data", "a volume, a folder or a file with everything right in it, where the driver refuses it"),
                    ("no sibling", "a reader with the mistake is named, but it reads no volume with the same structure right, so it may fail everywhere: not proven (`siblings.tsv`)"),
                    ("no time", "the reader with the mistake gives no time where the driver gives one: no wrong result, so not proven"),
                    ("Linux refuses", "the driver refuses a volume that the format allows: a reader that shows its files is right, so there is no wrong one"),
                    ("judged", "no such mistake can be named: the design says what a wrong reader would show"), ("not run", "only the build can tell: WSL's kernel lacks the code page")):
        n, b = (sum(1 for i, x in best.items() if x == k and ("-INV-" in i) == w) for w in (False, True))
        if n or b:
            out.append(f"| {k} | {n} | {b} | {text} |")
    said = {x[0] for x in rows if x[7]}
    out.append(f"| Linux's choice | {sum('-INV-' not in r for r in said)} | {sum('-INV-' in r for r in said)} | another reader or the specification does otherwise, or a refusal is sound too (column `linux_choice`): not counted as proven above |")
    differs = [x.split("\t") for x in (CATALOG / "label-differs.tsv").read_text(encoding="utf-8").splitlines()[1:]]
    out += ["", "## Where one label tool disagrees", "", "The label the plan calls right is what at least two of the three tools show. On these images the third shows another one (`make-designs.py try`,",
            "`label-differs.tsv`): a difference among real readers, so an alternative and no mistake.", "", "| Image | Right | fatlabel | mlabel | blkid |", "|---|---|---|---|---|"] + ["| " + " | ".join(x) + " |" for x in differs]
    out += ["", "## Without an image", "", "| Id | Why |", "|---|---|"] + [f"| {c.replace('FAT-FAT-', 'FAT-')} | {w} |" for c, w in sorted(dl.SKIPPED.items())]
    (CATALOG / "fixture-plan.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(x for x in out if x.startswith("| ")))


def write_readmes():
    """The purpose in each fixture's readme, all behind its paragraph of facts: the design's own, and what a careless reader shows of its cases. Written anew each time,
    so that it is never that of an earlier design."""
    n = 0
    for p in sorted((CATALOG.parents[1] / "images" / "fat").glob("*.readme.md")):
        text = p.read_text(encoding="utf-8")
        slug = p.name[:-len(".readme.md")]
        design = CATALOG / "designs" / f"{slug}.json"
        m = re.search(r"(?<=\n\n)(?!\*\*Facts|# )(?s:.+)\Z", text)
        if not m or not design.is_file():
            continue
        d = json.loads(design.read_text(encoding="utf-8"))
        said = [re.sub(r" \(.*\)$", "", x, flags=re.S) for x in d.get("shows", {}).values()]
        said = [x for x in dict.fromkeys(said) if x][:3]
        end = lambda x: x if x.endswith(".") else x + "."  # noqa: E731
        body = end(d["purpose"][:1].upper() + d["purpose"][1:]) + (" What a careless reader does with it: " + "; ".join(x.rstrip(".") for x in said) + "." if said else "")
        new = text[:m.start()] + body + "\n"
        if new != text:
            p.write_text(new, encoding="utf-8", newline="\n")
            n += 1
    print(f"{n} readmes given their purpose")


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    if a[0] == "tables":
        write_tables()
        return 0
    if a[0] == "readmes":
        write_readmes()
        return 0
    if a[0] == "plan":
        write_plan()
        return 0
    images = tables()
    if a[0] == "registry":
        import phase2
        p = CATALOG / "rules.md"
        text = p.read_text(encoding="utf-8")
        head, mark, rest = text.partition("## 8. Scoped view keys\n")
        tail = "\n## " + rest.split("\n## ", 1)[1] if "\n## " in rest else ""
        rows = "".join(f"| `{k}` | {m} | `{kind}` | {enc} | `{src}` |\n" for k, (m, kind, enc, src) in sorted(phase2.REGISTRY.items()))
        p.write_text(head + mark + "\nThe keys of a fixture's view that only FAT has, one a row; written from `REGISTRY` of `corpus-fat/scripts/phase2.py` by\n"
                     "`make-designs.py registry`. `reader` is the driver of the pinned kernel in the build VM, on a read-only mount.\n\n"
                     "| Key | Meaning | Kind | Encoding | Source |\n|---|---|---|---|---|\n" + rows + tail, encoding="utf-8", newline="\n")
        return 0
    if a[0] == "list":
        for s, im in images.items():
            print(s, *im.cases)
        return 0
    if a[0] == "judge":
        import finished
        import fixturelib as fl
        t, rows, bad = Trial(), {}, 0
        for s, im in images.items():
            if not im.page_only:
                continue
            if why := finished.why_not(s):
                print(f"{s}: not finished: {why}"[:200])
                bad += 1
                continue
            img = WORK / f"{s}.img"
            img.unlink(missing_ok=True)
            fl.unpack_image(fl.image_dir("fat") / f"{s}-img0.vhdx", img)
            d = json.loads((CATALOG / "designs" / f"{s}.json").read_text(encoding="utf-8"))
            opts, facts = t.wr.design_options(d), t.tf.facts(str(img))
            right = t.Reader(img, opts).all()
            for cid, c in im.cases.items():
                at = t.own(cid, d, im)
                if not t.holds(cid, facts, at):
                    print(f"{s}: rule {cid} does not hold")
                    bad += 1
                for m in c.mistakes.split():
                    diff = t.wr.differences(img, opts, [m], right)
                    mine = [x for x in diff if at is None or x == at or x.startswith(at.rstrip("/") + "/")]
                    if not mine:
                        print(f"{s}: {cid}: {m} reads the same")
                        bad += 1
                        continue
                    rows[s, m] = t.kind(right, t.Reader(img, opts, [m]).all(), diff)
                    print(f"{s}: {cid}: {rows[s, m]}: {m}: {t.wr.said(mine[0], diff[mine[0]])}")
        p = CATALOG / "proof-kinds.tsv"
        old = {tuple(x.split("\t")[:2]): x.split("\t")[2] for x in p.read_text(encoding="utf-8").splitlines()[1:]}
        p.write_text("image\tmistake\tkind\n" + "".join(f"{x}\t{y}\t{k}\n" for (x, y), k in sorted({**old, **rows}.items())), encoding="utf-8", newline="\n")
        return 1 if bad else 0
    keep, a = "--keep" in a, [x for x in a[1:] if x != "--keep"]
    write_tables()
    t, n, wrong = Trial(), 0, 0
    for s, im in images.items():
        if a and not any(fnmatch.fnmatch(s, p) for p in a):
            continue
        n += 1
        try:
            bad = t.attempt(im, keep)
        except (RuntimeError, LookupError, ValueError, OSError) as e:
            bad = [f"build: {type(e).__name__} {e}"]
        wrong += bool(bad)
        for b in bad:
            print(f"{s}: {b}")
    if t.kinds:
        p = CATALOG / "proof-kinds.tsv"
        old = {tuple(x.split("\t")[:2]): x.split("\t")[2] for x in p.read_text(encoding="utf-8").splitlines()[1:]} if p.is_file() else {}
        new = {k: v for k, v in {**old, **t.kinds}.items() if k[0] in images and k[1] in " ".join(c.mistakes for c in images[k[0]].cases.values()).split()}
        p.write_text("image\tmistake\tkind\n" + "".join(f"{a}\t{b}\t{c}\n" for (a, b), c in sorted(new.items())), encoding="utf-8", newline="\n")
    if t.labels:
        n3 = [s for s, (mine, said, bad) in t.labels.items() if labels.agree(mine, said) < 3]
        print(f"labels: {len(t.labels)} images; all three tools show the reader's on {len(t.labels) - len(n3)}, not on:")
        for s in n3:
            mine, said, bad = t.labels[s]
            print(f"  {s}: the reader {mine}; " + ", ".join(f"{k} {'failed' if k in bad else v}" for k, v in said.items()))
        if not a:
            word = lambda v: v.decode("cp850") if v else "none"  # noqa: E731
            (CATALOG / "label-differs.tsv").write_text("image\treader\tfatlabel\tmlabel\tblkid\n" + "".join("\t".join(
                [s, word(t.labels[s][0])] + ["failed" if k in t.labels[s][2] else word(t.labels[s][1][k]) for k in ("fatlabel", "mlabel", "blkid")]) + "\n" for s in n3), encoding="utf-8", newline="\n")
    if not a:
        print("checker-words.tsv, not needed:", *sorted(set(WORDS) - t.used))
    print("fsck.fat:", ", ".join(f"{k} {t.states[k, False]} valid and {t.states[k, True]} broken" for k in sorted({k for k, _ in t.states})))
    print(f"{n} tried, {wrong} with problems")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
