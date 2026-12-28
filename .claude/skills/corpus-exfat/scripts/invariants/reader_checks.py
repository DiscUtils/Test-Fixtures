#!/usr/bin/env python3
"""exFAT reader checks: every site of linux fs/exfat, relan libexfat and FatFs ff.c (exFAT-reachable) that tests
stored bytes and refuses, fails, logs or falls back.

Run: python -I reader_checks.py --out <reader-checks.tsv> [--src-root DIR] [-v]
Needs: Python 3, cscan.py beside this file, the pinned sources. Text scan, one row per controlling condition.
Item <function>#<n>, group <tree>:<file>, value the logged message or the returned codes. Sites that only pass on an
I/O or callee error, or test arguments, memory, the device or user input, are dropped by the rules below (-v lists them).
Self-check: every hit line of the scan, counted by a second plain search, is in a kept or a dropped site."""
import argparse, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cscan import *

LOG = r"\bexfat_(fs_error|fs_error_ratelimit|err|warn|info|error)\s*\("
TREES = {
    "linux": ("v7.3", ["fs/exfat/%s.c" % f for f in "balloc cache dir fatent file inode iomap misc namei nls super".split()],
              LOG + r"|-(EIO|EINVAL|EUCLEAN)\b"),
    "exfat": ("v1.4.0", ["libexfat/%s.c" % f for f in "cluster io log lookup mount node repair time utf utils".split()],
              r"\bexfat_(error|warn)\s*\(|-(EIO|EINVAL)\b"),
    "fatfs": ("R0.16", ["source/ff.c"], r"\b(FR_INT_ERR|FR_NO_FILESYSTEM)\b|\bval = 1;"),
}
# condition given by hand where the site is not under an if (tree, function, text in the statements)
COND = {
    ("linux", "exfat_allocate_bitmap", "-EIO"): "err_out: a bitmap sector is unreadable or a cluster holding the bitmap is not marked used",
    ("linux", "exfat_load_bitmap", "-EINVAL"): "root directory walked to its end with no Allocation Bitmap entry",
    ("linux", "exfat_load_upcase_table", "failed to load upcase table"): "table does not reach index 0xFFFF or TableChecksum differs",
    ("linux", "exfat_load_upcase_table", "return -EINVAL"): None,
    ("linux", "exfat_create_upcase_table", "no upcase table entry"): "root directory walked with no Up-case Table entry; default table used",
    ("linux", "exfat_validate_empty_dentry_set", "should be unused"): "a used entry follows an unused entry in a free set",
    ("linux", "exfat_count_extra_entries", "-EIO"): "name entries implied by NameLength exceed the entries of the set",
    ("linux", "exfat_get_dentry_set", "-EIO"): "a secondary entry type is out of the required order (exfat_validate_entry)",
}
# dropped sites: (tree or '', function regex, regex on 'cond | statements', reason)
DROP = [
    ("", r".*", r"forced_shutdown", "forced shutdown state"),
    ("linux", r".*", r"^if \((!ep|!bh|unlikely\(!bh\)|ret|err|ret < 0|count < 0|num_subdirs < 0|!err && .*)\) \| (?!.*exfat_)", "passes on an I/O or callee error"),
    ("linux", r".*", r"^if \(exfat_(get_next_cluster|chain_advance|ent_get|ent_set|chain_cont|free_cluster|zeroed|find_last|get_dentry_set|set_bitmap)\w*\(.*\| (?!.*exfat_(err|warn|fs_error))", "passes on a callee error"),
    ("linux", r".*", r"^if \((__exfat_(ent_set|write_inode)\(|exfat_calibrate_blocksize)", "passes on a callee error"),
    ("linux", r"exfat_(parse_param|force_shutdown|reconfigure|ioctl_\w+|trim_fs|rename|calc_num_entries|write_volume_label|utf8_to_utf16)|__exfat_resolve_path", r".", "argument, mount option or user input"),
    ("linux", r"__exfat_rename", r"new_path|if \(new_inode\)|if \(ret\)|exfat_free_cluster", "argument or callee error"),
    ("linux", r"exfat_(unlink|rmdir|rename_file|move_file)", r"^if \((ret|err)\)|if \(err == -EIO\)|^- \|", "passes on a callee error"),
    ("linux", r"__exfat_fs_error", r".", "error policy, not a test"),
    ("linux", r"exfat_discard_cluster|exfat_fill_super", r"discard|nls_io|root_inode|s_root|\(err\)", "device, memory or callee error"),
    ("linux", r"__exfat_fill_super", r"^if \(ret\)", "passes on a callee error"),
    ("linux", r"exfat_load_default_upcase_table|exfat_cont_expand|exfat_fallback_buffered_write|exfat_file_write_iter|exfat_map_cluster", r"^(- \||if \((ret|err)\)|if \(ret < 0 &&|if \(index)", "built-in data or callee error"),
    ("linux", r"exfat_ent_get|__exfat_get_dentry_set", r"^- \|", "common error label of sites listed above"),
    ("linux", r"exfat_validate_empty_dentry_set", r"\| return -EIO;$", "return of the message row above"),
    ("linux", r"exfat_read_boot_sector", r"sb_min_blocksize", "device"),
    ("linux", r"exfat_calibrate_blocksize", r"sb_set_blocksize|!sbi->boot_bh", "device"),
    ("exfat", r"exfat_(open|close|fsync|flush|utf8_to_utf16|fix_invalid_vbr_checksum|rename)|set_next_cluster|allocate_cluster|erase_raw|commit_super_block|find_slot|check_slot|allocate_node|write_entries|reset_cache|exfat_put_node|utf8_to_wchar", r".", "host, write path, memory or user input"),
    ("exfat", r"exfat_generic_p(read|write)", r"offset < 0|failed to (read|write) cluster", "argument or I/O"),
    ("exfat", r".*", r"failed to allocate|if \(size < 0\)|if \(!(make_noncontiguous|set_next_cluster|erase_raw)", "memory, I/O or callee error"),
    ("exfat", r"grow_file|shrink_file|erase_range|exfat_flush_node|parse_file_entries", r"^if \((!make|!set|!erase|!check|!check_entries)", "passes on a callee error"),
    ("fatfs", r"f_mount|f_open", r"ff_mutex|lockid", "in-memory state"),
    ("fatfs", r"f_mkfs|create_partition|dec_share", r".", "writer or in-memory state"),
    ("fatfs", r"f_getfree", r".", "FAT12/16/32 branch"),
]
# FatFs mount_volume lines after the exFAT branch belong to FAT12/16/32
FAT_ONLY = lambda fn, cond, text, line, end_exfat: (fn == "mount_volume" and line > end_exfat) or (fn == "dir_sdi" and "n_rootdir" in text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=str(Path.home() / ".cache/corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    rows, dropped, per, used = [], [], {}, set()
    for tree, (tag, paths, hit) in TREES.items():
        for path in paths:
            L = read(Path(a.src_root), tree, tag, path)
            fn = functions(L)
            want = {i for i in fn if re.search(hit, L[i]) and not L[i].lstrip().startswith("#")}
            end_exfat = next((i + 1 for i, l in enumerate(L) if "fmt = FS_EXFAT;" in l), 0)
            if tree == "fatfs" and not end_exfat:
                die("ff.c: end of the exFAT mount branch not found")
            seen, num = set(), {}
            for name, i, c, sts in sites(L, hit):
                cond = statement(L, c)[0] if c is not None else "-"
                text = " ; ".join(sts)
                for j in want:
                    if fn[j] == name and (j == i or (c is not None and owner(L, j, fn) == c)):
                        seen.add(j)
                for (t, f, s), over in COND.items():
                    if t == tree and f == name and s in text:
                        used.add((t, f, s))
                        cond = None if over is None else over
                full = f"{cond} | {text}"
                why = "return of the message row above" if cond is None else next(
                    (r for t, f, rx, r in DROP if t in ("", tree) and re.fullmatch(f, name) and re.search(rx, full)), None)
                if not why and tree == "fatfs" and FAT_ONLY(name, cond, text, i + 1, end_exfat):
                    why = "FAT12/16/32 branch"
                if why:
                    dropped.append(f"{path}:{i+1} {name} [{why}] {full[:150]}")
                    continue
                num[name] = num.get(name, 0) + 1
                msg = next((strings(s) for s in sts if re.search(LOG, s) and strings(s)), "")
                codes = sorted(set(re.findall(r"-E[A-Z]+|FR_[A-Z_]+|\bval = 1\b", text)))
                value = msg or ",".join(codes) or text[:80]
                group = f"{tree}:{path}"
                item = f"{name}#{num[name]}"
                value = value.replace("\t", " ").replace("|", "/")
                notes = f"if: {cond}" if cond == text else f"if: {cond} :: {text}"
                if tree == "fatfs" and name != "mount_volume":
                    notes = "shared FAT/exFAT path; " + notes
                notes = " ".join(notes.split())[:300]
                rows.append("\t".join((item, group, value, f"{item}|{group}|{value}", f"{tree}:{path}:{i+1}", "text", notes)))
                per[tree] = per.get(tree, 0) + 1
            lost = want - seen
            if lost:
                die(f"self-check {tree}:{path}: hit lines in no site: {[j+1 for j in sorted(lost)][:8]}")
    if set(COND) - used:
        die(f"hand conditions not matched: {sorted(set(COND) - used)}")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("item\tgroup\tvalue\tkey\tref\thow\tnotes\n" + "\n".join(rows) + "\n", "utf-8", newline="\n")
    if a.v:
        print("\n".join(dropped))
    print(f"rows {len(rows)} per tree {per}; sites dropped {len(dropped)}")


if __name__ == "__main__":
    main()
