#!/usr/bin/env python3
"""Run the gap check that closes a format (corpus-discover 8, "The gap check"): start the listers, matchers and judges, and check what they wrote.

Usage, from the repository root (state in .corpus-work/<fs>/blind/<round>/):
    blind-review.py --fs FS --round N list  --plan plan.json      write one brief and folder per lister
    blind-review.py --fs FS --round N check                       quotes and chunks of the listers; writes needs.jsonl, numbered
    blind-review.py --fs FS --round N match [--per 50] [--again 0.05]   briefs for the matchers (or a second matcher on a share of `held`)
    blind-review.py --fs FS --round N verdicts                    verdict per need, open needs to open.jsonl (with those that the
                                                                  second matcher took back), its agreement
    blind-review.py --fs FS --round N group                       brief for the one worker that groups the open needs
    blind-review.py --fs FS --round N judge  [--per 12]           checks that every open need is in one group; briefs for the judges
    blind-review.py --fs FS --round N result                      the judges' verdicts in one file, with the count and `listed_by`,
                                                                  how many listers named the group
    blind-review.py --fs FS --round N run --step list|match|again|group|judge [--jobs 10] [--minutes 60]
                                                                  run every unit of the step that has no DONE

plan.json: [{"unit": "l01", "name": "...", "lens": "...", "model": "sonnet", "material": ["linux:fs/fat/inode.c", "kernel:sys/sys.c:1-1200"],
"free": false}]. A `free` lister has no slices; its needs may give `knowledge: <where>` as the source, with an empty quote.

The briefs are the parts `list`, `match`, `group` and `judge` of .claude/skills/corpus-unit/kinds/gaps.md, with the words in braces filled.
`match` first writes view/<ID>.json (each case whole) and index.tsv (a line per case), which matchers and judges search beside
candidates.tsv; `held` counts only with a case in it.

Listers run in a folder outside the repository, with no shell, no skill, no agent and no memory: a worker started inside it (as dispatch.py does)
loads the project's skills and sees the catalog. Units of the other steps run in the repository. The runner ends when the queue is empty, and
starts nothing more after a usage limit or three failures in a row. Python 3.9+, stdlib only.
"""
import argparse, collections, concurrent.futures as cf, json, os, random, re, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import casebook  # noqa: E402
import dispatch  # noqa: E402  (its pinned models and no-window flag)

BRIEFS = Path(".claude/skills/corpus-unit/kinds/gaps.md")
VERDICTS = ("held", "partly", "absent", "ruled-out", "not-a-need")


def load(p):
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()] if Path(p).exists() else []


def fill(part, **kw):
    """the text under `## Part <part>` of the kind file, with the words in braces filled"""
    m = re.search(rf"^## Part {part}\b[^\n]*\n(.*?)(?=^## |\Z)", BRIEFS.read_text(encoding="utf-8"), re.M | re.S)
    if not m:
        raise SystemExit(f"{BRIEFS}: no part `{part}`")
    t = m[1].strip() + "\n"
    if lost := [k for k in kw if "{" + k + "}" not in t]:
        raise SystemExit(f"{BRIEFS}: part `{part}` has no place for {', '.join(lost)}")
    return re.sub(r"\{(" + "|".join(kw) + r")\}", lambda x: str(kw[x[1]]), t)


def routes(case):
    """a short summary of how the case is built: the writer and its options, or the edited fields with their offsets"""
    out = []
    for b in case.get("build") or []:
        edits = b.get("edits") or []
        out.append(f"edit {b.get('base', '?')}: " + ", ".join(f"{e.get('field', '?')}@{e.get('offset', '?')}" for e in edits[:3]) + (" ..." if len(edits) > 3 else "")
                   if b.get("by") == "field-edit" else f"{b.get('writer', '?')} {' '.join(map(str, b.get('options') or []))}".strip())
    return "; ".join(out)[:160]


def write_view(cases, view):
    """a pretty-printed file per case, for workers that read one whole"""
    view.mkdir(parents=True, exist_ok=True)
    for old in view.glob("*.json"):
        old.unlink()
    for i, r in cases.items():
        (view / f"{i}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def write_index(cases, path):
    rows = [{**r, "build": routes(r), "pointers": " ".join((r.get("pointers") or [])[:2])} for r in cases.values()]
    path.write_text(casebook.table_text(("id", "scenario", "mistake", "build", "pointers"), rows), encoding="utf-8", newline="\n")


class Review:
    def __init__(self, a):
        self.a, self.dir = a, Path(f".corpus-work/{a.fs}/blind/{a.round}").resolve()
        self.out = Path(tempfile.gettempdir()).resolve() / f"disk-reader-{a.fs}-{a.round}"     # the listers' folders: outside, with a neutral name
        self.src = Path(a.src_root)
        self.root = {}
        for s in json.loads(Path(f"catalog/{a.fs}/sources.json").read_text(encoding="utf-8"))["sources"]:
            self.root[s["name"]] = self.src / s["name"] / (s.get("tag") or s.get("version") or "")

    def file(self, tree, path):
        return self.root[tree] / path

    def lines(self, tree, path):
        return self.file(tree, path).read_text(encoding="utf-8", errors="replace").split("\n")

    def cited(self, src):
        """(tree, path, first line, last line) of a source, or None. A lister may name the version's folder (`v7.3:fs/x.c:9`, `v7.3/fs/x.c:9`, `linux:v7.3/fs/x.c:9`,
        `linux/v7.3/fs/x.c:9`) or give the whole path, where the tree's name belongs."""
        m = re.match(r"(.+?):(\d+)(?:-(\d+))?(?!\d)", src.strip().strip("`"))
        if not m:
            return None
        name, a, b = m[1].replace("\\", "/"), int(m[2]), int(m[3] or m[2])
        tree, _, path = name.partition(":")
        if ".." in name.split("/"):
            return None
        if tree in self.root and path and self.file(tree, path).is_file():
            return tree, path, a, b
        found = set()
        for t, root in self.root.items():
            heads = [root.as_posix(), f"{t}/{root.name}", f"{t}:{root.name}", root.name, t]
            for h in heads:
                rest = name[len(h):]
                if name.lower().startswith(h.lower()) and rest[:1] in ("/", ":") and rest.strip("/:") and (root / rest.lstrip("/:")).is_file():
                    found.add((t, rest.lstrip("/:")))
        return (*found.pop(), a, b) if len(found) == 1 else None             # a version that two trees share, with the file in both: nobody can say which

    def unit(self, step, name, brief, model, cwd, folder=None):
        d = self.dir / step / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "brief.md").write_text(brief, encoding="utf-8")
        (d / "unit.json").write_text(json.dumps({"model": model, "cwd": str(cwd), "folder": str(folder or d)}), encoding="utf-8")
        return d

    # ---- list
    def list(self):
        total = 0
        for p in json.loads(Path(self.a.plan).read_text(encoding="utf-8")):
            f = self.out / p["unit"]
            f.mkdir(parents=True, exist_ok=True)
            rows = []
            for m in p.get("material", []):
                tree, path, rng = (m.split(":") + [""])[:3]
                n = len(self.lines(tree, path))
                a, b = map(int, rng.split("-")) if rng else (1, n)
                rows.append((tree, path, a, min(b, n)))
                total += min(b, n) - a + 1
            text = "\n".join(f"- `{self.file(t, q).as_posix()}`, lines {a} to {b} (cite as `{t}:{q}:<line>`)" for t, q, a, b in rows)
            if p.get("free"):
                text = ("no slices. Work from what you know of real disks and programs, and from these documents and sources, which you may open where you "
                        "want:\n" + "\n".join(f"- `{r.as_posix()}` (cite as `{t}:<path>:<line>`)" for t, r in self.root.items()) +
                        "\n\nA need that no source line says gets the source `knowledge: <program, device or document you know it from>` and an empty quote. "
                        "Write 60 to 120 needs, the ones least likely to be thought of by someone who reads the code line by line; `chunks.tsv` names what you opened.")
            (f / "material.json").write_text(json.dumps(rows), encoding="utf-8")
            brief = fill("list", name=p["name"], fs=p.get("fs", self.a.fs.upper()), lens=p["lens"], material=text + "\n", folder=f.as_posix())
            self.unit("list", p["unit"], brief, p.get("model", "sonnet"), f, f)
        print(f"{total} lines of material")

    def check(self):
        needs, drop, per = [], collections.Counter(), []
        for d in sorted((self.dir / "list").iterdir()):
            f = Path(json.loads((d / "unit.json").read_text())["folder"])
            if not (f / "DONE").exists():
                print(f"{d.name}: not done")
                continue
            got = kept = 0
            for ln in (f / "needs.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
                if not ln.strip():
                    continue
                got += 1
                try:
                    n = json.loads(ln)
                    src, q = n["source"], " ".join(n.get("quote", "").split())
                    n["need"], n["wrong"], n["kind"]
                except (ValueError, KeyError):
                    drop["malformed"] += 1
                    continue
                if not src.startswith("knowledge"):
                    at, ok = self.cited(src), False
                    if at:
                        tree, path, a, b = at
                        ok = len(q) > 3 and q in " ".join(" ".join(self.lines(tree, path)[max(0, a - 6):b + 5]).split())
                        n["source"] = f"{tree}:{path}:{a}" + (f"-{b}" if b != a else "")
                    if not ok:
                        drop["quote not at its line"] += 1
                        continue
                kept += 1
                needs.append({"n": len(needs) + 1, "unit": d.name, **{k: n.get(k, "") for k in ("kind", "need", "wrong", "source", "quote")}})
            seen, chunks = collections.defaultdict(set), f / "chunks.tsv"
            for ln in chunks.read_text(encoding="utf-8", errors="replace").splitlines() if chunks.exists() else []:
                c = ln.split("\t")
                m = re.search(r"(\d+)\s*(?:-|to)\s*(\d+)", c[1]) if len(c) > 1 else None
                if m:
                    seen[c[0].strip("`").rsplit("/", 1)[-1].split(":")[-1]].update(range(int(m[1]), int(m[2]) + 1))
            mat = json.loads((f / "material.json").read_text())
            all_ = sum(b - a + 1 for _, _, a, b in mat)
            read = sum(len(seen[q.rsplit("/", 1)[-1]] & set(range(a, b + 1))) for _, q, a, b in mat)
            per.append((d.name, all_, read, got, kept))
            if all_ and read < .97 * all_:
                print(f"{d.name}: {read} of {all_} lines in chunks.tsv: resume it")
        (self.dir / "needs.jsonl").write_text("".join(json.dumps(n, ensure_ascii=False) + "\n" for n in needs), encoding="utf-8")
        (self.dir / "listers.tsv").write_text("unit\tlines\tread\tneeds\tkept\n" + "".join("\t".join(map(str, p)) + "\n" for p in per), encoding="utf-8")
        print(f"{len(per)} listers, {sum(p[1] for p in per)} lines, {sum(p[2] for p in per)} read, {len(needs)} needs kept, dropped {dict(drop)}")

    # ---- match
    def match(self):
        cat = Path(f"catalog/{self.a.fs}").resolve()
        cases = casebook.cases(cat)
        write_view(cases, self.dir / "view")
        write_index(cases, self.dir / "index.tsv")
        needs = load(self.dir / "needs.jsonl")
        step, by = "match", needs
        if self.a.again:
            step, v = "again", self.read("match")
            held = [n for n in needs if v.get(n["n"], ("",))[0] == "held"]
            by = random.Random(1).sample(held, max(1, round(self.a.again * len(held))))
        # needs from the same place go to one matcher, so that it searches once
        by = sorted(by, key=lambda n: (n["source"].split(":")[0:2], n["n"]))
        for i in range(0, len(by), self.a.per):
            d = self.dir / step / f"m{i // self.a.per + 1:02d}"
            d.mkdir(parents=True, exist_ok=True)
            (d / "needs.jsonl").write_text("".join(json.dumps({k: n[k] for k in ("n", "kind", "need", "wrong", "source")}, ensure_ascii=False) + "\n"
                                                   for n in by[i:i + self.a.per]), encoding="utf-8")
            brief = fill("match", fs=self.a.fs, needs=(d / "needs.jsonl").as_posix(), index=(self.dir / "index.tsv").as_posix(),
                         view=(self.dir / "view").as_posix(), folder=d.as_posix())
            brief += (f"\nThe number of a need is its `n`. The candidates are in `{(cat / 'candidates.tsv').as_posix()}`, one per line (`{' '.join(casebook.CANDIDATE_COLUMNS)}`); "
                      f"what the format leaves out is in `{(cat / 'rules.md').as_posix()}`, the rule book is `.claude/skills/_shared/case-rules.md`.\n")
            self.unit(step, d.name, brief, "sonnet", Path.cwd())
        print(f"{step}: {len(by)} needs, {-(-len(by) // self.a.per)} matchers")

    def read(self, step):
        v, ids = {}, {p.stem for p in (self.dir / "view").glob("*.json")}
        for f in sorted((self.dir / step).glob("*/match.tsv")):
            for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
                c = ln.split("\t") + ["", "", ""]
                if c[0].strip().isdigit() and c[1].strip() in VERDICTS:
                    word = c[1].strip()
                    if word == "held" and not any(x in ids for x in re.findall(r"[A-Z0-9]+(?:-[A-Z0-9]+)+", c[2])):
                        word = "partly"                       # held by no case: someone else decides
                    v[int(c[0])] = (word, c[2], c[3])
        return v

    def verdicts(self):
        needs, v, w = load(self.dir / "needs.jsonl"), self.read("match"), self.read("again")
        missing = [n["n"] for n in needs if n["n"] not in v]
        diff = [n for n in w if w[n][0] in ("partly", "absent")]
        open_ = [n for n in needs if v.get(n["n"], ("",))[0] in ("partly", "absent", "") or n["n"] in diff]
        with open(self.dir / "open.jsonl", "w", encoding="utf-8", newline="") as h:
            for n in open_:
                x = w[n["n"]] if n["n"] in diff else v.get(n["n"], ("absent", "", "no verdict of the matcher"))
                h.write(json.dumps({**n, "verdict": x[0], "records": x[1], "reason": x[2]}, ensure_ascii=False) + "\n")
        print(f"{len(needs)} needs: {dict(collections.Counter(x[0] for x in v.values()))}; without a verdict {len(missing)} {missing[:9]}; open {len(open_)}")
        if w:
            by = collections.Counter(next(f.parent.name for f in (self.dir / 'match').glob('*/needs.jsonl') if re.search(rf'"n": {n},', f.read_text(encoding='utf-8'))) for n in diff)
            print(f"second matcher: {len(w)} held lines read, {len(diff)} not held {dict(by)}")

    # ---- group and judge
    def group(self):
        n = load(self.dir / "open.jsonl")
        d = self.dir / "group" / "g01"
        d.mkdir(parents=True, exist_ok=True)
        (d / "open.tsv").write_text("".join("\t".join([str(x["n"]), x["unit"], x["verdict"], x["need"], x["records"], x["reason"]]).replace("\n", " ") + "\n" for x in n),
                                    encoding="utf-8")
        self.unit("group", "g01", fill("group", needs=(d / "open.tsv").as_posix(), folder=d.as_posix()), "opus", Path.cwd())
        print(f"{len(n)} open needs to group")

    def judge(self):
        needs = {n["n"]: n for n in load(self.dir / "open.jsonl")}
        groups = load(self.dir / "group" / "g01" / "groups.jsonl")
        seen = collections.Counter(i for g in groups for i in g["needs"])
        lost, more = sorted(set(needs) - set(seen)), sorted(i for i in seen if seen[i] > 1 or i not in needs)
        if lost or more:
            print(f"groups are not whole: missing {lost}, twice or unknown {more}")
            return 1
        with open(self.dir / "groups.tsv", "w", encoding="utf-8", newline="") as h:
            h.write("group\tneeds\tworkers\ttitle\n")
            for i, g in enumerate(groups, 1):
                g["group"] = f"G{i:03d}"
                g["members"] = [{k: needs[x][k] for k in ("n", "unit", "need", "wrong", "source", "records", "reason")} for x in g.pop("needs")]
                g["listed_by"] = len({m["unit"] for m in g["members"]})
                h.write(f"{g['group']}\t{len(g['members'])}\t{g['listed_by']}\t{' '.join(g['title'].split())}\n")
        for i in range(0, len(groups), self.a.per):
            d = self.dir / "judge" / f"j{i // self.a.per + 1:02d}"
            d.mkdir(parents=True, exist_ok=True)
            (d / "groups.jsonl").write_text("".join(json.dumps(g, ensure_ascii=False) + "\n" for g in groups[i:i + self.a.per]), encoding="utf-8")
            brief = fill("judge", fs=self.a.fs, batch=(d / "groups.jsonl").as_posix(), index=(self.dir / "index.tsv").as_posix(),
                         verdicts=(d / "verdicts.jsonl").as_posix())
            cat = Path(f"catalog/{self.a.fs}").resolve().as_posix()
            brief += (f"\nThe views of the cases are `{(self.dir / 'view').as_posix()}/<ID>.json`. The catalog is `{cat}`: `candidates.tsv` has the forms without a case and why, `rules.md` what the format "
                      f"leaves out, `fixture-plan.tsv` which disk holds which case, `designs/` how a disk is made, `readers.tsv` what programs did with it. Sources: `{self.src.as_posix()}/<tree>/`.\n"
                      "What a disk shows counts, not what its record hopes: when a case has no disk, say so. "
                      f"The set tests what a program lists and reads: names, attributes, times, sizes, contents, labels, refusals. End with an empty `{(d / 'DONE').as_posix()}`.\n")
            self.unit("judge", d.name, brief, "opus", Path.cwd())
        print(f"{len(groups)} groups of {len(needs)} needs, {-(-len(groups) // self.a.per)} judges")

    def result(self):
        g = [x for f in sorted((self.dir / "judge").glob("*/verdicts.jsonl")) for x in load(f)]
        rows = [x.split("\t") for x in (self.dir / "groups.tsv").read_text(encoding="utf-8").splitlines()[1:]]
        want = {c[0]: int(c[2]) for c in rows if len(c) > 3}                   # an older file may have a title of several lines
        if odd := sorted({x["group"] for x in g} - set(want)):
            print(f"verdicts for unknown groups: {odd}")
        print(f"{len(g)} verdicts, missing {sorted(set(want) - {x['group'] for x in g})}: {dict(collections.Counter((x['verdict'], x.get('severity') if x['verdict'] in ('gap', 'widen') else '') for x in g))}")
        few = sum(want.get(x["group"], 9) <= 2 for x in g if x["verdict"] in ("gap", "widen"))
        print(f"confirmed groups that only one or two listers named: {few}")
        (self.dir / "verdicts.jsonl").write_text("".join(json.dumps({**x, "listed_by": want.get(x["group"])}, ensure_ascii=False) + "\n" for x in g), encoding="utf-8")

    # ---- run
    def one(self, d):
        u = json.loads((d / "unit.json").read_text())
        f = Path(u["folder"])
        blind = d.parent.name == "list"
        tools = "Read,Grep,Glob,Write,Edit" + ("" if blind else ",Bash" if d.parent.name in ("group", "judge") else "")
        cmd = ["claude", "-p", "--model", u["model"], "--permission-mode", "acceptEdits", "--output-format", "json", "--strict-mcp-config", "--tools", tools,
               "--allowedTools", tools, "--add-dir", str(self.src), str(f)]
        env = {**dispatch.worker_env(), "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
        prompt = (d / "brief.md").read_text(encoding="utf-8") if blind else f"Read and follow `{(d / 'brief.md').as_posix()}`. Your folder is `{f.as_posix()}`."
        prompt += "\n\n(`DONE` may hold one word. You have no shell for listing: read files by the paths given.)" if blind else ""
        try:
            p = subprocess.run(cmd, input=prompt, cwd=u["cwd"], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=self.a.minutes * 60, creationflags=dispatch.NO_WINDOW)
            text = p.stdout + p.stderr
        except subprocess.TimeoutExpired:
            text = "timeout"
        (d / "run.json").write_text(text, encoding="utf-8")
        if (f / "DONE").exists():
            return d.name, "done"
        return d.name, "limit" if re.search(r"(usage|session|weekly|5-hour).{0,20}limit|hit your limit", text, re.I) else "failed"

    def run(self):
        todo = [d for d in sorted((self.dir / self.a.step).iterdir()) if (d / "unit.json").exists()
                and not (Path(json.loads((d / "unit.json").read_text())["folder"]) / "DONE").exists()]
        n, bad, row, stop = collections.Counter(), [], 0, None
        with cf.ThreadPoolExecutor(self.a.jobs) as pool:
            live = set()
            while todo or live:
                while todo and len(live) < self.a.jobs and not stop:
                    live.add(pool.submit(self.one, todo.pop(0)))
                if not live:
                    break
                fin, live = cf.wait(live, return_when=cf.FIRST_COMPLETED)
                for x in fin:
                    name, how = x.result()
                    n[how] += 1
                    row = 0 if how == "done" else row + 1
                    if how != "done":
                        bad.append(name)
                    stop = "usage limit" if how == "limit" else "three failures in a row" if row >= 3 else stop
        print(f"{self.a.step}: {dict(n)}, not started {len(todo)}" + (f", stopped: {stop}" if stop else "") + (f", again: {' '.join(bad)}" if bad else ""))
        return 1 if bad or todo else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--round", default="1")
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC", str(Path.home() / ".cache/corpus-src")))
    ap.add_argument("what", choices=["list", "check", "match", "verdicts", "group", "judge", "result", "run"])
    ap.add_argument("--plan")
    ap.add_argument("--per", type=int, default=50)
    ap.add_argument("--again", type=float, default=0)
    ap.add_argument("--step")
    ap.add_argument("--jobs", type=int, default=10)
    ap.add_argument("--minutes", type=int, default=60)
    a = ap.parse_args()
    return getattr(Review(a), a.what)()


if __name__ == "__main__":
    sys.exit(main())
