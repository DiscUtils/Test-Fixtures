#!/usr/bin/env python3
"""The paragraph of each broken form's readme, below the generated facts, from the rule's record (the edits), catalog/udf/break-shows.tsv (what a
reader shows, and what the mark says of it) and break-plan.tsv. The generated paragraphs (**Facts**, **Refused**) stay as they are.

    python break-readmes.py [--check]     from the root of the repo; --check writes nothing and exits 1 when a readme differs"""
import json
import sys
from pathlib import Path

CAT, IMAGES = Path("catalog/udf"), Path("images/udf")
ALSO = {"UDF-INV-SPEC-002-b0": "Linux also fails to open `ab`, `abc` and `abcd`, which lie behind the broken entry; a reader that opens them is right.",
        "UDF-INV-VAT-004-b1": "A table stands five blocks before the end; a lenient reader searches back to it, as NetBSD and udfinfo do, and shows the volume with `/file`. Wrong is the older folder of the partition below.",
        "UDF-INV-ICB-013-b0": "A valid file entry of another file lies at that block number, behind the partition's end.",
        "UDF-INV-FE-007-b0": "A second file, `f2`, has a lengthExtendedAttr of 0xFFFFFFF0, longer than the block by itself, which a 32-bit sum of the lengths hides.",
        "UDF-INV-FID-002-b0": "On this disk the whole long entry is written, into the folder's second block, with a right CRC and checksum, and the other names follow it.",
        "UDF-INV-AD-003-b0": "A second file, `b`, has a loop of two allocation extent descriptors that each bring one extent; it reads whole."}
MORE = {"UDF-INV-PMAP-054-b0": "; length of the image file = cut to 3800 blocks of 2048 bytes (7782400 bytes), as the last step"}      # an edit that the record has no field for


def rows(name):
    return [x.split("\t") for x in (CAT / name).read_text(encoding="utf-8").splitlines()[1:] if x.strip()]


def main():
    rule = {r["id"]: r for r in map(json.loads, (CAT / "invariants.jsonl").read_text(encoding="utf-8").splitlines())}
    shows, wrong = {f"UDF-INV-{x[0]}": x for x in rows("break-shows.tsv")}, 0
    for key, slug, _, word, *_ in rows("break-plan.tsv"):
        if slug == "-":
            continue
        rid, _, n = key.rpartition("-b")
        r, (_, does, _, _, mark) = rule[rid], shows[key]
        b = r["break"][int(n)] if isinstance(r["break"], list) else r["break"]
        edits = "; ".join(f"{e['field']} of the {e['structure']} = {e['value']}" for e in b["edits"]) + MORE.get(key, "")
        text = f"Break of {rid} ({r['rule']}): {edits}."
        if any(w in e["structure"].lower() for e in b["edits"] for w in ("path ", "directory /")) and f"/cases/{rid}" in (CAT / "designs" / f"{slug}.json").read_text(encoding="utf-8"):
            text += f" Paths are those of the base in the record; here they lie under `/cases/{rid}`."
        text += " The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. "
        expect = json.loads((IMAGES / f"{slug}.manifest.json").read_text(encoding="utf-8")).get("expect") or {}
        result = next((c.get("result") for c in expect.get("cases", []) if c["id"] == rid), None)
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
