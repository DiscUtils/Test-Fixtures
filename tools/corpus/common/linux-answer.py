"""linux-answer.py <catalog> [--out FILE] [--all] [--only REGEX]: where Linux' own answer would fail, with the reason that the set gives. Run it from the root
of the set's checkout. For the sets whose view is what Linux returned; system-view.py is for those with observations of another system.

The listing of each disk (the view, what Linux returned) is held against the block of its manifest as the answer of a reader, with expect.judge():
`right`, `also`, `lenient` and `may_refuse` count, as in a test. Linux is the original program, so each place it names is a mistake in the answer, or
one where the disk was written otherwise than Linux shows it: then the row of expect.tsv that says so has the reason, which is printed beside it. A place
without a reason is an error of the set. A reason in the row of another case of the disk counts, when it is about the same object and field.

Left out: the volume's fields that the format's not-compared.tsv names (values of the running kernel), and a file that Linux shows without its content and
without an error because the run did not open it (a file without its key): what Linux says of its content is not known from the view.

Prints one line for each case and disk (fixture, case, number of places, the first, the reason); --all prints each place. --out writes the table of all
places. Exit 1 when a place has no reason. Python 3.9+, standard library only."""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import expect  # noqa: E402


def lines_of(path, manifest):
    """The view's lines, or None when it is not there."""
    chunks = expect.sidecar(manifest["views"][0], [path.parent]) if manifest.get("views") else None
    return None if chunks is None else [json.loads(x) for x in expect.split_lines(chunks)]


def places(block, view):
    """[(case or None, message)] of what Linux returned and the block does not take."""
    opens = record_opens(view)
    return expect.judge(block, view, view if opens else None)


def record_opens(view):
    return expect.record(view[0]).get("state") not in expect.fl.UNOPENED


def uncompared(catalog):
    """The fields that the format compares nowhere (not-compared.tsv)."""
    path = Path(catalog) / "not-compared.tsv"
    return {r["field"] for r in expect.table(path)} if path.is_file() else set()


def reasons(rows, slug, case, path, field, held):
    """What expect.tsv says of this place: the rows of the case whose value names the object or the volume, else such rows of the disk's other cases (held)
    about the same field, else why the case has its result."""
    rows = [r for r in rows if r["fixture"] == slug or r["fixture"] == "*" and r["case"] in held]
    mine = [r for r in rows if r["case"] == case]
    names = lambda r, text: json.dumps(text, ensure_ascii=False) in r["value"] or json.dumps(text) in r["value"]  # noqa: E731
    answers = ("right", "result", "open", "lenient", "also", "may_refuse")
    found = [r for r in mine if r["key"] in answers and names(r, path)]
    found = found or [r for r in rows if r["key"] in answers and names(r, path) and (not field or names(r, field))]
    found = found or [r for r in mine if r["key"] in ("result", "open")]
    return " / ".join(dict.fromkeys(r["why"] for r in found if r.get("why")))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("catalog")
    ap.add_argument("--out")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    catalog, images = Path("catalog") / a.catalog, Path("images") / a.catalog
    if not catalog.is_dir():
        sys.exit(f"run it from the root of the checkout that has {catalog.as_posix()}")
    table = expect.table(catalog / "expect.tsv")
    nowhere = uncompared(catalog)
    rows, unread, disks = [], [], 0
    for path in sorted(images.glob("*.manifest.json")):
        slug = path.name.removesuffix(".manifest.json")
        if not re.search(a.only, slug):
            continue
        manifest = json.loads(path.read_text(encoding="utf-8"))
        view = lines_of(path, manifest)
        if view is None or not manifest.get("expect"):
            unread.append(slug)
            continue
        disks += 1
        for case, said in places(manifest["expect"], view):
            at = re.split(r": (?=[^/]*$)", said)[0] if said.startswith("/") else "volume"
            at = next((x["path"] for x in view[1:] if x.get("path") and said.startswith(x["path"] + ": ")), at)
            field = re.match(r": ([\w:]+) is ", said[len(at):] if said.startswith(at) else "")
            if field and field[1] in nowhere:
                continue
            if "no error; right is one" in said and any(expect.unread(x) for x in view[1:] if x.get("path") == at):
                continue
            rows.append((slug, case or "-", at, re.sub(r"\s+", " ", said), reasons(table, slug, case, at, field and field[1], {e["id"] for e in manifest["expect"]["cases"]})))
    if a.out:
        Path(a.out).write_text("fixture\tcase\tobject\tplace\treason\n" + "".join("\t".join(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r if a.all else r[:2]].append(r)
    for key, rs in groups.items():
        bare = sum(not r[4] for r in rs)
        print("\t".join([*key[:2], str(len(rs)), rs[0][3][:200], f"{bare} without a reason" if bare else rs[0][4][:160]]))
    print(f"{disks} disk(s), {len(rows)} place(s) in {len({r[:2] for r in rows})} entr(ies), {sum(not r[4] for r in rows)} without a reason" + (f"; no listing: {' '.join(unread)}" if unread else ""))
    sys.exit(any(not r[4] for r in rows))


if __name__ == "__main__":
    main()
