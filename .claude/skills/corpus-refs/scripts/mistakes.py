#!/usr/bin/env python3
"""Whether each image catches the mistakes that its cases are about: a reader that is wrong in that one way must give another answer than the accepted one.

  mistakes.py [SLUG...]      without a slug: every built image; in WSL as root, where host.sh stage keeps the raw volumes

The wrong readers are filereader.py with switches, WRONG names them per case: `|` between readers, `,` between the switches of one. The same reader without a switch has to be
right first, or the image proves nothing. The right answer of a valid image is what the job wrote (jobmodel.py, confirm.py); of a broken one, what Windows showed: refused, or the
objects that it could not read; a wrong reader that gives the lenient answer of expect.tsv is a `choice` and no proof. Writes catalog/refs/proof-kinds.tsv. Prints a line per case that is not proved; exit 1 when a right reader is wrong.
"""
import json, struct, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent; REPO = HERE.parents[3]; sys.path.insert(0, str(HERE))
import confirm, filereader
RAW, OUT = Path("/root/refs-raw"), REPO / "catalog/refs/proof-kinds.tsv"
LOG = "a wrong reader for it would have to replay the log, which ours does not do"
WRONG = {
    "CHK-BOOT-005": "by_mark", "CHK-BOOT-006": "any_version", "CHK-BOOT-007": "no_sum", "CHK-CHECKSUM-004": "no_data_check|zero_bad_data", "CHK-CHECKSUM-005": "no_page_check|drop_bad_page", "CHK-CHECKSUM-006": "crc_only|drop_bad_page", "CHK-COMPRESS-006": "any_format",
    "DMG-BOOT-004": "no_sum,by_mark,any_version", "DMG-BOOT-008": "short_is_zeros", "DMG-CHECKPOINT-001": "first_super", "DMG-CHECKPOINT-002": "both_checkpoints|torn_used", "DMG-COMPRESS-007": "keep_partial", "DMG-CONTAINER-002": "first_containers",
    "DMG-DATA-008": "skip_lost", "DMG-DIR-003": "skip_lost", "DMG-TREE-004": "first_objects", "GRD-NAME-010": "joined",
    "VAL-BOOT-001": "fixed_cluster", "VAL-BOOT-002": "sector_512", "VAL-BOOT-003": "boot_container", "VAL-CHECKSUM-001": "row_160", "VAL-CHECKSUM-002": "run_24", "VAL-CHECKSUM-003": "digest_4",
    "VAL-COMPRESS-001": "virtual_is_real", "VAL-COMPRESS-002": "lz4_only", "VAL-COMPRESS-003": "unit_is_cluster", "VAL-COMPRESS-004": "unpack_all", "VAL-COMPRESS-005": "place_in_container", "VAL-CONTAINER-001": "first_containers_page",
    "VAL-DATA-001": "small_is_inline", "VAL-DATA-002": "first_run", "VAL-DATA-003": "rows_in_record", "VAL-DATA-004": "runs_joined", "VAL-DATA-005": "size_from_runs", "VAL-DATA-006": "unwritten_read", "VAL-DATA-007": "offset_32|sizes_32",
    "VAL-DIR-001": "every_row", "VAL-DIR-002": "short_is_folder", "VAL-INFO-001": "times_swapped|times_seconds", "VAL-INFO-002": "unix_unsigned", "VAL-INFO-003": "unix_ns_64", "VAL-INFO-004": "first_ea|ea_unaligned", "VAL-INFO-005": "first_ea_row",
    "VAL-INFO-006": "parent_security", "VAL-INFO-007": "number_alone", "VAL-LINK-001": "record_in_row", "VAL-LINK-002": "listing_folder", "VAL-LINK-003": "size_from_row", "VAL-LINK-004": "no_reparse", "VAL-LINK-005": "join_target", "VAL-LINK-006": "link_in_row",
    "VAL-LINK-007": "symlink_layout", "VAL-LINK-008": "refuse_tags", "VAL-LINK-009": "only_84|only_72", "VAL-LINK-010": "folder_and_number", "VAL-LOG-001": "", "VAL-LOG-006": "", "VAL-LOG-011": "",
    "VAL-NAME-001": "exact_case|fold_ascii", "VAL-NAME-002": "language_fold", "VAL-NAME-003": "plain_order|lower_order", "VAL-NAME-004": "fold_always", "VAL-NAME-005": "unit_by_unit", "VAL-NAME-006": "replace_half", "VAL-NAME-007": "bytes_255",
    "VAL-NAME-008": "trim", "VAL-NAME-009": "label_in_boot", "VAL-OLDV1-001": "only_3x", "VAL-OLDV1-002": "valid_ignored", "VAL-OLDV1-003": "first_piece", "VAL-OLDV1-004": "older_checkpoint", "VAL-OLDV3-001": "later_types",
    "VAL-OLDV3-002": "late_layout", "VAL-OLDV3-003": "form_by_version", "VAL-STREAM-001": "no_streams", "VAL-STREAM-002": "reference_is_content", "VAL-STREAM-003": "first_rows", "VAL-STREAM-004": "files_only", "VAL-STREAM-005": "own_runs",
    "VAL-STREAM-006": "from_newest", "VAL-STREAM-007": "snapshot_file_length", "VAL-STREAM-008": "snapshot_is_stream", "VAL-STREAM-009": "cover_ignored", "VAL-STREAM-010": "first_piece", "VAL-STREAM-011": "last_table",
    "VAL-TREE-001": "one_level|inner_is_leaf", "VAL-TREE-002": "smallest_key|empty_is_smallest", "VAL-TREE-003": "row_area", "VAL-TREE-005": "demand_owner",
    "VAL-CHECKSUM-010": "always_enforced", "VAL-CHECKSUM-007": "check_unwritten", "VAL-CHECKSUM-008": "exact_digests", "VAL-CHECKSUM-009": "inline_flags_zero", "VAL-COMPRESS-008": "first_range", "VAL-COMPRESS-009": "only_main_packed",
    "VAL-DATA-009": "hole_read", "VAL-DATA-010": "stored_order", "VAL-INFO-008": "first_security_row", "VAL-INFO-009": "zero_tail", "VAL-INFO-010": "no_list_is_empty", "VAL-LINK-011": "link_from_row", "VAL-LINK-012": "split_needs_runs",
    "VAL-LINK-013": "named_homes", "VAL-LINK-014": "first_reparse_row", "VAL-OLDV1-005": "demand_owner", "VAL-OLDV1-006": "folder_and_number", "VAL-OLDV1-007": "stream_all_written", "VAL-OLDV1-008": "v1_sector_512",
    "VAL-STREAM-012": "older_map", "VAL-STREAM-013": "streams_in_row", "VAL-STREAM-014": "streams_by_length", "VAL-STREAM-015": "stream_unwritten_read|stream_runs_joined",
    "VAL-TREE-006": "count_is_limit|count_demanded", "VAL-TREE-007": "one_path", "VAL-TREE-008": "known_separators", "VAL-TREE-009": "stop_at_empty"}
WHY = {"VAL-LOG-002": LOG, "VAL-LOG-003": LOG, "VAL-LOG-004": LOG, "VAL-LOG-005": LOG, "VAL-LOG-007": LOG, "VAL-LOG-008": LOG, "VAL-LOG-010": LOG, "DMG-LOG-009": LOG, **{f"VAL-LOG-{n:03}": LOG for n in range(12, 19)}}
BEFORE_LOG = {"VAL-LOG-001", "VAL-LOG-006", "VAL-LOG-011"}      # our reader never looks at the log, which is their mistake
LENIENT = {l.split("\t")[1] for l in (REPO / "catalog/refs/expect.tsv").read_text(encoding="utf-8").splitlines() if l.split("\t")[2] == "lenient"}
ASKS = {"VAL-NAME-001", "VAL-NAME-002", "VAL-NAME-003", "VAL-NAME-004", "VAL-TREE-007"}


def answer(slug, case, switches, broken):
    """(refused or None, {path: differences}) of our reader with those switches; the questions of a case count as its objects"""
    job = REPO / (confirm.design(slug).get("closed") or confirm.design(confirm.design(slug).get("base_fixture", slug))["closed"])["job"]; word = case[5:]
    try:
        f = filereader.Files(str(RAW / f"{slug}.img"), switches, verify="-chk-" in slug or "CHECKSUM" in case); whole = broken or not any(p.startswith(confirm.place(case)) for p in confirm.model(slug).names); label, got = f.listing(None if whole else confirm.place(case)[:-1]); diff = {p: b for p, b in confirm.compare(slug, "windows", got).items() if whole or p.startswith(confirm.place(case))}
        if word == "VAL-NAME-009" and label != confirm.model(slug).label: diff["/"] = [f"label {label!r}"]
        mine = confirm.place(case)
        if word in ASKS:
            for p in [p for p in confirm.model(slug).names if p.startswith(mine)]:
                d, _, n = p.rpartition("/"); g = f.descend(d, n) if word == "VAL-TREE-007" else f.ask(d, n)
                if g != n: diff[p] = [f"asked for, gives {g!r}"]
            for w in map(confirm.words, job.read_text(encoding="utf-8").splitlines()):
                if w[:1] == ["opens"] and w[1].startswith(mine):
                    d, _, n = w[1].rpartition("/"); g = f.descend(d, n) if word == "VAL-TREE-007" else f.ask(d, n)
                    if f"{d}/{g}" != w[2]: diff[w[1]] = [f"asked for, gives {g!r}"]
        if word == "VAL-TREE-002":
            for p, (oid, _) in f.folders.items():
                if p.startswith(mine) and not f.object(oid): diff[p] = ["the object table does not give the folder"]
        if word in ("VAL-INFO-007", "VAL-LINK-010", "VAL-OLDV1-006"):
            seen, names = {}, confirm.model(slug).names
            for p, o in got.items():
                if p.startswith(mine) and o.get("id") is not None and p in names:
                    other = seen.setdefault(o["id"], p)
                    if names[other] is not names[p]: diff[p] = [f"taken for the same file as {other}"]
        return None, diff
    except filereader.Refused as e: return f"refused: {e}", {}
    except (ArithmeticError, LookupError, ValueError, AttributeError, TypeError, RecursionError, struct.error, filereader.Bad, filereader.raw.Lost) as e: return f"stops: {type(e).__name__}: {e}"[:160], {}


def kind(shows):
    """a stop is a crash of our own code: no proof, unless the crash is the mistake (sizes that were not checked)"""
    if not shows: return "nothing differs"
    if shows.startswith("refused"): return "too strict"
    return "none" if shows.startswith("stops") and "ZeroDivision" not in shows else "other data"


def failing(diff): return {p for p, b in diff.items() if any(q.startswith("error") for q in b)}


def one(slug):
    d, rows, bad = confirm.design(slug), [], []; cases = d.get("cases") or sorted({c for s in d["steps"] for c in s.get("case", [])})
    broken = "base_fixture" in d or d.get("refuses"); cut = d.get("server", {}).get("end") == "cut" and "v1" not in slug
    if broken:
        w = confirm.listing(slug, "windows")
        if w is None: return [], [f"{slug}: Windows has not read it"]
        refuses = not w[0]["opened"]; theirs = confirm.compare(slug, "windows", w[1]) if not refuses else {}; fails = failing(theirs)
    for case in cases:
        word = case[5:]; mine = confirm.place(case)
        if word in WHY: rows.append((slug, case, "-", "none", WHY[word])); continue
        if word not in WRONG: rows.append((slug, case, "-", "none", "no wrong reader is written")); continue
        def wrong(said):
            stop, diff = said
            if broken:
                if refuses: return None if stop and stop.startswith("refused") else stop or f"opens the volume and lists it, {len(diff)} objects other than the base's"
                if stop: return stop
                if fails: lost = fails - failing(diff); return f"{sorted(lost)[0]}: no error" if lost else None
                return next((f"{p}: {'; '.join(b)}" for p, b in diff.items() if p not in theirs), None) or next((f"{p}: not {'; '.join(b)}" for p, b in theirs.items() if p not in diff), None)
            return stop or next((f"{p}: {'; '.join(b)}" for p, b in diff.items() if p.startswith(mine) or word in ("VAL-NAME-009",) or not any(q.startswith("/cases/" + case) for q in confirm.model(slug).names)), None)
        first = wrong(answer(slug, case, set(), broken))
        if word in BEFORE_LOG: rows.append((slug, case, "log_ignored", "other data" if first else "nothing differs", first or "-")); continue
        if not first and broken and not refuses and "-chk-" not in slug and (extra := failing(answer(slug, case, set(), broken)[1]) - fails): first = f"{sorted(extra)[0]}: an error that Windows does not have"
        if first and not cut: bad.append(f"{slug} {case}: our reader without a mistake: {first}"); rows.append((slug, case, "-", "none", "our reader is not right on this image: " + first)); continue
        for reader in WRONG[word].split("|"):
            said = answer(slug, case, set(reader.split(",")), broken); shows = wrong(said)
            if case in LENIENT and not any(said): rows.append((slug, case, reader, "choice", "everything as on the base, which is the lenient answer")); continue
            rows.append((slug, case, reader, kind(shows), shows or "-"))
    return rows, bad


def main(a):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace"); slugs = a or sorted(f.name[:-11] for f in (REPO / "images/refs").glob("*.build.json")); old = {}
    if OUT.is_file():
        for l in OUT.read_text(encoding="utf-8").splitlines()[1:]: old.setdefault(l.split("\t")[0], []).append(tuple(l.split("\t")))
    with ProcessPoolExecutor(8) as x: done = list(x.map(one, slugs))
    for s, (rows, _) in zip(slugs, done): old[s] = [tuple("".join(q if q.isprintable() else ascii(q)[1:-1] for q in " ".join(str(c).split()))[:300] for c in r) for r in rows]
    if not a: old = {s: old[s] for s in slugs}
    OUT.write_text("\n".join("\t".join(r) for r in [("image", "case", "mistake", "kind", "shows"), *(r for s in sorted(old) for r in old[s])]) + "\n", encoding="utf-8", newline="\n")
    good = {(r[0], r[1]) for s in slugs for r in old[s] if r[3] in ("other data", "too strict")}
    for s in slugs:
        for r in old[s]:
            if (r[0], r[1]) not in good: print("not proved:", *r[:3], r[4][:200])
    bad = [b for _, b in done for b in b]; [print(b[:400]) for b in bad]; print(len(good), "proved of", len({(r[0], r[1]) for s in slugs for r in old[s]})); return bool(bad)


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
