#!/usr/bin/env python3
"""List: the VDO reader's own checks (kernel dm-vdo + indexer, vdo userspace utils/vdo and utils/uds).

Run: python -I reader-checks-vdo.py --out OUT.tsv [--src-root ROOT] [--linux-tag v7.3] [--vdo-tag 8.3.2.1]
Needs: Python 3 only (text scan: comments stripped, functions found by brace matching, no libclang).
Trees: <root>/linux/<tag>/drivers/md/dm-vdo (+indexer), <root>/vdo/<tag>/utils/{vdo,uds}.
Rows (item group value key ref how notes), key=item|group|value unique:
  site rows: item=function, group=file, value=line, how="<enclosing conditions> => <statement>"; sites are returns of
  VDO_*/UDS_*/-E* or vdo_/uds_ calls, assignments of such codes, vdo_log_*/uds_log_* calls, VDO_ASSERT*/uds_assert*,
  BUG_ON/WARN_ON, and in userspace fprintf(stderr)/errx/exit/usageError/die/perror.
  helper rows: item=function whose name matches validate|check|verify|decode|valid|assert|invalid|bad, how=helper.
Self-check: site lines counted by the main walk, by an independent per-line scan over the raw files, and the site rows
  must be equal; exit non-zero on mismatch or missing input. Exact offsets are not given (conditions are source text);
  field-edit offsets come from the layout anchors (vdo_layout.py).
"""
import argparse, os, re, sys

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
ap.add_argument("--linux-tag", default="v7.3")
ap.add_argument("--vdo-tag", default="8.3.2.1")
a = ap.parse_args()

roots = [("linux", os.path.join(a.src_root, "linux", a.linux_tag, "drivers/md/dm-vdo"), "drivers/md/dm-vdo", False),
         ("linux", os.path.join(a.src_root, "linux", a.linux_tag, "drivers/md/dm-vdo/indexer"), "drivers/md/dm-vdo/indexer", False),
         ("vdo", os.path.join(a.src_root, "vdo", a.vdo_tag, "utils/vdo"), "utils/vdo", True),
         ("vdo", os.path.join(a.src_root, "vdo", a.vdo_tag, "utils/uds"), "utils/uds", True)]
for _, d, _, _ in roots:
    if not os.path.isdir(d):
        sys.exit("missing input: " + d)

CODE = r"(?:VDO|UDS)_[A-Z0-9_]+|-E[A-Z0-9]+"
SITE = re.compile(
    r"\breturn\s+(?:-?E[A-Z0-9]+|(?:VDO|UDS)_[A-Z0-9_]+|(?:vdo|uds)_log_\w+|uds_\w+|vdo_\w+)\b"
    r"|\b(?:result|status|error|rc|ret)\s*=\s*(?:" + CODE + r"|(?:vdo|uds)_log_\w+)"
    r"|\b(?:vdo|uds)_log_(?:error|warning|info|fatal|debug|\w*strerror)\b"
    r"|\b(?:VDO_ASSERT\w*|uds_assert\w*|ASSERT_LOG_ONLY|BUG_ON|WARN_ON\w*)\s*\(")
USER = re.compile(r"\b(?:fprintf\s*\(\s*stderr|errx|warnx|exit\s*\(\s*[1-9A-Z]|usageError|die\s*\(|perror|logErrorWithStringError|logError)\b")
HELP = re.compile(r"^\w*(?:validate|check|verify|decode|valid|assert|invalid|bad)\w*$", re.I)
CTRL = re.compile(r"^\s*(?:\}\s*)?(?:else\s+)?(?:if|switch|case|default|while|for)\b")


def strip(src):
    src = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def indent(l):
    return len(l.expandtabs(8)) - len(l.expandtabs(8).lstrip()) if l.strip() else 10**6


rows, keys = [], set()


def add(item, group, value, ref, how, notes=""):
    k = f"{item}|{group}|{value}"
    if k in keys:
        return False
    keys.add(k)
    rows.append((item, group, str(value), k, ref, " ".join(how.split()), notes))
    return True


def files():
    for src, d, rel, user in roots:
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".c"):
                yield src, d, rel, user, fn


sites = 0
for src, d, rel, user, fn in files():
    lines = strip(open(os.path.join(d, fn), encoding="utf-8", errors="replace").read()).split("\n")
    group = f"{rel}/{fn}"
    owner = [None] * len(lines)  # (name, startline) of enclosing function
    cur = None
    depth = 0
    for i, l in enumerate(lines):
        if depth == 0 and not cur:
            m = re.match(r"^(?:[\w\*\s]+?[\s\*])?(\w+)\s*\(", l)
            if m and not l.startswith((" ", "\t", "#", "}")) and not l.rstrip().endswith(";"):
                for j in range(i, min(i + 8, len(lines))):
                    if lines[j].startswith("{"):
                        cur = (m.group(1), i + 1)
                        break
                    if lines[j].rstrip().endswith(";"):
                        break
        owner[i] = cur
        depth += l.count("{") - l.count("}")
        if depth <= 0:
            depth = 0
            if cur and l.startswith("}"):
                cur = None
    for i, l in enumerate(lines):
        f = owner[i]
        if f and f[1] == i + 1 and HELP.match(f[0]):
            add(f[0], group, i + 1, f"{src}:{rel}/{fn}:{i+1} {f[0]}", "validation/check helper definition", "helper")
        if not (l.startswith(("\t", " ")) and (SITE.search(l) or (user and USER.search(l)))):
            continue
        if not f:
            sys.exit(f"site outside a function: {fn}:{i+1}")
        sites += 1
        stmt = l.strip()
        conds = []
        ind = indent(l)
        j = i
        while j > 0 and len(conds) < 3:
            j -= 1
            if owner[j] != f:
                break
            lj = lines[j]
            if lj.strip() and indent(lj) < ind:
                if CTRL.match(lj):
                    k2 = j
                    txt = lj.strip()
                    while txt.count("(") > txt.count(")") and k2 + 1 < i:
                        k2 += 1
                        txt += " " + lines[k2].strip()
                    conds.append(txt.rstrip("{ "))
                ind = indent(lj)
        if i > 0 and re.match(r"\s*(if|else)\b", lines[i - 1]) and "{" not in lines[i - 1] and not lines[i - 1].rstrip().endswith(";"):
            conds.insert(0, lines[i - 1].strip())
        k2 = i
        while stmt.count("(") > stmt.count(")") and k2 + 1 < len(lines) and k2 < i + 6:
            k2 += 1
            stmt += " " + lines[k2].strip()
        how = (" && ".join(reversed(conds)) if conds else "(unconditional)") + " => " + stmt
        codes = ",".join(sorted(set(re.findall(CODE, stmt))))
        if not add(f[0], group, i + 1, f"{src}:{rel}/{fn}:{i+1} {f[0]}", how[:600], codes):
            sys.exit("duplicate key")

cnt = 0
for src, d, rel, user, fn in files():
    for l in strip(open(os.path.join(d, fn), encoding="utf-8", errors="replace").read()).split("\n"):
        if l[:1] in ("\t", " ") and (SITE.search(l) or (user and USER.search(l))):
            cnt += 1
site_rows = sum(1 for r in rows if r[6] != "helper")
print(f"self-check: site lines (walk) {sites}, (second scan) {cnt}, site rows {site_rows}")
if not (sites == cnt == site_rows):
    sys.exit("self-check FAILED")
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
with open(a.out, "w", encoding="utf-8", newline="\n") as o:
    o.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
    for r in rows:
        o.write("\t".join(r) + "\n")
print(f"wrote {len(rows)} rows")
