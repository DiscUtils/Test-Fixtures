#!/usr/bin/env python3
"""catalog/ntfs/confirmed.tsv and what is derived from it: who outside returns each expected answer from the stored bytes.

    confirmed.py            write confirmed.tsv, the marked blocks of catalog/ntfs/README.md and the columns writer, confirmed_by and
                            outside_confirm of routes.tsv; exit 1 on a missing input or a count that does not add up
    confirmed.py --check    write nothing; exit 1 when a file is not as derived

Inputs: the manifests and build records (images/ntfs), .corpus-work/ntfs/fix2/outside/answers.tsv (readers_table.py), the writers' own listings
(.corpus-work/ntfs/p2/images/<slug>.list.txt and .log, compared with catalog/ntfs/jobs/<slug>.job by machines/host/jobmodel.py),
catalog/ntfs/proof-kinds.tsv and checklist.tsv. An image and case without an answer in answers.tsv keeps its row of confirmed.tsv. Python 3.10+, standard library only."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
REPO = Path(__file__).resolve().parents[4]
CAT = REPO / "catalog" / "ntfs"
IMAGES = REPO / "images" / "ntfs"
ANSWERS = REPO / ".corpus-work" / "ntfs" / "fix2" / "outside" / "answers.tsv"
LISTINGS = REPO / ".corpus-work" / "ntfs" / "p2" / "images"
sys.path.insert(0, str(SKILL / "machines" / "host"))
import jobmodel  # noqa: E402

OUTSIDE = ("sleuthkit", "libfsntfs", "ntfs-3g", "ntfs3")
LISTED = {"nt4": "nt4-listing", "w2k": "w2k-listing"}
PROGRAMS = OUTSIDE + tuple(LISTED.values())
GIVES, OTHER = "gives the expected answer", "other"
HEAD = """# Who outside returns each image's expected answer (manifest `expect`, `right` first) from the image as stored. Derived by
# .claude/skills/corpus-ntfs/scripts/confirmed.py; do not edit. A row is one image and one aimed case (case `-`: the image aims at none, the whole
# volume is compared). Outside programs: sleuthkit, libfsntfs, ntfs-3g (read-only mount), ntfs3, and the writer's own listing of the volume it
# wrote (nt4-listing, w2k-listing: names, sizes and content, not the volume version). Our own reader and Windows Server 2025 are not outside
# programs. A program that returns the whole volume as compared ("same" in readers.tsv) gives a reads-as-valid answer that has no object or
# value of its own to show (a state of the volume); such a row may name a program that omits other parts of the volume. Where a case allows several
# versions, naming one of them is right. A sound case about object ids, descriptors, EAs, reparse data or USN is shown only by a program that reports
# them (NTFS-VAL-REPARSE-006 is about a folder, not the data). Every field of `right` is compared: a program that lacks one cannot show the answer; nor can one
# whose refusal of a descriptor it also gives on objects the case does not aim at; a refusal that the reader also gives on the unedited base image
# does not count as the expected error. A case's lenient answer counts like the strict one. Where the case's mistake is to report a listed name as
# missing, "not found" for it is that mistake, not the error the answer asks for. A program without the filter (WOF, deduplication) behind which the content of the
# case lies cannot show the answer. Descriptors, EAs, object ids and USN have to be returned of the case's own objects, not only of others. ntfs3 is
# read here without named streams, so it cannot show a sound case whose objects have them, nor an error case whose answer may lie on one.
# The readings lie under .corpus-work/ntfs/fix2/outside/<image>/; where that folder has no ntfs3.json, the ntfs3 reading is the build VM's read of
# the stored image in Phase 2, .corpus-work/ntfs/p2/reads/<image>/ntfs3.json.
# status: confirmed = at least one program gives the answer and none gives something else; partly = at least one gives it and at
# least one gives something else; none = no program gives it. A program that cannot show the answer, or was not run, counts for neither.
"""
COLUMNS = ("image", "case", "expected", "gives", "other", "cannot_show", "status")


def need(path):
    if not path.is_file():
        sys.exit(f"missing: {path}")
    return path


def tsv(path):
    lines = [l for l in need(path).read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")]
    return [dict(zip(lines[0].split("\t"), l.split("\t"))) for l in lines[1:]]


def load(path):
    return json.loads(need(path).read_text(encoding="utf-8"))


def listing_differences(slug):
    raw = lambda p: open(need(p), encoding="latin-1", newline="").read()
    model = jobmodel.load(str(CAT / "jobs" / f"{slug}.job"), raw(LISTINGS / f"{slug}.log"))
    return jobmodel.compare_listing(model, raw(LISTINGS / f"{slug}.list.txt"))


def writer_of(slug):
    if not (IMAGES / f"{slug}.build.json").is_file():       # a base named before a renaming
        slug = next((r["new_image"] for r in tsv(CAT / "names.tsv") if r.get("old_image") == slug and r.get("new_image")), slug)
    if not (IMAGES / f"{slug}.build.json").is_file():       # a base that is no image of the set any more: its name says the writer
        return next((w for part, w in (("-lnx-", "linux"), ("-srv-", "server2025"), ("-nt4-", "nt4"), ("-w2k-", "w2k")) if part in slug), "?")
    build = load(IMAGES / f"{slug}.build.json")
    if build.get("kind") == "closed":
        return build["closed"]["writer"]
    if "base_fixture" in build:
        return "edit:" + writer_of(build["base_fixture"]["slug"]).removeprefix("edit:")
    return "linux"


def status(gives, other):
    return "none" if not gives else "partly" if other else "confirmed"


def derive():
    answers = {}
    for r in tsv(ANSWERS):
        answers.setdefault((r["image"], r["case"]), {})[r["reader"]] = r["answer"]
    kept = {(r["image"], r["case"]): tuple(r[c] for c in COLUMNS) for r in tsv(CAT / "confirmed.tsv")}
    readers = tsv(CAT / "readers.tsv")
    rows, aimed, slugs = [], {}, []
    for f in sorted(IMAGES.glob("*.manifest.json")):
        slug = f.name[:-len(".manifest.json")]
        slugs.append(slug)
        expect = load(f).get("expect") or {}
        writer = writer_of(slug)
        diffs = listing_differences(slug) if writer in LISTED and not all((slug, c["id"]) in kept for c in expect.get("cases") or []) else None
        cases = expect.get("cases") or [{"id": "-", "result": "reads-as-valid" if expect.get("open") == "ok" else expect.get("open")}]
        for c in cases:
            case = c["id"]
            if case == "-":
                said = {r["reader"]: GIVES if r["verdict"].startswith("same") else "cannot show" if r["verdict"].startswith("not run") else OTHER
                        for r in readers if r["image"] == slug and r["read"] == "stored"}
            else:
                said = dict(answers.get((slug, case), {}))
                if not said and (slug, case) in kept:       # read on another day: its row stays, as the image does
                    aimed.setdefault(case, []).append(slug)
                    rows.append(kept[slug, case])
                    continue
                if not said:
                    sys.exit(f"{slug} {case}: no answer in answers.tsv; run readers_table.py")
                aimed.setdefault(case, []).append(slug)
            if diffs is not None:
                paths = [p.strip("/") for p in c.get("paths") or []]
                if case == "NTFS-VAL-VOLUME-005" or not paths:
                    said[LISTED[writer]] = "cannot show"
                else:
                    wrong = any(p in d for d in diffs for p in paths) or any("no end" in d for d in diffs)
                    said[LISTED[writer]] = OTHER if wrong else GIVES
            word = "refuses" if expect.get("open") == "refuses" else c.get("result") or "?"
            gives = [p for p in PROGRAMS if said.get(p) == GIVES]
            other = [p for p in PROGRAMS if said.get(p) == OTHER]
            cannot = [p for p in PROGRAMS if p in said and p not in gives and p not in other]
            rows.append((slug, case, word, ",".join(gives) or "-", ",".join(other) or "-", ",".join(cannot) or "-", status(gives, other)))
    if {r[0] for r in rows} != set(slugs):
        sys.exit("an image has no row")
    return rows, aimed, slugs


def by_image(rows):
    out = {}
    for r in rows:
        out.setdefault(r[0], []).append(r[6])
    return {k: "confirmed" if set(v) == {"confirmed"} else "none" if set(v) == {"none"} else "partly" for k, v in out.items()}


def programs(rows):
    """{program: (rows it gives, rows it gives something else, images where it gives every row it was asked about)}."""
    out = {}
    for p in PROGRAMS:
        gives = sum(p in r[3].split(",") for r in rows)
        other = sum(p in r[4].split(",") for r in rows)
        full = {r[0] for r in rows if p in r[3].split(",")} - {r[0] for r in rows if p in r[4].split(",")}
        out[p] = (gives, other, len(full))
    return out


def block_confirmed(rows):
    case, image = Counter(r[6] for r in rows), Counter(by_image(rows).values())
    text = [f"- Confirmed by ([confirmed.tsv](confirmed.tsv), the file says the rule): of {len(rows)} image and case rows, {case['confirmed']} confirmed, "
            f"{case['partly']} partly, {case['none']} none; of {sum(image.values())} images, {image['confirmed']} confirmed, {image['partly']} partly, "
            f"{image['none']} none. Rows that are partly or none wait for the user's decision or a note; Windows Server 2025 and our own reader are not counted.",
            "", "| Program | Rows with the expected answer | Rows with another |", "|---|---|---|"]
    text += [f"| {p} | {g} | {o} |" for p, (g, o, _) in programs(rows).items()]
    return "\n".join(text)


def block_proofs():
    kinds = tsv(CAT / "proof-kinds.tsv")
    n = Counter(k["kind"] for k in kinds)
    proven = n["other data"] + n["too strict"]
    pairs = len({(k["image"], k["case"]) for k in kinds})
    return (f"- Proofs (`proof-kinds.tsv`, a wrong reader of our own): {len(kinds)} rows for {pairs} image and case pairs, {proven} of them of a proving kind "
            f"(\"other data\" {n['other data']}, \"too strict\" {n['too strict']}). A sample taken earlier found 6 of 14 such rows not to hold; the readers were changed "
            f"since and not sampled again, so \"proven\" here and in the manifests is not verified.")


def routes(rows, aimed):
    path = need(CAT / "routes.tsv")
    lines = path.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    held = {r["id"]: r for r in tsv(CAT / "checklist.tsv")}
    out, writers = [lines[0]], Counter()
    for line in lines[1:]:
        cells = dict(zip(head, line.split("\t") + [""] * len(head)))
        case = cells["id"]
        images = aimed.get(case) or [s for s in held[case]["home"].split(";") if (IMAGES / f"{s}.build.json").is_file()]
        if not images:
            images = held[case]["contained"].split(";")[:1]
        cells["writer"] = ",".join(sorted({writer_of(s) for s in images}))
        mine = [r for r in rows if r[1] == case]
        got = {p for r in mine for p in r[3].split(",")}
        cells["confirmed_by"] = ",".join(p for p in PROGRAMS if p in got) or "-"
        words = {r[6] for r in mine}
        cells["outside_confirm"] = "not aimed" if not mine else "yes" if words == {"confirmed"} else "no" if words == {"none"} else "partly"
        cells["note"] = f"aimed by {len(images)} image(s)" if case in aimed else "no image aims at it; held by " + str(len(held[case]["contained"].split(";")))
        writers[cells["writer"]] += 1
        out.append("\t".join(cells[h] for h in head))
    return "\n".join(out) + "\n", writers, len(lines) - 1


def block_writers(writers, total):
    said = ", ".join(f"{w} {n}" for w, n in sorted(writers.items(), key=lambda x: (-x[1], x[0])))
    return (f"- **Writers and confirmers:** `routes.tsv`, one row per live record ({total}), derived from the images and `confirmed.tsv`: `writer` is what made the images "
            f"that aim at the record ({said}; `edit:` is a field edit of that writer's image), `confirmed_by` the outside programs that returned the expected answer, "
            f"`outside_confirm` yes / partly / no / not aimed.")


def replaced(text, name, body):
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    if start not in text or end not in text:
        sys.exit(f"README.md has no {name} block")
    a, rest = text.split(start, 1)
    return f"{a}{start}\n{body}\n{end}{rest.split(end, 1)[1]}"


def main():
    rows, aimed, slugs = derive()
    table = HEAD + "".join("\t".join(r) + "\n" for r in [COLUMNS, *rows])
    route_text, writers, total = routes(rows, aimed)
    readme = need(CAT / "README.md").read_text(encoding="utf-8")
    for name, body in (("confirmed", block_confirmed(rows)), ("proofs", block_proofs()), ("writers", block_writers(writers, total))):
        if f"<!-- {name}:start -->" in readme:
            readme = replaced(readme, name, body)
    files = {CAT / "confirmed.tsv": table, CAT / "routes.tsv": route_text, CAT / "README.md": readme}
    stale = [p.name for p, t in files.items() if not p.is_file() or p.read_text(encoding="utf-8") != t]
    if "--check" not in sys.argv[1:]:
        for p, t in files.items():
            p.write_text(t, encoding="utf-8", newline="\n")
    case, image = Counter(r[6] for r in rows), Counter(by_image(rows).values())
    print(f"{len(slugs)} images, {len(rows)} rows; rows {dict(case)}; images {dict(image)}; " +
          (f"stale: {stale}" if "--check" in sys.argv[1:] else "written"))
    return 1 if stale and "--check" in sys.argv[1:] else 0


if __name__ == "__main__":
    sys.exit(main())
