#!/usr/bin/env python3
"""The paragraph of each broken form's readme, below the generated facts, from the case's record (the edits), catalog/udf/break-shows.tsv (what a
reader shows, and what the mark says of it) and break-plan.tsv. The generated paragraphs (**Facts**, **Refused**) stay as they are.

    python break-readmes.py [--check]     from the root of the repo; --check writes nothing and exits 1 when a readme differs"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools" / "corpus" / "common"))
import casebook  # noqa: E402

CAT, IMAGES = Path("catalog/udf"), Path("images/udf")
ALSO = {"UDF-DMG-VAT-021": "A table stands five blocks before the end; a lenient reader searches back to it, as NetBSD and udfinfo do, and shows the volume with `/file`. Wrong is the older folder of the partition below.",
        "UDF-VAL-DIR-023": "On this disk the whole long entry is written, into the folder's second block, with a right CRC and checksum, and the other names follow it."}
MORE = {"UDF-DMG-PMAP-017": "; length of the image file = cut to 3800 blocks of 2048 bytes (7782400 bytes), as the last step"}      # an edit that the record has no field for


def rows(name):
    return [x.split("\t") for x in (CAT / name).read_text(encoding="utf-8").splitlines()[1:] if x.strip()]


def main():
    records = {r["id"]: r for r in map(json.loads, (CAT / "cases.jsonl").read_text(encoding="utf-8").splitlines())}
    shows, wrong = {x[0]: x for x in rows("break-shows.tsv")}, 0
    for key, slug, _, word, *_ in rows("break-plan.tsv"):
        if slug == "-":
            continue
        r, (_, does, _, _, mark) = records[key], shows[key]
        changed = next(b["edits"] for b in r["build"] if b.get("by") == "field-edit")
        edits = "; ".join(f"{e['field']} of the {e['structure']} = {e['value']}" for e in changed) + MORE.get(key, "")
        text = f"{key} ({r['scenario']}): {edits}."
        on_disk = next((n for n in casebook.folders(CAT, key) if f"/cases/{n}" in (CAT / "designs" / f"{slug}.json").read_text(encoding="utf-8")), None)
        if any(w in e["structure"].lower() for e in changed for w in ("path ", "directory /")) and on_disk:
            text += f" Paths are those of the base in the record; here they lie under `/cases/{on_disk}`."
        text += " The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. "
        expect = json.loads((IMAGES / f"{slug}.manifest.json").read_text(encoding="utf-8")).get("expect") or {}
        result = next((c.get("result") for c in expect.get("cases", []) if c["id"] == key), None)
        if mark.startswith("choice") or result == "reads-as-valid" and word.startswith(("refuses", "error-on-access")):
            text += f"Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader {does}."
        elif mark.startswith("too-strict"):
            text += f"Linux takes it. A reader that is too strict {does}."
        else:
            text += f"A reader that does not check it {does}."
        if "judged" in mark:
            text += " Linux does not show this, so only the standard speaks for the right answer."
        elif "by luck" in mark:
            text += f" Linux is right only {mark[mark.index('by luck'):]}."
        elif "partly wrong" in mark:
            text += f" Linux is {mark[mark.index('partly wrong'):]}."
        text += f" {ALSO[key]}" if key in ALSO else ""
        path = IMAGES / f"{slug}.readme.md"
        old = path.read_text(encoding="utf-8")
        parts = old.split("\n\n")
        new = "\n\n".join(parts[:2 + (len(parts) > 2 and parts[2].startswith("**Refused**"))]).rstrip("\n") + f"\n\n{text}\n"
        if new != old:
            wrong += 1
            if "--check" not in sys.argv:
                path.write_text(new, encoding="utf-8", newline="\n")
    print(f"{wrong} readmes {'differ' if '--check' in sys.argv else 'written'}")
    return int(bool(wrong) and "--check" in sys.argv)


if __name__ == "__main__":
    sys.exit(main())
