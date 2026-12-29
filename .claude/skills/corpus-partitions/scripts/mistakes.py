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

# by case or rule; a design's name (without `partitions-`) comes first, where an image of a case shows another of its mistakes
WRONG = {
    "APM-001": "little_endian|skip_entry_1,renumber",
    "APM-002": "drop_free,renumber",
    "apm-slots-unused": "zero_length_refused|zero_length_listed",
    "APM-003": "skip_entry_1",
    "APM-004": "by_start",
    "APM-005": "by_map_size|until_no_signature",
    "APM-006": "at_most_256|below_256",
    "APM-007": "always_512",
    "APM-008": "recorded_block_size|packed_all_512",
    "APM-009": "bound_by_record",
    "APM-010": "bytes_32|signed",
    "APM-011": "text_runs_on|trim_names",
    "APM-013": "data_area",
    "APM-014": "allocated_only",
    "APM-015": "status_low_byte",
    "GPT-001": "sector_512",
    "GPT-002": "ee_in_slot_1",
    "GPT-003": "ee_size_exact",
    "GPT-005": "crc_92_bytes",
    "GPT-006": "guid_big_endian",
    "GPT-007": "array_at_lba_2,no_array_crc",
    "GPT-008": "whole_sectors_crc",
    "GPT-009": "alternate_at_end",
    "GPT-011": "prefer_backup",
    "GPT-012": "guid_big_endian|crc_with_own_field",
    "GPT-016": "ee_without_boot",
    "GPT-019": "lba_32",
    "GPT-020": "one_sector_is_empty",
    "GPT-022": "stop_at_unused|by_start",
    "GPT-023": "used_by_lba",
    "GPT-024": "by_start",
    "GPT-025": "known_types",
    "GPT-026": "empty_is_no_table|empty_is_the_mbr",
    "GPT-027": "at_most_128|at_most_255|number_8_bits",
    "GPT-028": "all_reserved",
    "GPT-029": "entries_128",
    "GPT-030": "name_unbounded|name_35",
    "GPT-031": "name_whole_field",
    "GPT-032": "name_ascii",
    "GPT-033": "utf16_strict",
    "GPT-034": "attributes_32",
    "GPT-035": "hide_bit_1",
    "GPT-042": "trim_names",
    "MBR-001": "only_first_record",
    "MBR-002": "only_05",
    "MBR-003": "only_05",
    "MBR-004": "start_from_extended",
    "MBR-005": "link_from_record",
    "MBR-006": "empty_record_counts",
    "MBR-007": "stop_at_empty_record|empty_record_counts",
    "MBR-009": "forward_only|logical_by_start",
    "MBR-010": "after_the_primaries",
    "MBR-011": "few_logicals",
    "MBR-012": "lba_32",
    "MBR-024": "link_size_bounds",
    "MBR-025": "always_512",
    "MBR-029": "only_05",
    "MBR-030": "big_endian|boot_of_slot_1",
    "MBR-031": "stop_at_empty_slot|by_start",
    "MBR-032": "by_start",
    "MBR-033": "use_chs",
    "MBR-034": "id_big_endian",
    "MBR-035": "known_types",
    "MBR-037": "start_0_is_unused",
    "MBR-038": "empty_is_no_table",
    "MBR-039": "end_32",
    "MBR-040": "always_512",
    "MBR-041": "boot_00_or_80",
    "MBR-044": "signed",
    "MBR-047": "end_is_outside|end_is_an_error",
    "MBR-048": "no_logical_boot",
    "MIXED-001": "one_ee_alone|real_is_mbr",
    "MIXED-002": "ee_is_no_mbr|gives_the_gpt",
    "MIXED-003": "one_ee|last_ee_from_1|real_is_mbr",
    "INV-APM-001": "stop_at_bad|skip_bad,renumber",
    "INV-APM-002": "count_of_each_entry",
    "INV-APM-003": "loop_by_count",
    "INV-APM-004": "use_block_size",
    "INV-APM-005": "clip_end|drop_past_end",
    "INV-APM-011": "drop_overlap",
    "INV-GPT-001": "mbr_without_ee",
    "INV-GPT-002": "size_unbounded",
    "INV-GPT-003": "primary_only",
    "gpt-inv-gpt-003-b1": "primary_only|array_before_backup|array_at_lba_2",
    "INV-GPT-004": "no_header_crc",
    "INV-GPT-005": "any_my_lba",
    "INV-GPT-006": "no_array_crc|primary_only",
    "INV-GPT-007": "read_error_is_fatal",
    "INV-GPT-009": "backup_required|backup_first",
    "INV-GPT-018": "backup_required",
    "INV-GPT-019": "mbr_fallback",
    "INV-GPT-021": "any_entry_size",
    "INV-GPT-022": "drop_bad",
    "INV-GPT-023": "drop_past_end|clip_end",
    "INV-GPT-025": "drop_overlap",
    "INV-GPT-027": "product_32",
    "INV-MBR-001": "no_loop_check",
    "INV-MBR-002": "bad_link_drops_all",
    "INV-MBR-003": "clip_end|drop_past_end",
    "INV-MBR-004": "drop_start_0",
    "INV-MBR-005": "no_ebr_signature",
    "INV-MBR-007": "all_links,no_loop_check|last_link",
    "INV-MBR-008": "first_extended_only",
    "INV-MBR-009": "extended_at_0",
    "INV-MBR-010": "drop_extended_past_end",
    "INV-MBR-011": "two_entries",
    "INV-MBR-013": "by_position",
    "INV-MBR-014": "no_signature",
    "INV-MBR-015": "clip_end|drop_past_end",
    "INV-MBR-016": "drop_overlap",
}


def answer(t):      # the disk's ID counts: some mistakes are about it
    if t.refused:
        return "error: " + t.refused
    return {"disk": t.id, **{n: tuple(p.get(k) for k in ("start", "size", "type", "name", "id", "flags")) for n, p in t.parts.items()}}


def rights(design):
    """The right lists of a design: a second one where a partition may be missing (`also_right`). Empty where a table is to be refused."""
    return [w for w in (wanted({**design, "listing": design[k]}) for k in ("listing", "also_right") if k in design) if w is not None]


def wanted(design):
    s = design["configuration"].get("sector_size", 512)
    if not design["listing"] and "-inv-" in design["slug"]:
        return None                         # a broken rule that leaves no table: any refusal is right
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
            elif not same(right, want):
                bad += 1
                print(f"{slug}: the right reader gives {right}, the design {wanted(design)}")
            for case in design["shows"]:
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
