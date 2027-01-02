#!/usr/bin/env python3
"""Whether each image catches the mistakes that its cases are about: a reader that is wrong in that one way must give another answer than the accepted ones.

Usage: mistakes.py [SLUG ...]     without a slug: every image of the two sets; the finished files are taken from the image store
The wrong readers are diskread.py with switches; WRONG names them for each case, or for an image of it: `|` between readers, `,` between the switches of one. The right answer is
the view and the case's answer in expect.tsv (`lenient`, `may_refuse`). Writes proof-kinds.tsv of both catalogs, from which expect.py takes whether a case is proved. Prints a
line per case that is not proved, then a summary; exit 1 when there is one."""
import hashlib, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent; REPO = HERE.parents[3]; sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "common")]
import diskread, pages, seekzstd  # noqa: E402
import fixturelib as fl  # noqa: E402
M = 1 << 20
WRONG = {
    "VHD-CHK-FOOTER-001": "no_cookie", "VHD-CHK-FOOTER-006": "any_type", "VHD-CHK-FOOTER-007": "no_checksum", "VHD-CHK-HEADER-001": "no_version", "VHD-CHK-HEADER-002": "no_checksum",
    "VHD-CHK-PARENT-009": "unknown_refused|unknown_is_path,no_id_check", "VHD-DMG-BAT-022": "copy_only,minus_footer", "VHD-DMG-BAT-024": "no_lower_bound", "VHD-DMG-BAT-028": "short_is_zeros",
    "VHD-DMG-BAT-029": "lost_is_unused", "VHD-DMG-BITMAP-009": "batmap_checksum", "VHD-DMG-FOOTER-008": "end_only", "VHD-DMG-FOOTER-009": "copy_only", "VHD-DMG-FOOTER-010": "copy_first",
    "VHD-DMG-FOOTER-018": "no_length_check", "VHD-DMG-PARENT-019": "in_order,no_id_check", "VHD-DMG-SPLIT-002": "skip_missing|zero_missing", "VHD-GRD-BAT-023": "bound_32,short_is_zeros", "VHD-GRD-PARENT-015": "no_loop_check",
    "VHD-VAL-BAT-001": "entry_is_byte|little_endian|entry_is_data", "VHD-VAL-BAT-002": "unused_is_number", "VHD-VAL-BAT-003": "zero_for_parent", "VHD-VAL-BAT-004": "packed", "VHD-VAL-BAT-005": "table_at_1536",
    "VHD-VAL-BAT-006": "entry_32", "VHD-VAL-BAT-008": "exact_count", "VHD-VAL-BAT-009": "blocks_down", "VHD-VAL-BAT-015": "block_2m|bitmap_128", "VHD-VAL-BAT-025": "child_block_in_parent",
    "VHD-VAL-BITMAP-001": "child_whole", "VHD-VAL-BITMAP-002": "low_bit_first", "VHD-VAL-BITMAP-006": "padded_count", "VHD-VAL-FOOTER-014": "copy_first", "VHD-VAL-FOOTER-015": "vhdx_first", "VHD-VAL-FOOTER-019": "raw_without_cookie",
    "VHD-VAL-PARENT-001": "absolute_only", "VHD-VAL-PARENT-002": "relative_only|file_name_only|joins_full_path", "VHD-VAL-PARENT-003": "file_name_only", "VHD-VAL-PARENT-005": "locator_big_endian,no_name|locator_big_endian,name_little_endian", "VHD-VAL-PARENT-007": "space_in_sectors",
    "VHD-VAL-PARENT-008": "first_locator", "VHD-VAL-PARENT-010": "stop_at_empty", "VHD-VAL-PARENT-014": "one_level", "VHD-VAL-PARENT-016": "needs_dynamic", "VHD-VAL-PARENT-025": "keep_zero,no_name",
    "VHD-VAL-SIZE-001": "size_from_chs", "VHD-VAL-SIZE-004": "original_size", "VHD-VAL-SIZE-009": "size_32|offset_32", "VHD-VAL-SPLIT-001": "first_piece,copy_first|first_piece,copy_first,short_is_zeros",
    "VHDX-CHK-BAT-020": "reserved_is_zero", "VHDX-CHK-HEADER-004": "no_header_crc", "VHDX-CHK-HEADER-005": "no_version", "VHDX-CHK-IDENT-003": "no_signature", "VHDX-CHK-LOG-028": "no_log_version", "VHDX-CHK-LOG-038": "no_log_crc|no_sequence_is_empty",
    "VHDX-CHK-LOG-039": "any_descriptor|no_sequence_is_empty", "VHDX-CHK-METADATA-006": "unknown_item_taken", "VHDX-CHK-PARENT-001": "any_locator_type", "VHDX-CHK-REGION-003": "no_region_crc", "VHDX-CHK-REGION-008": "unknown_region_taken",
    "VHDX-DMG-BAT-017": "short_is_zeros", "VHDX-DMG-BAT-021": "bitmap_unchecked", "VHDX-DMG-HEADER-003": "both_headers", "VHDX-DMG-IDENT-005": "short_read_crashes", "VHDX-DMG-LOG-024": "no_flushed_check",
    "VHDX-DMG-METADATA-015": "no_value_check", "VHDX-DMG-METADATA-024": "no_metadata_signature", "VHDX-DMG-PARENT-006": "no_linkage_check", "VHDX-DMG-REGION-001": "first_table", "VHDX-DMG-REGION-012": "lost_is_unused",
    "VHDX-VAL-BAT-002": "known_states", "VHDX-VAL-BAT-004": "absent_is_zero", "VHDX-VAL-BAT-005": "zero_to_parent", "VHDX-VAL-BAT-006": "bitmap_for_whole", "VHDX-VAL-BAT-007": "partial_is_whole", "VHDX-VAL-BAT-008": "entry_n",
    "VHDX-VAL-BAT-009": "ratio_512", "VHDX-VAL-BAT-010": "bitmap_behind_last", "VHDX-VAL-BAT-012": "blocks_down", "VHDX-VAL-BAT-013": "packed", "VHDX-VAL-BAT-015": "offset_32", "VHDX-VAL-BAT-026": "bitmap_for_every_chunk",
    "VHDX-VAL-BAT-030": "check_every_entry", "VHDX-VAL-BAT-031": "bitmap_in_dynamic", "VHDX-VAL-BITMAP-001": "high_bit_first", "VHDX-VAL-BITMAP-002": "first_block_bits", "VHDX-VAL-BITMAP-003": "bit_per_512", "VHDX-VAL-BITMAP-004": "few_runs",
    "VHDX-VAL-HEADER-001": "signed_sequence|sequence_32", "VHDX-VAL-HEADER-002": "needs_larger", "VHDX-VAL-HEADER-006": "last_header|older_header", "vhdx-val-header-second-current": "first_header|older_header",
    "VHDX-VAL-IDENT-006": "vhd_footer_first", "VHDX-VAL-LOG-001": "ignore_log", "VHDX-VAL-LOG-002": "newest_entry|newest_first", "VHDX-VAL-LOG-003": "ignore_tail", "VHDX-VAL-LOG-005": "first_sequence",
    "VHDX-VAL-LOG-007": "linear_entry,no_sequence_is_empty", "VHDX-VAL-LOG-009": "no_log_crc|drop_torn_sequence", "VHDX-VAL-LOG-011": "replay_anything", "VHDX-VAL-LOG-012": "no_guid_compare", "VHDX-VAL-LOG-014": "sector_as_stored",
    "VHDX-VAL-LOG-016": "data_per_descriptor", "VHDX-VAL-LOG-017": "one_descriptor_sector", "VHDX-VAL-LOG-018": "empty_entry_ends", "VHDX-VAL-LOG-020": "metadata_before_log", "VHDX-VAL-LOG-021": "child_log_only",
    "VHDX-VAL-LOG-022": "no_growth", "VHDX-VAL-LOG-026": "log_at_1m,no_sequence_is_empty", "VHDX-VAL-LOG-027": "log_version_always", "VHDX-VAL-LOG-035": "any_sequence", "VHDX-VAL-LOG-045": "flushed_of_each,no_sequence_is_empty",
    "VHDX-VAL-METADATA-003": "items_by_place", "VHDX-VAL-METADATA-007": "unknown_item_refused", "VHDX-VAL-METADATA-008": "guid_alone", "VHDX-VAL-METADATA-012": "offset_minimum", "VHDX-VAL-METADATA-013": "block_32m",
    "VHDX-VAL-METADATA-020": "size_32", "VHDX-VAL-METADATA-021": "sector_512", "VHDX-VAL-METADATA-023": "physical_is_logical", "VHDX-VAL-METADATA-025": "scan_to_empty", "VHDX-VAL-METADATA-029": "every_item", "VHDX-VAL-METADATA-030": "exact_flags",
    "VHDX-VAL-PARENT-004": "strings_in_turn", "VHDX-VAL-PARENT-005": "narrow_names|length_in_characters", "VHDX-VAL-PARENT-008": "file_write_guid", "VHDX-VAL-PARENT-009": "file_name_only|file_name_only,no_linkage_check", "VHDX-VAL-PARENT-010": "relative_only|file_name_only|joins_full_path", "VHDX-VAL-PARENT-012": "one_level",
    "VHDX-VAL-PARENT-014": "child_block_in_parent", "VHDX-VAL-PARENT-015": "size_from_parent", "VHDX-VAL-PARENT-017": "locator_means_parent", "VHDX-VAL-PARENT-018": "last_key", "VHDX-VAL-PARENT-019": "linkage_as_text", "VHDX-VAL-PARENT-020": "undefined_to_parent",
    "VHDX-VAL-REGION-007": "unknown_region_refused", "VHDX-VAL-REGION-009": "needs_required", "VHDX-VAL-REGION-010": "regions_by_place|fixed_regions"}


def load(path):
    """a stored file as a pages.Image"""
    i = pages.Image(seekzstd.total(path)); at = 0
    for b in seekzstd.content(path):
        if b.count(0) != len(b):
            for o in range(0, len(b), pages.PAGE):
                s = b[o:o + pages.PAGE]
                if s.count(0) != len(s): i.pages[(at + o) // pages.PAGE] = bytearray(s.ljust(pages.PAGE, b"\0"))
        at += len(b)
    return i


def differs(files, place, switches, view):
    """(kind, what the reader shows) against the listing: ("right", ""), ("refused", why), ("ends", crash or loop), ("other", the first difference)"""
    try:
        d = diskread.open_disk(files, place, switches)
        if len(view) == 1 and "bytes" not in view[0]["disk"]: return "other", f"opens a disk of {d.size} bytes"
        head = view[0]["disk"]
        if (d.size, d.sector) != (head["bytes"], head["sector_size"]): return "other", f"a disk of {d.size} bytes with {d.sector}-byte sectors"
        for l in view[1:]:
            at, n = l["range"]; parts = d.read(at, n); kinds = {k for k, *_ in parts}
            if "errors" in l: good = kinds == {"error"}
            elif "error" in kinds: good = False
            elif "zeros" in l: good = all(k == "zero" or b.count(0) == len(b) for k, b in parts)
            else: h = hashlib.sha256(); [h.update(bytes(b) if k == "zero" else b) for k, b in parts]; good = h.hexdigest() == l["sha256"]
            if not good: return "other", f"{at}+{n}: " + ("no error" if "errors" in l else "an error" if "error" in kinds else "other data")
        return "right", ""
    except diskread.Refused as e: return "refused", str(e)
    except diskread.Endless as e: return "ends", f"a loop: {e}"
    except (RecursionError, ArithmeticError, LookupError, ValueError, __import__("struct").error) as e: return "ends", f"a crash: {type(e).__name__}: {e}"


def one(slug):
    cat = slug.split("-")[0]; folder = REPO / "images" / cat; m = json.loads((folder / f"{slug}.manifest.json").read_text(encoding="utf-8")); store = fl.image_dir(cat); rows, bad = [], []
    files = {i["place"]: load(store / (i["file"] + ".zst")) for i in m["images"]}; place = m["images"][0]["place"]; view = [json.loads(l) for l in open(folder / f"{slug}.view.jsonl", encoding="utf-8")]
    if full := m["images"][0].get("full_path"): files[full["placeholder"].replace("\\", "/")] = files[full["names"]]      # the lookup intercepted
    said = {}
    for l in (REPO / "catalog" / cat / "expect.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        f, c, k, v = l.split("\t")[:4]
        if f == slug: said.setdefault(c, {})[k] = v
    kind, text = differs(files, place, (), view); listed = "bytes" in view[0]["disk"]
    for c in json.loads((folder / f"{slug}.tally.json").read_text(encoding="utf-8"))["cases"]:
        x = said.get(c, {}); right = {"right"} if listed else set()
        if not listed or "lenient" in x or "may_refuse" in x: right.add("refused")
        if kind not in right: bad.append(f"{slug}: {c}: the right reader: {kind} {text}")
        if "may_refuse" in x and kind != "right": bad.append(f"{slug}: {c}: the right reader only refuses: {text}")
        if slug not in WRONG and c not in WRONG: bad.append(f"{slug}: {c}: no wrong reader")
        for w in (WRONG.get(slug) or WRONG.get(c, "")).split("|"):
            if not w: continue
            k, t = differs(files, place, w.split(","), view)
            if k in right: bad.append(f"{slug}: {c}: a reader with {w} passes: {k} {t}")
            else: rows.append("\t".join((slug, c, w, {"other": "other data", "refused": "too strict", "ends": "does not end"}[k], t)))
    return slug, rows, bad


if __name__ == "__main__":
    slugs = sys.argv[1:] or sorted(p.name[:-14] for c in ("vhd", "vhdx") for p in (REPO / "images" / c).glob("*.manifest.json")); caught = bad = 0; new = {}
    with ProcessPoolExecutor() as pool:
        for slug, rows, lines in pool.map(one, slugs): new[slug] = rows; caught += len(rows); bad += len(lines); [print(l) for l in lines]
    for cat in ("vhd", "vhdx"):
        path = REPO / "catalog" / cat / "proof-kinds.tsv"; there = {p.name[:-14] for p in (REPO / "images" / cat).glob("*.manifest.json")}
        old = [l for l in path.read_text(encoding="utf-8").splitlines()[1:] if l.split("\t")[0] not in new and l.split("\t")[0] in there] if path.is_file() else []
        path.write_text("image\tcase\tmistake\tkind\tshows\n" + "".join(l + "\n" for l in sorted(old + [r for s in new if s.split("-")[0] == cat for r in new[s]])), encoding="utf-8", newline="\n")
    print(f"mistakes: {len(slugs)} image(s), {caught} wrong reader(s) caught, {bad} problem(s)"); sys.exit(1 if bad else 0)
