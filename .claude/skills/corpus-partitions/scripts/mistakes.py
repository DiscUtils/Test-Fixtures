#!/usr/bin/env python3
"""Whether each image catches the mistakes that its cases are about: a reader that is wrong in that one way must give another answer.

Usage (WSL, from the repository root): mistakes.py [SLUG ...]     without a slug: every built image
The wrong readers are partread.py with switches; WRONG names them for each case or rule: `|` between readers, `,` between the switches of one. The right
reader's answer must be the design's `listing`. An answer is the numbers, starts and lengths, and the types, names, IDs and flags where the design has them.
Writes catalog/partitions/proof-kinds.tsv, from which expect.py takes whether a case is proved. Prints a line per case that is not proved, then a summary; exit 1 when there is one. Python 3.9+, standard library."""
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(REPO / "tools" / "corpus" / "common"), str(HERE)]
import fixturelib as fl  # noqa: E402
import partread  # noqa: E402
import readers  # noqa: E402

PROOFS = REPO / "catalog" / "partitions" / "proof-kinds.tsv"

# by case, without `PARTITIONS-`; an image's name (without `partitions-`) comes first, where an image of a case shows another of its mistakes
WRONG = {
    "VAL-APM-001": "little_endian|skip_entry_1,renumber",
    "VAL-APM-002": "drop_free,renumber",
    "val-apm-slots-unused": "zero_length_refused|zero_length_listed",
    "VAL-APM-003": "skip_entry_1",
    "VAL-APM-004": "by_start",
    "VAL-APM-005": "by_map_size|until_no_signature",
    "VAL-APM-006": "at_most_256|below_256",
    "VAL-APM-007": "always_512",
    "VAL-APM-009": "bound_by_record",
    "VAL-APM-010": "bytes_32|signed",
    "VAL-APM-011": "text_runs_on|trim_names",
    "VAL-APM-012": "data_area",
    "VAL-APM-013": "allocated_only",
    "VAL-GPT-001": "sector_512",
    "VAL-GPT-002": "ee_in_slot_1",
    "VAL-GPT-003": "ee_size_exact",
    "VAL-GPT-004": "crc_92_bytes",
    "VAL-GPT-005": "guid_big_endian",
    "VAL-GPT-006": "array_at_lba_2,no_array_crc",
    "VAL-GPT-007": "whole_sectors_crc",
    "VAL-GPT-008": "alternate_at_end",
    "DMG-GPT-009": "prefer_backup",
    "VAL-GPT-010": "guid_big_endian|crc_with_own_field",
    "VAL-GPT-011": "ee_without_boot",
    "VAL-GPT-012": "lba_32",
    "VAL-GPT-013": "one_sector_is_empty",
    "VAL-GPT-014": "stop_at_unused|by_start",
    "VAL-GPT-015": "used_by_lba",
    "VAL-GPT-016": "by_start",
    "VAL-GPT-017": "known_types",
    "VAL-GPT-018": "empty_is_no_table|empty_is_the_mbr",
    "VAL-GPT-019": "at_most_128|at_most_255|number_8_bits",
    "VAL-GPT-020": "all_reserved",
    "VAL-GPT-021": "entries_128",
    "VAL-GPT-022": "name_unbounded|name_35",
    "VAL-GPT-023": "name_whole_field",
    "VAL-GPT-024": "name_ascii",
    "VAL-GPT-025": "utf16_strict",
    "VAL-GPT-026": "attributes_32",
    "VAL-GPT-027": "trim_names",
    "VAL-MBR-001": "only_first_record",
    "VAL-MBR-002": "only_05",
    "VAL-MBR-003": "start_from_extended",
    "VAL-MBR-004": "link_from_record",
    "VAL-MBR-005": "empty_record_counts",
    "VAL-MBR-006": "stop_at_empty_record|empty_record_counts",
    "VAL-MBR-007": "forward_only|logical_by_start",
    "VAL-MBR-008": "after_the_primaries",
    "VAL-MBR-009": "few_logicals",
    "VAL-MBR-010": "lba_32",
    "VAL-MBR-011": "link_size_bounds",
    "VAL-MBR-012": "always_512",
    "VAL-MBR-013": "only_05",
    "VAL-MBR-014": "big_endian|boot_of_slot_1",
    "VAL-MBR-015": "stop_at_empty_slot|by_start",
    "VAL-MBR-016": "by_start",
    "VAL-MBR-017": "use_chs",
    "VAL-MBR-018": "id_big_endian",
    "VAL-MBR-019": "known_types",
    "VAL-MBR-020": "start_0_is_unused",
    "VAL-MBR-021": "empty_is_no_table",
    "VAL-MBR-022": "end_32",
    "VAL-MBR-023": "always_512",
    "VAL-MBR-025": "signed",
    "VAL-MBR-026": "end_is_outside|end_is_an_error",
    "VAL-MBR-027": "no_logical_boot",
    "VAL-GPT-028": "one_ee_alone|real_is_mbr",
    "VAL-GPT-029": "ee_is_no_mbr|gives_the_gpt",
    "VAL-GPT-030": "one_ee|last_ee_from_1|real_is_mbr",
    "DMG-APM-015": "count_of_each_entry",
    "GRD-APM-016": "loop_by_count",
    "GRD-APM-017": "use_block_size",
    "GRD-APM-018": "clip_end",
    "VAL-GPT-031": "gives_the_gpt",
    "GRD-GPT-032": "size_unbounded",
    "DMG-GPT-033": "primary_only",
    "DMG-GPT-034": "primary_only|array_before_backup|array_at_lba_2",
    "CHK-GPT-035": "no_header_crc",
    "CHK-GPT-036": "no_array_crc|primary_only",
    "DMG-GPT-038": "backup_required",
    "DMG-GPT-039": "mbr_fallback",
    "DMG-GPT-042": "drop_past_end|clip_end",
    "GRD-MBR-028": "no_loop_check",
    "GRD-MBR-029": "bad_link_drops_all",
    "GRD-MBR-031": "drop_extended_past_end",
    "CHK-MBR-032": "no_signature",
    "GRD-MBR-033": "clip_end",
    "DMG-MBR-034": "drop_past_end",
    "CHK-MBR-037": "no_disk_test",
    "VAL-MBR-038": "zero_type_overlap",
    "VAL-MBR-039": "drop_overlap",
    "VAL-MBR-040": "by_position",
    "VAL-MBR-041": "two_entries",
    "VAL-MBR-042": "all_links,no_loop_check|last_link",
    "VAL-MBR-043": "no_ebr_signature",
}


def answer(t):      # the disk's ID counts: some mistakes are about it
    if t.refused:
        return "error: " + t.refused
    return {"disk": t.id, **{n: tuple(p.get(k) for k in ("start", "size", "type", "name", "id", "flags")) for n, p in t.parts.items()}}


def rights(design):
    """The right lists of a design: a second one where a partition may be missing (`also_right`, or a record of type 0x00, which a reader may ignore:
    uefi-spec 5.2.1). Empty where a table is to be refused."""
    lists = [design[k] for k in ("listing", "also_right") if k in design]
    typed = {p: x for p, x in design["listing"].items() if x.get("type") != "0x0"}
    if typed != design["listing"]:
        lists.append(typed)
    return [w for w in (wanted({**design, "listing": x}) for x in lists) if w is not None]


def wanted(design):
    s = design["configuration"].get("sector_size", 512)
    if not design["listing"] and (design.get("refuses") or readers.is_broken(design["slug"])):
        return None                         # no table: any refusal is right
    return {"disk": design.get("disk_id"), **{int(p[1:]): (x["start"] // s, x["length"] // s if x.get("length") else None, x.get("type"), x.get("partitions:name"), x.get("partitions:id"), x.get("partitions:flags"))
            for p, x in design["listing"].items()}}


def same(got, want):
    """Whether an answer is this one, in what the design says: None there is not compared (rules.md section 7)."""
    return not isinstance(got, str) and got.keys() == want.keys() and got["disk"] == want["disk"] and \
        all(w is None or w == r for n in want if n != "disk" for w, r in zip(want[n], got[n]))


def kind(design, got):
    """The proof kind of a caught mistake (expect.py, KIND) and what it shows."""
    if not isinstance(got, str):
        n = len(got) - 1
        return "other data", f"another list: {n} partition{'s' * (n != 1)}" + ("" if design["listing"] else ", of a table that is to be refused")
    if got.startswith(("error: hang", "error: crash")):
        return "does not end", got
    return ("choice", f"refuses, as a strict reader may: {got}") if readers.is_strict(design["slug"]) and design["listing"] else ("too strict", got)


def main():
    slugs, bad, proved = sys.argv[1:] or sorted(p.name[:-len(".build.json")] for p in (REPO / "images" / "partitions").glob("*.build.json")), 0, 0
    rows = {}
    for line in PROOFS.read_text(encoding="utf-8").splitlines()[1:] if PROOFS.is_file() else ():      # the other images' rows stay
        if line.split("\t")[0] not in slugs:
            rows.setdefault(line.split("\t")[0], []).append(line)
    for slug in slugs:
        design = json.loads((REPO / "catalog" / "partitions" / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(prefix="mistakes-", dir="/root") as work:
            img = str(fl.unpack_image(fl.image_dir("partitions") / f"{slug}-img0.vhdx", Path(work) / "disk.img"))
            sector, table = design["configuration"].get("sector_size", 512), design["table"]
            right = answer(partread.read(img, sector, (), table))
            want = wanted(design)
            if want is None:
                if not isinstance(right, str) or right.startswith(("error: hang", "error: crash")):
                    bad += 1
                    print(f"{slug}: the right reader gives {right}, the design no table")
            elif not any(same(right, w) for w in rights(design)):
                bad += 1
                print(f"{slug}: the right reader gives {right}, the design {wanted(design)}")
            build = json.loads((REPO / "images" / "partitions" / f"{slug}.build.json").read_text(encoding="utf-8"))
            for case in [*design["shows"], *build.get("cases_added", [])]:
                readers = WRONG.get(slug.replace("partitions-", "", 1)) or WRONG.get(case.replace("PARTITIONS-", ""))
                if not readers:
                    bad += 1
                    print(f"{slug}: {case}: no wrong reader")
                    continue
                for switches in readers.split("|"):
                    sw = switches.split(",")
                    got = answer(partread.read(img, 512 if "sector_512" in sw else sector, sw, None if "sector_512" in sw else table))
                    if any(same(got, w) for w in rights(design)) if want else isinstance(got, str):
                        bad += 1
                        print(f"{slug}: {case}: a reader with {switches} gives the right answer")
                    else:
                        proved += 1
                        rows.setdefault(slug, []).append("\t".join((slug, case, switches, *kind(design, got))))
    PROOFS.write_text("image\tcase\tmistake\tkind\tshows\n" + "".join(f"{x}\n" for s in sorted(rows) for x in rows[s]), encoding="utf-8", newline="\n")
    print(f"mistakes: {len(slugs)} image(s), {proved} wrong reader(s) caught, {bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
