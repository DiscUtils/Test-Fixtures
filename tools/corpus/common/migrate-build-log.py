#!/usr/bin/env python3
"""Migrate build records (<slug>.build.json) to the current build record schema, losslessly. The build log is the one file of a
fixture that cannot be made again; every other sidecar is regenerated from the image and the log (regen-fixture.py), so this is the
only migration.

Per record:
  - `$schema` names the current build record schema;
  - log entries: `cases` becomes `cases_introduced`, left out when empty;
  - the top-level `cases` is dropped: the aimed cases are the union of the entries' `cases_introduced`. A listed case no entry
    introduces is kept as a note entry introducing it (at the log's first timestamp); in a record without log entries (a fixture
    that reads another's image) such cases are dropped and named in the output;
  - `configuration` is dropped: the log is the recipe. The migration first checks that the log says the same (fixturelib
    log_configuration: the last truncate's size, the format command after it, the first mount's options) and refuses otherwise;
  - the copy of the finished image into the image store (a `cp` whose target is the image's name outside its build folder) is not
    a build step: those entries are removed;
  - paths of the machine that built it become placeholders (fixture.md "Placeholders"): the repository checkout (the part of a
    logged path before tools/corpus/, .corpus-work/, .claude/skills/, catalog/<catalog>/ or images/<catalog>/, and this checkout or
    a worktree of it as WSL or Windows sees it) $REPO, the folder the log's `truncate` made the image in $WORK, --tools $TOOLS
    (default /opt/corpus), --mount $MOUNT (default /run/m); a program on the system PATH (/usr/bin, /bin, /usr/sbin, /sbin,
    /usr/local/bin) in argv[0] or after `env` assignments by its bare name. A note that quotes a design's `$IMG` names the image
    by its path instead ($WORK/<image>).
Lossless: each rewritten entry, with the placeholders put back and the bare names given their folder again, must equal the old
entry; a record where that fails is not written and the output says so.

Usage:
    migrate-build-log.py images/<catalog> | FILE.build.json ... [--tools /opt/corpus] [--mount /run/m] [--check]

--check writes nothing and says what would change. Prints one line per record that changes or fails and a summary line; validates the
records written once at the end. Exit 0 when every record is current or was migrated, 1 when one could not be, 2 when it could not
run. Python 3.9+, standard library only (schema validation with jsonschema when it is installed).
"""
import argparse
import copy
import json
import re
import sys
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fixturelib as fl  # noqa: E402

SYSTEM_BIN = ("/usr/bin/", "/bin/", "/usr/sbin/", "/sbin/", "/usr/local/bin/")


def repo_patterns():
    """Regexes of the repository checkout as a build saw it: this repository's main checkout (as /mnt/<drive>/... and as a Windows
    path), with a worktree under .claude/worktrees/<name> included."""
    root = fl.main_checkout().resolve()
    s = str(root).replace("\\", "/")
    m = re.match(r"^([A-Za-z]):/(.*)$", s)
    forms = [s]
    if m:
        forms += [f"/mnt/{m.group(1).lower()}/{m.group(2)}", f"{m.group(1)}:\\" + m.group(2).replace("/", "\\")]
    else:
        w = re.match(r"^/mnt/([a-z])/(.*)$", s)
        if w:
            forms += [f"{w.group(1).upper()}:/{w.group(2)}", f"{w.group(1).upper()}:\\" + w.group(2).replace("/", "\\")]
    out = []
    for f in forms:
        sep = "\\\\" if "\\" in f else "/"
        out.append(re.escape(f) + f"(?:{sep}\\.claude{sep}worktrees{sep}[^/\\\\\\s\"']+)?")
    return out


def bare(argv):
    argv = list(argv)
    idx = [0]
    if argv and argv[0] == "env":
        i = 1
        while i < len(argv) and "=" in argv[i] and not argv[i].startswith("-"):
            i += 1
        idx.append(i)
    for i in idx:
        if i < len(argv) and argv[i].startswith(SYSTEM_BIN):
            argv[i] = PurePosixPath(argv[i]).name
    return argv


REPO_MARK = re.compile(r"(/[^\s\"'=,;]+?)/(?:tools/corpus|\.corpus-work|\.claude/skills|catalog/[a-z0-9]+|images/[a-z0-9]+)/")


def logged_repos(rec):
    """The repository checkouts a log's paths name: the part of a path before tools/corpus/, .corpus-work/, .claude/skills/,
    catalog/<catalog>/ or images/<catalog>/ (a worktree under .claude/worktrees/<name> included), longest first."""
    found = set()
    for e in rec.get("log") or []:
        for s in (e.get("argv") or []) + [e.get("text") or ""] if isinstance(e, dict) else []:
            found.update(m.group(1) for m in REPO_MARK.finditer(str(s)) if not m.group(1).startswith("$"))
    return sorted(found, key=len, reverse=True)


def substitutions(rec, tools, mount):
    """[(regex, placeholder)] for one record, the longest first: the checkout, the build folders, the tools, the mount point."""
    subs = [(re.escape(r), "$REPO") for r in logged_repos(rec)] + [(p, "$REPO") for p in repo_patterns()]
    for e in rec.get("log") or []:
        a = e.get("argv") if isinstance(e, dict) else None
        if isinstance(a, list) and a[:2] == ["truncate", "-s"] and len(a) > 3 and "/" in a[-1] and e.get("on") != "build-vm" \
                and fl.image_owner(PurePosixPath(a[-1]).name):
            work = str(PurePosixPath(a[-1]).parent)
            if work not in ("/", ".") and not work.startswith("$"):
                subs.append((re.escape(work), "$WORK"))
    subs += [(re.escape(tools.rstrip("/")), "$TOOLS"), (re.escape(mount.rstrip("/")), "$MOUNT")]
    return list(dict.fromkeys(subs))


def to_placeholders(text, subs):
    for pat, name in subs:
        text = re.sub(pat + r"(?=[/\\]|$|[^\w.-])", lambda m, n=name: n, text)
    return text


def is_store_copy(e):
    a = e.get("argv") or []
    if e.get("kind") != "run" or not a or a[0] != "cp" or len(a) < 3:
        return False
    src, dst = a[-2], a[-1]
    return PurePosixPath(src).name == PurePosixPath(dst).name and fl.image_owner(PurePosixPath(dst).name) is not None \
        and PurePosixPath(src).parent != PurePosixPath(dst).parent


def migrate(rec, tools, mount):
    """(new record, notes) for one build record; raises ValueError when it cannot be migrated losslessly."""
    old = copy.deepcopy(rec)
    notes = []
    subs = substitutions(old, tools, mount)
    image = next((a[-1] for e in old.get("log") or [] if isinstance(e, dict) and e.get("on") != "build-vm"
                  for a in [e.get("argv") or []] if a[:2] == ["truncate", "-s"] and len(a) > 3
                  and fl.image_owner(PurePosixPath(a[-1]).name)), None)
    log = []
    for e in old.get("log") or []:
        if not isinstance(e, dict):
            raise ValueError("a log entry is not an object")
        if is_store_copy(e):
            notes.append("store copy removed")
            continue
        if isinstance(e.get("text"), str) and "$IMG" in e["text"] and image:
            # a design's host-step variable quoted in a note: the image the build made, so the note names it by its path
            e = dict(e, text=e["text"].replace("$IMG", image))
            notes.append("$IMG in a note written as the image's path")
        n = {k: v for k, v in e.items() if k != "cases"}
        cases = e.get("cases_introduced") or e.get("cases") or []
        if isinstance(n.get("argv"), list):
            n["argv"] = [to_placeholders(x, subs) for x in bare(n["argv"])]
        if isinstance(n.get("text"), str):
            n["text"] = to_placeholders(n["text"], subs)
        n.pop("cases_introduced", None)
        if cases:
            n["cases_introduced"] = list(cases)
        log.append((e, n))
    for e, n in log:   # lossless: the placeholders put back give the old entry (a bare program name keeps only its name)
        if "argv" in n and [real(x, subs, e) for x in n["argv"]] != bare(e["argv"]):
            raise ValueError(f"entry at {e.get('timestamp')}: the argv does not come back")
        if "text" in n and real(n["text"], subs, e) != e["text"]:
            raise ValueError(f"entry at {e.get('timestamp')}: the note text does not come back")
        for k in set(e) - {"cases", "cases_introduced", "argv", "text"}:
            if e[k] != n.get(k):
                raise ValueError(f"entry at {e.get('timestamp')}: field {k} changed")
    new = {"$schema": fl.schema_ref("build")}
    for k, v in old.items():
        if k not in ("$schema", "configuration", "cases", "log"):
            new[k] = v
    new["log"] = [n for _, n in log]
    listed = [c for c in old.get("cases") or [] if isinstance(c, str)]
    missing = sorted(set(listed) - set(fl.aimed_cases(new)))
    if missing and new["log"]:
        first = min(x.get("timestamp") for x in new["log"])
        new["log"].insert(0, {"timestamp": first, "on": "linux-host", "kind": "note",
                              "text": "the build aimed at these cases without a step that introduces them",
                              "cases_introduced": missing})
        notes.append(f"{len(missing)} listed case(s) kept in a note")
    elif missing:
        notes.append(f"{len(missing)} listed case(s) dropped (no build steps): {', '.join(missing)}")
    cfg = old.get("configuration")
    if isinstance(cfg, dict) and new["log"]:
        got = fl.log_configuration(new)
        want = {"size": cfg.get("size"), "format_argv": cfg.get("format_argv") or cfg.get("format"), "mount": cfg.get("mount") or []}
        if str(got["size"]) != str(want["size"]) or got["format_argv"] != want["format_argv"] or got["mount"] != want["mount"]:
            raise ValueError(f"the log does not say the configuration: log {got}, configuration {want}")
    return new, notes


def real(text, subs, entry):
    """Placeholders put back with the real text each stood for in `entry` (for the lossless check); a placeholder that stood for
    two different texts in one entry cannot be put back, and the check fails."""
    src = "\n".join((entry.get("argv") or []) + [entry.get("text") or ""])
    for pat, name in subs:
        found = {m.group(0) for m in re.finditer(pat + r"(?=[/\\]|$|[^\w.-])", src, re.M)}
        if len(found) == 1:
            text = text.replace(name, found.pop())
    return text


def targets(args):
    out = []
    for t in args:
        p = Path(t)
        out += sorted(p.glob("*.build.json")) if p.is_dir() else [p]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="+")
    ap.add_argument("--tools", default="/opt/corpus")
    ap.add_argument("--mount", default="/run/m")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    written, failed, same = [], 0, 0
    try:
        files = targets(a.targets)
        if not files:
            raise fl.Fatal("no build record found")
        for f in files:
            rec = fl.load_json(f)
            try:
                new, notes = migrate(rec, a.tools, a.mount)
            except ValueError as e:
                print(f"{f.name}: not migrated: {e}")
                failed += 1
                continue
            if new == rec:
                same += 1
                continue
            left = sorted({c for x in new["log"] for s in fl.strings(x) for c, _ in fl.path_problems(s)})
            print(f"{f.name}: {len(rec.get('log') or [])} -> {len(new['log'])} entries" + (f"; {'; '.join(sorted(set(notes)))}" if notes else "")
                  + (f"; still: {', '.join(left)}" if left else ""))
            if not a.check:
                f.write_text(json.dumps(new, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
                written.append(f)
        if written:
            fl.validate_written(written, "migrate-build-log")
    except fl.Fatal as e:
        print(f"migrate-build-log: {e}")
        return 1 if "in the files written" in str(e) else 2
    print(f"migrate-build-log: {len(written)} migrated{' (check: none written)' if a.check else ''}, {same} already current, "
          f"{failed} not migrated")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
