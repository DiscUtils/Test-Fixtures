#!/usr/bin/env python3
"""Anchor list text-metadata for lvm: keys, sections, flag words, segtypes, enumerated values of LVM2 text metadata.
Run: python -I text_metadata.py --src-root ~/.cache/corpus-src --out lists/on-disk/text-metadata.tsv [--at-tag lvm2=v2_02_100]
Needs: lvm2 source under <src-root>/lvm2/<tag>, or a git checkout at <src-root>/lvm2 (then `git show <tag>:<path>`).
Method: a C tokenizer (comments stripped; string literals, call names and arguments read from tokens, enclosing function
tracked by brace depth); flag tables are brace-initialiser rows. Exit non-zero on a missing input or a self-check mismatch.
Self-check: counts the same call sites and flag rows a second way (line-based text scan) and compares.
"""
import argparse, os, re, subprocess, sys

TAG = "v2_03_44"
# path -> REQUIRED_FROM tag ('' = always). Before it, a missing file gives one "not present" row.
FILES = {
 "lib/format_text/import_vsn1.c": "", "lib/format_text/export.c": "", "lib/format_text/flags.c": "",
 "lib/format_text/text_label.c": "", "lib/format_text/format-text.c": "",
 "lib/format_text/text_export.h": "", "lib/format_text/import-export.h": "",
 "lib/metadata/metadata-exported.h": "", "lib/metadata/segtype.h": "", "lib/metadata/vg.h": "",
 "lib/striped/striped.c": "", "lib/mirror/mirrored.c": "", "lib/snapshot/snapshot.c": "", "lib/zero/zero.c": "",
 "lib/error/errseg.c": "", "lib/unknown/unknown.c": "", "lib/raid/raid.c": "v2_02_99",
 "lib/thin/thin.c": "v2_02_89", "lib/cache_segtype/cache.c": "v2_02_106", "lib/writecache/writecache.c": "v2_03_00",
 "lib/integrity/integrity.c": "v2_03_10", "lib/vdo/vdo.c": "v2_03_14",
 "lib/metadata/thin_manip.c": "v2_02_89", "lib/metadata/cache_manip.c": "v2_02_106", "lib/metadata/vdo_manip.c": "v2_03_14",
}
SEGFILE = {"lib/striped/striped.c": "striped", "lib/mirror/mirrored.c": "mirror", "lib/snapshot/snapshot.c": "snapshot",
 "lib/zero/zero.c": "zero", "lib/error/errseg.c": "error", "lib/unknown/unknown.c": "unknown", "lib/raid/raid.c": "raid",
 "lib/writecache/writecache.c": "writecache", "lib/integrity/integrity.c": "integrity"}
GETTERS = {"dm_config_get_str", "dm_config_get_uint32", "dm_config_get_uint64", "dm_config_get_int", "dm_config_get_list",
 "dm_config_has_node", "dm_config_find_node", "dm_config_find_str", "dm_config_find_int", "dm_config_find_int64",
 "dm_config_get_section", "dm_config_get_float", "dm_config_find_bool", "dm_config_get_int64", "dm_config_get_node",
 "dm_config_find_float", "dm_config_get_bool", "dm_config_get_uint",
 "_read_int32", "_read_uint32", "_read_uint64", "_read_id", "_read_sections"}
OUTS = {"outf", "out_text", "outsize", "out_size", "out_text_with_comment"}
TOK = re.compile(r'\s+|/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[A-Za-z_]\w*|0[xX][0-9a-fA-F]+|\d+|.', re.S)


def tokenize(text):
    toks, line = [], 1
    for m in TOK.finditer(text):
        s = m.group(0)
        if not (s.isspace() or s.startswith("/*") or s.startswith("//")):
            toks.append((s, line))
        line += s.count("\n")
    return toks


def read(root, tag, path):
    p = os.path.join(root, "lvm2", tag, path)
    if os.path.isfile(p):
        return open(p, encoding="utf-8", errors="replace").read()
    co = os.path.join(root, "lvm2")
    if os.path.isdir(os.path.join(co, ".git")):
        r = subprocess.run(["git", "-C", co, "show", f"{tag}:{path}"], capture_output=True)
        if r.returncode == 0:
            return r.stdout.decode("utf-8", "replace")
    return None


def unq(s):
    return s[1:-1].replace('\\"', '"').replace("\\\\", "\\")


def functions(toks):
    ctx, depth, cur, last = [], 0, "", ""
    for i, (t, _) in enumerate(toks):
        if depth == 0 and re.match(r"[A-Za-z_]\w*$", t) and t not in ("__attribute__", "defined") and i + 1 < len(toks) and toks[i + 1][0] == "(":
            last = t
        if t == "{":
            if depth == 0:
                cur = last
            depth += 1
        elif t == "}":
            depth -= 1
            if depth == 0:
                cur = ""
        ctx.append(cur)
    return ctx


def ctx_group(path, fn, seg_default):
    f = fn.lower()
    base = os.path.basename(path)
    if path.endswith("import_vsn1.c") or path.endswith("export.c"):
        if "historical" in f:
            return "key:historical_lv"
        if "segment" in f or "seg" in f:
            return "key:segment"
        if "lvname" in f or "print_lv" in f or "lvsegs" in f or "_lv" in f:
            return "key:lv"
        if "pvsummary" in f or "_pv" in f or "pv_" in f:
            return "key:pv"
        if "vgsummary" in f or "header" in f or "_desc" in f:
            return "key:root"
        if "vg" in f:
            return "key:vg"
        return "key:format_text"
    if base == "thin.c":
        if "message" in f:
            return "key:segment:thin-pool:message"
        return "key:segment:thin-pool" if "pool" in f else "key:segment:thin"
    if base in ("cache.c", "cache_manip.c"):
        return "key:segment:cache-pool" if "pool" in f else "key:segment:cache"
    if base == "vdo.c":
        return "key:segment:vdo-pool" if "pool" in f else "key:segment:vdo"
    if base == "raid.c":
        return "key:segment:raid"
    return "key:segment:" + (seg_default or "other")


def scan(path, text, rows, counts):
    toks = tokenize(text)
    ctx = functions(toks)
    seg = SEGFILE.get(path, "")
    n = len(toks)
    for i, (t, ln) in enumerate(toks):
        if i + 2 >= n or toks[i + 1][0] != "(":
            continue
        if t in GETTERS:
            j, d, found = i + 2, 1, False
            while j < n and d > 0 and j < i + 24:
                tj = toks[j][0]
                if tj == "(":
                    d += 1
                elif tj == ")":
                    d -= 1
                elif tj.startswith('"') and d == 1:
                    key = unq(tj)
                    if not found:
                        counts["get"] += 1
                    found = True
                    for k in [x for x in key.split("/") if x]:
                        rows.append((k, "section" if t == "_read_sections" else ctx_group(path, ctx[i], seg), "read",
                                     f"{path}:{ln}", "call-scan", f"{t} in {ctx[i]}"))
                j += 1
        elif t in OUTS:
            j = i + 2
            while j < n and toks[j][0] != ",":
                j += 1
            j += 1
            parts = []
            while j < n and (toks[j][0].startswith('"') or re.match(r"[A-Z_][A-Z0-9_]*$", toks[j][0])):
                parts.append(toks[j][0])
                j += 1
            if not parts:
                continue
            counts["out"] += 1
            first = parts[0]
            if first.startswith('"'):
                fmt = unq(first)
                m = re.match(r"\s*([A-Za-z_]\w*?)(?:%u)?\s*(=|\{)", fmt)
                if m:
                    g = "section" if m.group(2) == "{" else ctx_group(path, ctx[i], seg)
                    rows.append((m.group(1), g, "write", f"{path}:{ln}", "call-scan", f"{t} in {ctx[i]}: {fmt[:60]}"))
                elif re.match(r"\s*%s\s*(=|\{)", fmt):
                    g = "section" if "{" in fmt else ctx_group(path, ctx[i], seg)
                    rows.append(("%s", g, "write", f"{path}:{ln}", "call-scan", f"{t} in {ctx[i]}: {fmt[:60]} (name from data)"))
            else:
                rows.append((first, "macro-key", "write", f"{path}:{ln}", "call-scan", f"{t} in {ctx[i]}: macro"))


def tables(path, text, rows, counts):
    """string-keyed initialiser rows { "name", &var } read by a loop (raid.c)"""
    toks = tokenize(text)
    ctx = functions(toks)
    for i in range(len(toks) - 4):
        if toks[i][0] == "{" and toks[i + 1][0].startswith('"') and toks[i + 2][0] == "," and toks[i + 3][0] == "&":
            counts["tab"] += 1
            rows.append((unq(toks[i + 1][0]), ctx_group(path, ctx[i], ""), "read", f"{path}:{toks[i][1]}", "table", f"key table row in {ctx[i]}"))


def defines(text):
    d = {}
    for m in re.finditer(r'^[ \t]*#[ \t]*define[ \t]+(\w+)[ \t]+(.+?)[ \t]*(?:/\*.*)?$', text, re.M):
        d[m.group(1)] = m.group(2)
    return d


def flags(path, text, defs, rows, counts):
    toks = tokenize(text)
    i, n = 0, len(toks)
    while i < n:
        m = re.match(r"_(vg|pv|lv)_flags$", toks[i][0])
        if m and i + 1 < n and toks[i + 1][0] == "[":
            grp = "flag:" + m.group(1)
            while toks[i][0] != "=":
                i += 1
            i += 2  # '=' '{'
            depth = 1
            while depth > 0:
                if toks[i][0] == "{":
                    depth += 1
                    if depth == 2:
                        j = i + 1
                        row = []
                        while toks[j][0] != "}":
                            row.append(toks[j][0])
                            j += 1
                        if len(row) >= 5 and row[0] != "0":
                            macro, word, kind = row[0], row[2], row[4]
                            expr = defs.get(macro, "?")
                            bit = re.search(r"0x[0-9a-fA-F]+", expr)
                            ref = f"{path}:{toks[i][1]}"
                            if word != "NULL":
                                counts["flag"] += 1
                                rows.append((unq(word), grp, bit.group(0).lower() if bit else expr, ref, "table",
                                             f"{macro} {kind}; defined as {expr}"))
                            else:
                                rows.append((macro, grp + ":internal", bit.group(0).lower() if bit else expr, ref, "table",
                                             "in table with NULL description: never written as a status word"))
                        i = j
                        depth = 1
                elif toks[i][0] == "}":
                    depth -= 1
                i += 1
        i += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag", default="")
    a = ap.parse_args()
    tag = TAG
    for kv in filter(None, a.at_tag.split(",")):
        k, v = kv.split("=")
        if k == "lvm2":
            tag = v
    rows, counts, errors, texts = [], {"get": 0, "out": 0, "flag": 0, "enum": 0, "tab": 0}, [], {}
    for path, req in FILES.items():
        t = read(a.src_root, tag, path)
        if t is None:
            if req and tag < req:
                rows.append((path, "absent", "", f"{path}:0", "table", f"not present at {tag} (required from {req})"))
            else:
                errors.append(f"missing input {path} at {tag}")
            continue
        texts[path] = t
    defs, strdefs = {}, {}
    for p in ("lib/metadata/metadata-exported.h", "lib/metadata/segtype.h", "lib/format_text/text_export.h", "lib/format_text/import-export.h"):
        if p in texts:
            defs.update(defines(texts[p]))
    for path, t in texts.items():
        if path.endswith(".c"):
            scan(path, t, rows, counts)
    if "lib/raid/raid.c" in texts:
        tables("lib/raid/raid.c", texts["lib/raid/raid.c"], rows, counts)
    if "lib/format_text/flags.c" in texts:
        flags("lib/format_text/flags.c", texts["lib/format_text/flags.c"], defs, rows, counts)
    # resolve macro keys (CONTENTS_FIELD ...)
    for r in [r for r in rows if r[1] == "macro-key"]:
        rows.remove(r)
        v = defs.get(r[0], "")
        if v.startswith('"'):
            rows.append((unq(v), "key:root", "write", r[3], "define", f"macro {r[0]}; {r[5]}"))
        else:
            rows.append((r[0], "key:root", "write", r[3], "call-scan", f"macro {r[0]} unresolved; {r[5]}"))
    if "lib/metadata/segtype.h" in texts:
        st = texts["lib/metadata/segtype.h"]
        for m in re.finditer(r'#define\s+(SEG_TYPE_NAME_\w+)\s+"([^"]+)"', st):
            rows.append((m.group(2), "segtype", "", f"lib/metadata/segtype.h:{st[:m.start()].count(chr(10)) + 1}", "define", m.group(1)))
    ENUM = [("lib/metadata/thin_manip.c", "get_pool_discards_name", "discards"),
            ("lib/metadata/cache_manip.c", "get_cache_mode_name", "cache_mode"),
            ("lib/metadata/vdo_manip.c", "get_vdo_write_policy_name", "vdo_write_policy"),
            ("lib/metadata/vdo_manip.c", "get_vdo_compression_state_name", "vdo_compression_state"),
            ("lib/metadata/vdo_manip.c", "get_vdo_index_state_name", "vdo_index_state"),
            ("lib/metadata/vdo_manip.c", "get_vdo_operating_mode_name", "vdo_operating_mode")]
    for path, fn, label in ENUM:
        if path not in texts:
            continue
        toks = tokenize(texts[path])
        ctx = functions(toks)
        for i, (t, ln) in enumerate(toks):
            if ctx[i] == fn and t == "return" and toks[i + 1][0].startswith('"') and unq(toks[i + 1][0]) != "unknown":
                counts["enum"] += 1
                rows.append((unq(toks[i + 1][0]), "value:" + label, "", f"{path}:{ln}", "table", f"return in {fn}"))
    if "lib/cache_segtype/cache.c" in texts:
        for w in ("mq", "smq", "cleaner"):
            m = re.search(r'"%s"' % w, texts["lib/cache_segtype/cache.c"])
            if m:
                rows.append((w, "value:cache_policy", "", f"lib/cache_segtype/cache.c:{texts['lib/cache_segtype/cache.c'][:m.start()].count(chr(10)) + 1}", "table", "policy name string in cache.c"))
    if "lib/metadata/vg.h" in texts:
        vgh = texts["lib/metadata/vg.h"]
        for w in ("contiguous", "cling", "normal", "anywhere", "inherit"):
            m = re.search(r"ALLOC_" + w.upper() + r"\b", vgh)
            ln = vgh[:m.start()].count("\n") + 1 if m else 0
            rows.append((w, "value:allocation_policy", "", f"lib/metadata/vg.h:{ln}", "table",
                         f"enum ALLOC_{w.upper()}; get_alloc_string table is not in the cached sources, word by lvm convention (hypothesis)"))
    # self-check by a second method: line scan
    c_get = c_out = 0
    for path, t in texts.items():
        if not path.endswith(".c"):
            continue
        lines = t.splitlines()
        for line in lines:
            if re.search(r'\b(%s)\(.*"' % "|".join(GETTERS), line):
                c_get += 1
            if re.search(r'\b(%s)\(\s*\w+\s*,\s*("|[A-Z_]+\b)' % "|".join(OUTS), line):
                c_out += 1
    merged = {}
    for item, grp, val, ref, how, notes in rows:
        key = (item, grp)
        if key in merged and (grp.startswith("key:") or grp == "section"):
            o = merged[key]
            dirs = sorted(set(filter(None, o[2].split(","))) | {val})
            nn = o[5] if notes in o[5] or len(o[5]) > 300 else o[5] + "; " + notes
            merged[key] = (item, grp, ",".join(dirs), o[3], o[4], nn)
        elif key not in merged:
            merged[key] = (item, grp, val, ref, how, notes)
    final = sorted(merged.values(), key=lambda r: (r[1], r[0]))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for item, grp, val, ref, how, notes in final:
            f.write("\t".join([item, grp, val, f"{item}|{grp}|{val}", "lvm2:" + ref, how, notes.replace("\t", " ")]) + "\n")
    print(f"rows={len(final)} get_calls={counts['get']}/{c_get} out_calls={counts['out']}/{c_out} flags={counts['flag']} enum={counts['enum']} tag={tag}")
    ftxt = texts.get("lib/format_text/flags.c", "")
    c_flag = len(re.findall(r'\{\s*\w+,\s*"[A-Z_]+",\s*\w+\s*\}', ftxt))
    bad = errors[:]
    if counts["get"] != c_get:
        bad.append(f"getter count {counts['get']} != text scan {c_get}")
    if counts["out"] != c_out:
        bad.append(f"out count {counts['out']} != text scan {c_out}")
    if "lib/format_text/flags.c" in texts and c_flag != counts["flag"]:
        bad.append(f"flag count {counts['flag']} != text scan {c_flag}")
    if bad:
        print("FAIL: " + "; ".join(bad), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
