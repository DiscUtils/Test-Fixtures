#!/usr/bin/env python3
"""catalog/<fs>/readers.tsv from the observations (record-format.md section 7): what each reader and checker did with each image.

Usage:
    python tools/corpus/common/readers-table.py <fs> [--observations DIR ...] [--root DIR] [--check]

--observations   folders with <slug>*.observation.json (default .corpus-work/<fs>/observe and images/<fs>)
--check          write nothing; exit 1 when the table is not what the observations give
A format whose plug-in names another script (READERS_TABLE: refs) is left alone: exit 2, with --check 0.

An observation gives rows for each of its cases, by their names of today:
  reader    the reader run: the driver that `where` names, a working system
  checker   the checker run, when the case has a checker word; `shows` is what the run printed, without the plug-in's IDLE_LINES
  others    each program of `other_readers`; the plug-in's reader_result gives the word. An empty listing is no read (NOTE-12c 4): a run of a program
            that lists the volume (LISTERS: bsdtar -t, isoinfo -l or -f, mdir, unsquashfs -l, 7z l) that ended itself with exit 0 and printed no line, of an
            image whose view has entries (a path other than /), is `refuses`, whatever reader_result says.
A program is named by its package: two programs of one package are one witness, and its run with an answer other than "read" stands. The plug-in's READERS says
{program: {"reader", "origin", "role"}}, else PACKAGES here and `tool`. A sound answer about a broken image whose record asks for more is `not-detected`, as is a
checker's `no-change` on any broken image. `run` is `observe <timestamp> <reader|checker|other>`.

A format whose reader reads a group of volumes (GROUPED: lvm): where the image's view lists the case's group and the reader still said `refuses` (one
volume of the case did not come up), the word is `error-on-access`: the group was read and one volume failed (NOTE-11j 1). The case's group is the folder
that the plug-in's names_case(name, case) gives as the case's, or that holds a volume it gives; without such a name, the one folder of a view with one. Where
the view does not list it (no folder, or several and none the case's), the whole group was refused and `refuses` stays.
A format whose cases need no folder (the plug-in's CASE_FOLDERS False: ext4): a broken case that the reader read as valid, whose record expects another word, that has no
folder in its image's view (its edited object sits in another case's folder, so the engine read nothing of it and gave the mount's word), where the observation has that case
alone and the view has errors other than ENOKEY, is `error-on-access`, and `shows` names those errors with the view boot's first kernel line.
An observation of a fixture that was renamed (no manifest under its own name) is taken for the fixture of today whose first image has its SHA-256, and
among several the one names.tsv names as the new image of its old one. Of several observations of one image, the latest gives its rows; an observation of
other readers alone (other_readers, and no reader or checker word: 7-Zip run on the host) is apart, so the latest of those gives its rows beside the latest
other one, and where both give a row of one case, image, reader and role, the later observation's stands (NOTE-12d).
A hang has the time it ran into; a list that goes round (`without-end`) the case limit, 60 s or $CORPUS_CASE_LIMIT.
A valid case in the build's `cases_added` that the observation does not name gets each run's row where that run read all the observation's cases as valid.
A case in the build's `cases_dropped` gets no row of that image (a row settled by hand stays).
A row stays when no observation here has its image, reader and role; it goes when its case or its image is gone. A row settled by hand stays even then: its `run` is not
`observe ...` (a reading made elsewhere, with its note), or it is the very observation's and has another `shows` (corrected after it, with its reason; a row
with an empty `shows` and another word than the observation now gives is an earlier version's of this tool, and is replaced), or its run is
`observe ... | <note>` (a note of the hand after " | ": a row of cases_added, a word or a time set by hand) and no observation gives its case another run. The
observed row of its case, image, reader and role is left out and counted; a later observation (another `run`) replaces a corrected or noted one. An observation of an image that is not the
manifest's (another SHA-256), or of a fixture that is not there, gives no row. Prints one line, and one per row without a version, which is not written.
Exit 0; 1 for such a row, or with --check a stale table; 2 when it could not run. Python 3.9+, standard library only.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "phase2")]
import casebook  # noqa: E402
import compare as cmp  # noqa: E402
import fixturelib as fl  # noqa: E402
import formats  # noqa: E402

PACKAGES = {"e2fsck": "e2fsprogs", "debugfs": "e2fsprogs", "dumpe2fs": "e2fsprogs", "xfs_repair": "xfsprogs", "xfs_db": "xfsprogs", "btrfs": "btrfs-progs", "fsck.fat": "dosfstools",
            "mdir": "mtools", "mlabel": "mtools", "mcopy": "mtools", "mtype": "mtools", "unsquashfs": "squashfs-tools", "udfinfo": "udftools", "fsck.exfat": "exfatprogs",
            "dump.exfat": "exfatprogs", "isoinfo": "cdrkit", "xorriso": "xorriso", "vgck": "lvm2", "sgdisk": "gptfdisk", "sfdisk": "util-linux", "ntfsfix": "ntfs-3g", "ntfsinfo": "ntfs-3g"}
SHOWS = 300   # characters of a `shows`
# A folder whose list goes round (stuck kind `without-end`) runs into no time: it is seen within the time that one case has, observe.py's --case-limit (60 s, or
# $CORPUS_CASE_LIMIT as it is when this runs), and the row records that limit.
CASE_LIMIT = int(os.environ.get("CORPUS_CASE_LIMIT") or 60)
# Programs whose output is a listing of the volume, by the arguments after the program (NOTE-12c 4): an empty one with exit 0 is no read where the
# view has entries.
LISTERS = {"bsdtar": lambda args: "--list" in args or any(a.startswith("-") and not a.startswith("--") and "t" in a for a in args),
           "isoinfo": lambda args: "-l" in args or "-f" in args,
           "mdir": lambda args: True,
           "unsquashfs": lambda args: bool({"-l", "-ls", "-ll", "-lln", "-lls", "-list"} & set(args)),
           "7z": lambda args: args[:1] == ["l"], "7zz": lambda args: args[:1] == ["l"]}
# Formats whose reader reads a group of volumes, and whose view lists each group read as a folder ("type": "dir").
GROUPED = {"lvm"}


def view_errors(view):
    """{path: errors} of a view's lines whose errors are not all ENOKEY (an open without the key is no break)."""
    out = {}
    for line in view.read_text(encoding="utf-8").splitlines() if view.is_file() else []:
        try:
            x = json.loads(line)
        except ValueError:
            continue
        e = x.get("errors") if isinstance(x, dict) else None
        if isinstance(e, dict) and e and set(e.values()) != {"ENOKEY"}:
            out[x["path"]] = e
    return out


def folderless(errors, paths, case, folders, obs):
    """The view's errors that are the case's, for a broken case that has no folder on its image (a format whose cases need none,
    CASE_FOLDERS False: the engine read no object of it and gave the mount's word): all of them, where the observation has that case alone; else none."""
    if len(obs["cases"]) != 1 or any(p.startswith("/cases/") and p.split("/")[2] in folders for p in paths):
        return {}
    return errors


def view_paths(view):
    """The paths of a view (.view.jsonl): {path: type}; {} without one."""
    out = {}
    for line in view.read_text(encoding="utf-8").splitlines() if view.is_file() else []:
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if isinstance(x, dict) and isinstance(x.get("path"), str):
            out[x["path"]] = x.get("type")
    return out


def group_read(paths, case, names_case=None):
    """Whether the view's paths list the case's group (see the module's text)."""
    groups = sorted(p for p, t in paths.items() if t == "dir" and p.count("/") == 1 and p != "/")
    if names_case:
        own = {g for g in groups if names_case(g[1:], case)}
        own |= {"/" + p.split("/")[1] for p in paths if p.count("/") == 2 and "/" + p.split("/")[1] in groups and names_case(p.split("/")[2], case)}
        if own:
            return True
    return len(groups) == 1


def lists_nothing(run):
    """Whether a run of other_readers is an empty listing (NOTE-12c 4): a program of LISTERS, its own end with exit 0, no line printed."""
    argv = run.get("argv") or []
    if not argv or run.get("ended") or run.get("exit") != 0 or any((x or "").strip() for x in run.get("output") or []):
        return False
    at = formats.program(argv)
    lister = LISTERS.get(Path(argv[at]).name)
    return bool(lister and lister(list(argv[at + 1:])))


def shown(lines):
    text = casebook.cell(" / ".join(x.strip() for x in lines if x and x.strip()))
    return text if len(text) <= SHOWS else text[:SHOWS - 3] + "..."


def took(runs):
    """{"seconds", "memory_mb"} of several runs of one check: the time of all, the largest memory; {} where one has none."""
    out = {}
    if runs and all("seconds" in r for r in runs):
        out["seconds"] = round(sum(r["seconds"] for r in runs), 2)
    if runs and all("memory_mb" in r for r in runs):
        out["memory_mb"] = max(r["memory_mb"] for r in runs)
    return out


def named(fmt, argv, tools, role, driver=""):
    """The reader, version, origin and role of a run's program; version None when the observation does not have it. driver: the observation's
    `where.driver`. A program that neither the plug-in's READERS nor PACKAGES names, run beside a reference reader that is not Linux (chkdsk on
    Windows), is that system's own: named by itself, with the system's version; never by the format's one package."""
    program = Path(argv[formats.program(argv)]).name
    said = fmt.READERS.get(program) or {}
    system, _, release = (driver or "").removesuffix(" (vm)").rpartition(" ")
    if not said and program not in PACKAGES and program not in tools and fmt.REFERENCE_READER != "linux" and system == fmt.REFERENCE_READER \
            and not Path(program).suffix:   # a script of the plug-in (compare.py) is no program of the system
        said = {"reader": program, "version": release, "origin": "system"}
    package = said.get("reader") or PACKAGES.get(program) or (fmt.PACKAGES[0] if len(fmt.PACKAGES) == 1 else program)
    version = said.get("version") or tools.get(package)
    return {"reader": package, "version": version, "origin": said.get("origin", "tool"), "role": said.get("role", role)}


def sound(case, rec, word, role):
    """`not-detected` for a sound answer about a broken image."""
    if casebook.is_broken(case) and (role == "checker" and word == "no-change" or role == "reader" and word == "reads-as-valid" and cmp.expected_result(rec) != "reads-as-valid"):
        return "not-detected"
    return word


def of_reader(obs, case, x):
    """The row of the reader run for one case: its words, its kernel lines, and for a hang the time that it was given."""
    name, _, version = obs["where"]["driver"].removesuffix(" (vm)").rpartition(" ")
    log, stuck = obs.get("kernel_log") or {}, x.get("stuck") or {}
    lines = (log.get("reader_alone") or {}).get(case) or (log.get("reader") if len(obs["cases"]) == 1 else None) or []
    used = {"seconds": max(stuck["seconds"])} if stuck.get("seconds") else {"seconds": CASE_LIMIT} if stuck.get("kind") == "without-end" else {} if stuck else obs.get("reader_run") or {}
    return {"reader": name, "version": version, "origin": "system", "role": "reader", "result": x["reader"],
            "shows": shown([*(f"also {w}" for w in x.get("also") or []), *([stuck["line"]] if stuck.get("line") else []), *lines]), **used}


def of_checker(fmt, obs, x):
    runs = obs.get("checker_run") or []
    runs = runs if isinstance(runs, list) else [runs]
    found = [line for r in runs for line in [*(r.get("output") or []), r.get("ended")] if line and not fmt.IDLE_LINES.search(line)]
    return {**named(fmt, runs[0]["argv"], obs["where"].get("tools") or {}, "checker", obs["where"].get("driver")), "result": x["checker"], "shows": "" if x["checker"] == "no-change" else shown(found), **took(runs)}


def rows_of(obs, slug, fmt, records, names, added=(), grouped=None, view=None, entries=False):
    """The rows that one observation gives. added: the build's `cases_added`, valid cases recorded after the disk was observed; each gets
    the run's row where the run read every case of the observation as valid, since a reader that reads the whole disk as valid read theirs too.
    grouped: the paths of the image's view, for a format that reads a group of volumes: where they list the case's group, the reader's `refuses`
    of one volume is `error-on-access`. view: (view_errors, view_paths) of the image's view, for a format with CASE_FOLDERS False (folderless).
    entries: whether the image's view has entries (a path other than /): then an empty listing of another reader is `refuses` (lists_nothing)."""
    names_case = getattr(sys.modules.get(type(fmt).__module__), "names_case", None)
    out = []
    for old, x in obs["cases"].items():
        for case in fl.todays_cases({"fixture": slug}, [old], names):
            if case not in records:
                continue
            found = [("reader", of_reader(obs, old, x))] if x.get("reader") else []
            if grouped is not None and found and found[0][1]["result"] == "refuses" and group_read(grouped, case, names_case):
                found[0] = ("reader", {**found[0][1], "result": "error-on-access"})
            if view is not None and found and found[0][1]["result"] == "reads-as-valid" and casebook.is_broken(case) and cmp.expected_result(records[case]) != "reads-as-valid":
                errs = folderless(view[0], view[1], case, set(casebook.folders(None, case, names)) | {old}, obs)
                if errs:
                    said = [f"{', '.join(f'{op} {e}' for op, e in es.items())} at {p}" for p, es in errs.items()]
                    found[0] = ("reader", {**found[0][1], "result": "error-on-access", "shows": shown([*said, *((obs.get("kernel_log") or {}).get("view") or [])[:1]])})
            if obs.get("checker_run") and x.get("checker") not in (None, "unobserved"):
                found.append(("checker", of_checker(fmt, obs, x)))
            others = {}
            for r in obs.get("other_readers") or []:
                word = fmt.reader_result(case, r)
                empty = entries and lists_nothing(r)
                word = "refuses" if empty else word
                if word:
                    says = ["lists nothing, exit 0, where the view has entries"] if empty else (r.get("output") or [])[-3:] + [r.get("ended")]
                    row = {**named(fmt, r["argv"], obs["where"].get("tools") or {}, "reader", obs["where"].get("driver")), "result": word, "shows": "" if word == "reads-as-valid" else shown(says), **took([r])}
                    before = others.get(row["reader"])
                    if before is None or before["result"] == "reads-as-valid":
                        others[row["reader"]] = row
            for part, row in [*found, *(("other", r) for r in others.values())]:
                out.append({**row, "case": case, "image": slug, "result": sound(case, records[case], row["result"], row["role"]), "run": f"observe {obs['timestamp']} {part}"})
    one = {}   # several old names merged into one case: one row of each run, the one that did not read as valid if any
    for r in out:
        k = (r["case"], r["run"], r["reader"], r["role"])
        if k not in one or one[k]["result"] == "reads-as-valid":
            one[k] = r
    out = list(one.values())
    runs = {}
    for r in out:
        runs.setdefault((r["run"], r["reader"], r["role"]), []).append(r)
    for case in sorted(set(added) - {r["case"] for r in out}):
        if case not in records or casebook.class_of(case) != "VAL":
            continue
        out += [{**rows[0], "case": case} for rows in runs.values() if all(r["result"] == "reads-as-valid" for r in rows)]
    return out


def settled(row, seen):
    """Whether a row of the table was settled by hand (see the module's text); seen: the row the observations give for its case, image, reader
    and role, or None."""
    run, _, note = row["run"].partition(" | ")
    if not run.startswith("observe "):
        return True
    if note:   # a row of an observation with a note of the hand that set it (round 11: cases_added, a corrected word or time)
        return seen is None or seen["run"] == run
    # corrected after it, with its reason in `shows`; a row with no `shows` and another word is the tool's of an earlier version, not the hand's
    return seen is not None and seen["run"] == run and seen["shows"] != row["shows"] and (seen["result"] == row["result"] or row["shows"] != "")


LISTS = {}


def lists(images, slug):
    """fixturelib.build_lists of the fixture's build record (empty sets without one), read once."""
    if (images, slug) not in LISTS:
        build = images / f"{slug}.build.json"
        LISTS[images, slug] = fl.build_lists(json.loads(build.read_text(encoding="utf-8")) if build.is_file() else {})
    return LISTS[images, slug]


def first_image(manifest):
    return next((e for e in manifest.get("images") or [] if e.get("role") == "image"), {})


def current(obs, manifest):
    """Whether the observation is of the manifest's image."""
    first = first_image(manifest)
    return ((obs.get("images") or {}).get(first.get("file")) or {}).get("sha256_after") == first.get("sha256")


def others_alone(obs):
    """Whether an observation has the runs of other readers only: no reader or checker word of any case, no checker run."""
    return bool(obs.get("other_readers")) and not obs.get("checker_run") and not any(
        isinstance(x, dict) and (x.get("reader") or x.get("checker")) for x in (obs.get("cases") or {}).values())


def renamed(obs, images, names):
    """The fixture of today that an observation of a renamed fixture saw: the one whose first image has the SHA-256 of one of the observation's images,
    among several the one that names.tsv gives as the new image of the observation's; None when there is none or no one."""
    shas = {(x or {}).get("sha256_after") for x in (obs.get("images") or {}).values()} - {None}
    found = []
    for m in sorted(images.glob("*.manifest.json")):
        if first_image(json.loads(m.read_text(encoding="utf-8"))).get("sha256") in shas:
            found.append(m.name.removesuffix(".manifest.json"))
    if len(found) > 1:
        found = sorted({r["new_image"] for r in names if r.get("old_image") == obs.get("fixture")} & set(found))
    return found[0] if len(found) == 1 else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fs")
    ap.add_argument("--observations", nargs="+", type=Path)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    catalog, images = a.root / "catalog" / a.fs, a.root / "images" / a.fs
    if not (catalog / "cases.jsonl").is_file():
        sys.exit(print(f"readers-table: no cases.jsonl in {catalog}", file=sys.stderr) or 2)
    try:
        fmt = formats.load(a.fs)
    except formats.Fatal:
        fmt = formats.Format()   # a format without an engine: its observations have the common shape
    if fmt.READERS_TABLE:
        sys.exit(print(f"readers-table {a.fs}: the table is that of {fmt.READERS_TABLE}", file=sys.stderr) or 0 if a.check else 2)
    records, names = casebook.cases(catalog), casebook.names(catalog)
    new, skipped, seen, latest = [], 0, set(), {}
    for path in sorted(p for d in a.observations or (a.root / ".corpus-work" / a.fs / "observe", images) for p in Path(d).glob("*.observation.json")):
        obs = json.loads(path.read_text(encoding="utf-8"))
        slug = obs["fixture"]
        manifest = images / f"{slug}.manifest.json"
        if not manifest.is_file():
            slug = renamed(obs, images, names) or slug
            manifest = images / f"{slug}.manifest.json"
            if manifest.is_file():   # the fixture's image files have today's names
                first = first_image(json.loads(manifest.read_text(encoding="utf-8")))
                was = next((x for x in (obs.get("images") or {}).values() if (x or {}).get("sha256_after") == first.get("sha256")), None)
                obs = {**obs, "images": {**(obs.get("images") or {}), first.get("file"): was}}
        if not manifest.is_file() or not current(obs, json.loads(manifest.read_text(encoding="utf-8"))):
            skipped += 1
            continue
        apart = (slug, others_alone(obs))
        if latest.get(apart, ("",))[0] > obs.get("timestamp", ""):
            continue
        latest[apart] = (obs.get("timestamp", ""), path.name, obs)
    given = {}   # {(case, image, reader, role): (timestamp, row)}: of the two latest observations of an image, the later one's row
    for (slug, _), (stamp, name, obs) in sorted(latest.items()):
        seen.add(name)
        _, added, dropped = lists(images, slug)
        view = images / f"{slug}.view.jsonl"
        paths = view_paths(view)
        for r in rows_of(obs, slug, fmt, records, names, added, paths if a.fs in GROUPED else None,
                         (view_errors(view), paths) if not fmt.CASE_FOLDERS else None, any(p != "/" for p in paths)):
            k = (r["case"], r["image"], r["reader"], r["role"])
            if r["case"] not in dropped and (k not in given or given[k][0] <= stamp):
                given[k] = (stamp, r)
    new += [r for _, r in given.values()]
    lacking = [r for r in new if not r["version"]]
    new = [r for r in new if r["version"]]
    key = lambda r: (r["image"], r["reader"], r["role"])  # noqa: E731
    own = lambda r: (r["case"], *key(r))  # noqa: E731
    table = catalog / "readers.tsv"
    before = casebook.table(table, casebook.READER_COLUMNS)
    fresh = {own(r): r for r in new}
    hand = {own(r) for r in before if settled(r, fresh.get(own(r)))}   # an observation does not overwrite it
    held = [r for r in new if own(r) in hand]
    new = [r for r in new if own(r) not in hand]
    again = set(map(key, new))
    kept = [r for r in before if (key(r) not in again or own(r) in hand) and r["case"] in records and (images / f"{r['image']}.manifest.json").is_file()
            and (own(r) in hand or r["case"] not in lists(images, r["image"])[2])]
    rows = sorted([*new, *kept], key=lambda r: tuple(str(r[k]) for k in ("case", "image", "role", "reader", "version", "run")))
    text = casebook.table_text(casebook.READER_COLUMNS, rows)
    stale = not table.is_file() or table.read_text(encoding="utf-8") != text
    if not a.check and stale:
        fl.atomic_write_text(table, text)
    for r in lacking:
        print(f"{r['case']} {r['image']}: the observation has no version of {r['reader']}: name its package in the plug-in's READERS")
    print(f"readers-table {a.fs}: {len(rows)} rows, {len(kept)} of them kept, from {len(seen)} observation(s), {skipped} of other images"
          + (f", {len(held)} observed row(s) left out for a row settled by hand (delete that row to take the observation)" if held else "") + (", stale" if a.check and stale else ""))
    return 1 if lacking or a.check and stale else 0


if __name__ == "__main__":
    sys.exit(main())
