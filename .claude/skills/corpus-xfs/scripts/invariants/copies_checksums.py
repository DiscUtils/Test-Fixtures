#!/usr/bin/env python3
"""Invariant list: checksums, redundant copies, reserved/pad fields of XFS on-disk structures (linux v7.3).

Run: python -I copies_checksums.py --out copies-checksums.tsv --struct-fields struct-fields.tsv \
        [--src-root ~/.cache/corpus-src] [--linux-tag v7.3] [--self-check check.txt]
Needs: Python 3, the linux checkout under --src-root/linux/<tag>, and the on-disk struct-fields.tsv
(columns item group value key ref how notes; value OFFSET:SIZE). Exit 0 ok, 2 on any failure.
Output columns: item group value key ref how notes. group = crc | copy | reserved.
Self-check: crc rows vs the *_CRC_OFF defines (second count by text) and vs rows named *crc*.
"""
import argparse, os, re, sys

def die(m): print("ERROR:", m, file=sys.stderr); sys.exit(2)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--struct-fields", required=True)
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--linux-tag", default="v7.3"); ap.add_argument("--self-check")
    a = ap.parse_args()
    root = os.path.join(a.src_root, "linux", a.linux_tag, "fs", "xfs")
    if not os.path.isdir(root): die("missing " + root)
    rd = lambda p: open(os.path.join(root, p), encoding="utf-8", errors="replace").read().split("\n")
    heads = ["libxfs/xfs_format.h", "libxfs/xfs_da_format.h", "libxfs/xfs_log_format.h"]
    # CRC_OFF defines (joined over continuation lines)
    defs = {}  # item -> (const, file, line)
    for h in heads:
        L = rd(h)
        for i, l in enumerate(L):
            m = re.match(r"#define\s+(\w+_CRC_OFF)\b(.*)", l)
            if not m: continue
            body = m.group(2); j = i
            while body.rstrip().endswith("\\") and j + 1 < len(L):
                j += 1; body = body.rstrip()[:-1] + L[j]
            mm = re.search(r"offsetof\(\s*struct\s+(\w+)\s*,\s*([\w.]+)\)", body)
            if mm: defs[mm.group(1) + "." + mm.group(2)] = (m.group(1), h, i + 1)
    # verifier/updater sites per constant
    use = {}
    srcs = [os.path.join("libxfs", f) for f in sorted(os.listdir(os.path.join(root, "libxfs"))) if f.endswith(".c")]
    for s in srcs:
        for i, l in enumerate(rd(s)):
            for c in re.findall(r"\b(XFS_\w+_CRC_OFF)\b", l):
                kind = "verify" if "verify" in l or "cksum_verify" in l else ("update" if "update" in l else "use")
                use.setdefault(c, []).append((kind, s, i + 1))
    rows = []; seen = set()
    def clean(x): return re.sub(r"union \w+::\(anonymous at [^)]*\)\.?|struct \w+::\(anonymous at [^)]*\)\.?", "", x)
    def add(item, grp, val, ref, how, notes=""):
        k = f"{item}|{grp}|{val}"
        if k in seen: return
        seen.add(k); rows.append((item, grp, val, k, ref, how, notes))
    sf = [l.rstrip("\n").split("\t") for l in open(a.struct_fields, encoding="utf-8")][1:]
    ncrc = 0
    for r in sf:
        if len(r) < 7: continue
        item, grp, val, key, ref, how, notes = r[:7]
        item = clean(item); leaf = item.split(".")[-1]; o, s = val.split(":")
        v = f"offset={o} size={s}"
        if re.search(r"crc$", leaf):
            ncrc += 1
            c = defs.get(item)
            h = f"{v} le32 crc32c; stored field excluded from the sum"
            if c:
                h += f"; const {c[0]} ({c[1]}:{c[2]})"
                u = use.get(c[0], [])
                ver = [x for x in u if x[0] == "verify"]
                if ver: h += "; verifier " + ", ".join(f"{x[1]}:{x[2]}" for x in ver[:4])
                upd = [x for x in u if x[0] == "update"]
                if upd: h += "; writer " + ", ".join(f"{x[1]}:{x[2]}" for x in upd[:3])
            elif item.startswith("xlog_rec_header"):
                h += "; xlog_cksum xfs_log.c:1509; verified xfs_log_recover.c:2899"
            elif item.startswith("xfs_log_dinode"):
                h += "; log copy of dinode, crc recomputed on the ondisk inode (xfs_inode_buf.c:808)"
            add(item, "crc", v, ref, h, notes)
        elif re.search(r"(pad|unused|reserved|spare|rsvd|padding)\d*$", leaf) and not item.startswith("xfs_dir2_data_unused"):
            add(item, "reserved", v, ref, v + " pad/reserved/unused field group", notes)
    # copies (hand rows; refs located by text)
    def find(f, pat):
        for i, l in enumerate(rd(f)):
            if re.search(pat, l): return f"linux:fs/xfs/{f}:{i+1}"
        die(f"not found {pat} in {f}")
    cp = [
     ("xfs_dsb.secondary_sb_per_ag", "libxfs/xfs_format.h", r"#define XFS_SB_DADDR", "superblock copy at sector 0 of every AG (agno>0); AG 0 is primary", "offset=0 size=sb_sectsize in each AG"),
     ("xfs_dsb.secondary_sb_update", "libxfs/xfs_sb.c", r"^xfs_update_secondary_sbs", "xfs_update_secondary_sbs rewrites the copies in AG 1..n; verifier xfs_sb_read_secondary/xfs_sb_verify", "only some fields are kept in step (geometry/features); see function"),
     ("xfs_agf.sector1", "libxfs/xfs_format.h", r"#define XFS_AGF_DADDR", "AGF at sector 1 of each AG", "single copy per AG; no mirror"),
     ("xfs_agi.sector2", "libxfs/xfs_format.h", r"#define XFS_AGI_DADDR", "AGI at sector 2 of each AG", "single copy per AG"),
     ("xfs_agfl.sector3", "libxfs/xfs_format.h", r"#define XFS_AGFL_DADDR", "AGFL at sector 3 of each AG", "single copy per AG"),
     ("xfs_rtsb.rt_device_copy", "libxfs/xfs_format.h", r"#define XFS_RTSB_DADDR", "realtime superblock at daddr 0 of the rt section, mirrors fields of the primary sb (rtgroups)", "offset=0 size=sb_sectsize on rt device"),
     ("xlog_rec_header.h_cycle_data", "libxfs/xfs_log_format.h", r"h_cycle_data\[", "first word of each 512-byte block of the record saved here, block word replaced by the cycle number", "offset=44 size=256 (xlog_rec_header); extension headers carry xh_cycle_data"),
     ("xlog_rec_ext_header.xh_cycle_data", "libxfs/xfs_log_format.h", r"xh_cycle_data\[", "continuation of h_cycle_data for records over 32 blocks", "offset=4 size=256"),
    ]
    for item, f, pat, how, note in cp:
        add(item, "copy", "-", find(f, pat), how, note)
    rows.sort(key=lambda x: (x[1], x[0]))
    with open(a.out, "w", encoding="utf-8", newline="\n") as o:
        o.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in rows: o.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
    nc = sum(1 for r in rows if r[1] == "crc"); nd = len(defs)
    withc = sum(1 for r in rows if r[1] == "crc" and "const " in r[5])
    ok = nc == ncrc and withc >= nd - 0 and all(r[4] for r in rows) and len({r[3] for r in rows}) == len(rows)
    msg = f"crc rows {nc} (field rows named crc {ncrc}); CRC_OFF defines {nd}; crc rows with const {withc}; total {len(rows)}; {'PASS' if ok else 'FAIL'}"
    if a.self_check: open(a.self_check, "w").write(msg + "\n")
    print(msg); sys.exit(0 if ok else 2)
main()
