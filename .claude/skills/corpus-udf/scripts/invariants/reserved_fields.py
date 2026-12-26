"""Reserved/padding fields of linux fs/udf/ecma_167.h and osta_udf.h.
Run: python reserved_fields.py --out OUT.tsv --structs STRUCT-FIELDS.tsv [--src-root DIR] [--linux-tag v7.3]
Needs: lists/on-disk/struct-fields.tsv (libclang offsets) and the linux source. Self-check: counts reserved/padding
declarations in the headers by regex and compares to rows. Exits non-zero on mismatch/missing input."""
import argparse, os, re, sys
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--structs", required=True)
ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
ap.add_argument("--linux-tag", default="v7.3")
a = ap.parse_args()
root = os.path.join(a.src_root, "linux", a.linux_tag, "fs", "udf")
rows = []; seen = set()
try: lines = open(a.structs, encoding="utf-8").read().splitlines()
except OSError as e: sys.exit(f"cannot read {a.structs}: {e}")
for l in lines[1:]:
    c = l.split("\t")
    if len(c) < 7 or c[1].split(":")[0] != "linux": continue
    st = c[1].split(":", 1)[1]; f = c[2]
    if not re.match(r"(reserved|padding)", f, re.I): continue
    m = re.search(r"offset (\d+); size (\d+); c_type ([^;]+); struct_size (\d+)", c[6])
    off, sz, ty, ssz = m.groups()
    ref = c[4].replace("linux:", "linux:", 1)
    if f"{a.linux_tag}" not in c[6]: continue
    rows.append((st, f, off, ref, f"offset={off} size={sz} {ty}; struct_size {ssz}; reserved group (zero on write; Linux reader does not check)", f"struct {st}"))
# commented-out trailing padding (not a C member, so absent from libclang rows)
p = os.path.join(root, "ecma_167.h")
try: src = open(p, encoding="utf-8").read().splitlines()
except OSError as e: sys.exit(f"cannot read {p}: {e}")
for i, l in enumerate(src, 1):
    if re.search(r"/\*\s*uint8_t\s+padding\[\]", l):
        j = i
        while j > 0 and not src[j-1].startswith("struct "): j -= 1
        st = src[j-1].split()[1] if j else "?"
        rows.append((st, "padding[]", "variable", f"linux:fs/udf/ecma_167.h:{i}", "offset=after fileIdent (38+L_IU+L_FI); size=variable pad to 4-byte multiple; commented-out member", f"struct {st}; documented padding, not a declared member"))
# self-check
n = 0
for fn in ("ecma_167.h", "osta_udf.h"):
    for l in open(os.path.join(root, fn), encoding="utf-8"):
        if re.match(r"\s*(/\*\s*)?(uint8_t|__le16|__le32)\s+(reserved\d?|padding)\b", l): n += 1
if n != len(rows):
    sys.exit(f"self-check failed: regex {n} vs rows {len(rows)}")
keys = set()
with open(a.out, "w", encoding="utf-8", newline="\n") as o:
    o.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
    for st, f, off, ref, how, notes in rows:
        k = f"{st}|{f}|{off}"
        if k in keys: sys.exit("dup key " + k)
        keys.add(k)
        o.write(f"{st}\t{f}\t{off}\t{k}\t{ref}\t{how}\t{notes}\n")
print(f"{len(rows)} rows; self-check passed")
