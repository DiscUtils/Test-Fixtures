#!/usr/bin/env python3
"""kernel_checks.py - list every site in linux fs/squashfs/*.c,*.h where the driver detects bad on-disk data and
refuses, fails, logs or falls back (invariant list "kernel-checks").

Run:    python -I kernel_checks.py --out OUT.tsv [--src-root DIR] [--linux-tag v7.3] [--at-tag TAG | linux=TAG]
        --src-root defaults to $CORPUS_SRC or ~/.cache/corpus-src; sources at <src-root>/linux/<tag>/fs/squashfs.
        --at-tag reruns at another release (refs then carry @TAG). REQUIRED_FROM: fs/squashfs exists from v2.6.29;
        before that tag-less versions give one "not present at <tag>" row; at/after it a missing dir exits non-zero.
Needs:  Python 3.8+ and libclang (run with ~/.venvs/corpus/Scripts/python; the `clang` package). libclang is used
        as a C tokenizer only (kernel headers are not available, so no full parse): comments and string literals are
        handled by clang's lexer, preprocessor lines are dropped, function bodies are found by brace matching.
Output: TSV  item<TAB>group<TAB>value<TAB>key<TAB>ref<TAB>how<TAB>notes ; group = source file, item = function,
        value = line, key = item|group|value (value made unique with #n if a line holds several sites),
        how = "<kind>: if (<condition>) -> <action>" with the condition trimmed. Kinds: error-return (return -E*,
        ERR_PTR(-E*), ret = -E*), log-error (ERROR( / WARNING( / TRACE( with a failure word), goto (goto under a
        condition), with `in-condition` empty when the site is unconditional.
Self-check: counts `return -E...` and `ERROR(`/`WARNING(` sites a second way (regex over comment-stripped text with
        preprocessor lines removed) and requires equality with the token-walk counts per file; exit 1 on mismatch.
Exit:   0 ok; 1 on missing input, parse failure, self-check mismatch, or timeout (30 s per file, 300 s total).
"""
import argparse
import glob
import os
import re
import sys
import time

T0 = time.time()
PER_FILE_S = 30
TOTAL_S = 300
REQUIRED_FROM = "v2.6.29"
FAILWORD = re.compile(r"fail|error|bad|invalid|corrupt|unable|unsupported|too|exceed|not ", re.I)


def die(msg):
    sys.stderr.write("kernel_checks: %s\n" % msg)
    sys.exit(1)


def vkey(t):
    return tuple(int(x) for x in re.findall(r"\d+", t))


def load_clang():
    try:
        import clang.cindex as ci
    except Exception as e:
        die("cannot import clang.cindex (%s); run with ~/.venvs/corpus/Scripts/python" % e)
    return ci


def directive_lines(text):
    """1-based line numbers inside preprocessor directives (with backslash continuation)."""
    out = set()
    lines = text.split("\n")
    i = 0
    in_c = False
    while i < len(lines):
        ln = lines[i]
        if not in_c and ln.lstrip().startswith("#"):
            j = i
            out.add(j + 1)
            while lines[j].rstrip().endswith("\\") and j + 1 < len(lines):
                j += 1
                out.add(j + 1)
            i = j + 1
            continue
        # track block comments crudely so a '#' inside one is not a directive
        k = 0
        while k < len(ln):
            if not in_c and ln.startswith("/*", k):
                in_c = True
                k += 2
            elif in_c and ln.startswith("*/", k):
                in_c = False
                k += 2
            else:
                k += 1
        i += 1
    return out


def tokens_of(ci, path, text):
    idx = ci.Index.create()
    tu = idx.parse(path, args=["-nostdinc", "-fsyntax-only", "-ferror-limit=0", "-x", "c"],
                   options=ci.TranslationUnit.PARSE_INCOMPLETE)
    ext = tu.get_extent(path, (0, len(text.encode("utf-8", "replace"))))
    skip = directive_lines(text)
    toks = []
    for t in tu.get_tokens(extent=ext):
        if t.kind.name == "COMMENT":
            continue
        ln = t.location.line
        if ln in skip:
            continue
        toks.append((t.spelling, ln, t.kind.name))
    return toks


def match_fwd(toks, i, o, c):
    d = 0
    for j in range(i, len(toks)):
        s = toks[j][0]
        if s == o:
            d += 1
        elif s == c:
            d -= 1
            if d == 0:
                return j
    return None


def match_back(toks, i, o, c):
    d = 0
    for j in range(i, -1, -1):
        s = toks[j][0]
        if s == c:
            d += 1
        elif s == o:
            d -= 1
            if d == 0:
                return j
    return None


def functions(toks):
    """yield (name, start, end) token indexes of each top-level function body (the braces)."""
    i = 0
    n = len(toks)
    depth = 0
    while i < n:
        s = toks[i][0]
        if s == "{" and depth == 0:
            k = i - 1
            if k >= 0 and toks[k][0] == ")":
                p = match_back(toks, k, "(", ")")
                nm = toks[p - 1][0] if p else "?"
                # skip attribute macros between ) and { not handled; name is identifier before '('
                e = match_fwd(toks, i, "{", "}")
                if e is None:
                    die("unbalanced braces")
                yield nm, i, e
                i = e + 1
                continue
            e = match_fwd(toks, i, "{", "}")  # struct/initializer at top level
            if e is None:
                die("unbalanced braces")
            i = e + 1
            continue
        i += 1


def stmt_start(toks, i, lo):
    """index of the first token of the statement containing token i (not crossing a '{' '}' ';' boundary)."""
    j = i - 1
    d = 0
    while j > lo:
        s = toks[j][0]
        if s == ")" and d == 0:
            pp = match_back(toks, j, "(", ")")
            if pp and toks[pp - 1][0] in ("if", "while", "for", "switch"):
                break
            j = pp if pp else j
        elif d == 0 and s == "else":
            break
        elif d == 0 and s in (";", "{", "}"):
            break
        elif d == 0 and s == ":" and toks[j - 1][2] == "IDENTIFIER" and toks[j - 2][0] in (";", "{", "}"):
            break
        j -= 1
    return j + 1


def cond_of(toks, i, lo):
    """nearest enclosing if/else-if/while/for/switch/case condition text for the site at token i, or ''."""
    pos = i
    for _ in range(40):
        st = stmt_start(toks, pos, lo)
        # inline: if (...) <stmt>  -> statement start is right after ')'
        prev = st - 1
        if prev > lo and toks[prev][0] == ")":
            p = match_back(toks, prev, "(", ")")
            if p and toks[p - 1][0] in ("if", "while", "for", "switch"):
                return cond_text(toks, p, prev, toks[p - 1][0], lo)
        if prev > lo and toks[prev][0] == "else":
            return "else of " + chain_if(toks, prev, lo)
        if prev > lo and toks[prev][0] == "{":
            q = prev - 1
            if q > lo and toks[q][0] == ")":
                p = match_back(toks, q, "(", ")")
                if p and toks[p - 1][0] in ("if", "while", "for", "switch"):
                    return cond_text(toks, p, q, toks[p - 1][0], lo)
            if q > lo and toks[q][0] == "else":
                return "else of " + chain_if(toks, q, lo)
            pos = prev  # plain/other block: climb
            continue
        if prev <= lo:
            return ""
        # sibling statement before us: climb to enclosing '{'
        j = prev
        d = 0
        while j > lo:
            s = toks[j][0]
            if s == "}":
                d += 1
            elif s == "{":
                if d == 0:
                    break
                d -= 1
            j -= 1
        if j <= lo:
            return ""
        pos = j
    return ""


def chain_if(toks, else_idx, lo):
    j = else_idx - 1
    if toks[j][0] == "}":
        j = match_back(toks, j, "{", "}") - 1
    if toks[j][0] == ")":
        p = match_back(toks, j, "(", ")")
        if p and toks[p - 1][0] == "if":
            return "if " + join(toks[p:j + 1])
    return "if (?)"


def join(tl):
    out = ""
    prev = ""
    for t in tl:
        s = t[0]
        if out and (prev[-1:].isalnum() or prev[-1:] == "_") and (s[:1].isalnum() or s[:1] == "_"):
            out += " "
        elif out and s in ("&&", "||", "==", "!=", "<", ">", "<=", ">=", "+", "-", "*", "?", ":") and False:
            out += " "
        out += s
        prev = s
    return out


def cond_text(toks, p, q, kw, lo):
    txt = join(toks[p:q + 1])
    return "%s %s" % (kw, txt)


def scan(toks, name, a, b, rel, grp):
    rows = []
    j = a + 1
    while j < b:
        s, ln, kind = toks[j]
        site = None
        if s in ("ERROR", "WARNING") and toks[j + 1][0] == "(":
            e = match_fwd(toks, j + 1, "(", ")")
            site = ("log-error", s, join(toks[j + 1:e + 1]))
        elif s == "TRACE" and toks[j + 1][0] == "(":
            e = match_fwd(toks, j + 1, "(", ")")
            body = join(toks[j + 1:e + 1])
            if FAILWORD.search(body):
                site = ("log-error", s, body)
        elif s == "return" and toks[j + 1][0] == "-" and re.fullmatch(r"E[A-Z0-9]+", toks[j + 2][0]):
            site = ("error-return", "return -" + toks[j + 2][0], "")
        elif s == "ERR_PTR" and toks[j + 1][0] == "(" and toks[j + 2][0] == "-" and re.fullmatch(r"E[A-Z0-9]+", toks[j + 3][0]):
            site = ("error-return", "ERR_PTR(-" + toks[j + 3][0] + ")", "")
        elif s == "=" and toks[j + 1][0] == "-" and re.fullmatch(r"E[A-Z0-9]+", toks[j + 2][0]):
            site = ("error-return", "= -" + toks[j + 2][0], "")
        elif s == "goto" and toks[j + 1][2] == "IDENTIFIER":
            c = cond_of(toks, j, a)
            if c:
                site = ("goto", "goto " + toks[j + 1][0], "")
        if site:
            c = cond_of(toks, j, a)
            kind_, act, arg = site
            how = "%s: %s%s -> %s%s" % (kind_, (c + " ") if c else "[unconditional] ", "", act, (" " + arg) if arg else "")
            how = how.replace("  ", " ")
            rows.append((name, grp, ln, kind_, how, act))
        j += 1
    return rows


def strip_text(text):
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    lines = text.split("\n")
    skip = directive_lines("\n".join(lines))
    return "\n".join("" if (i + 1) in skip else l for i, l in enumerate(lines))


def run(ci, srcdir, tag, rel, suffix):
    rows = []
    selfc = []
    files = sorted(glob.glob(os.path.join(srcdir, "*.c")) + glob.glob(os.path.join(srcdir, "*.h")))
    if not files:
        die("no .c/.h files in %s" % srcdir)
    for f in files:
        if time.time() - T0 > TOTAL_S:
            die("total time limit")
        t1 = time.time()
        grp = os.path.basename(f)
        text = open(f, encoding="utf-8", errors="replace").read()
        toks = tokens_of(ci, f, text)
        if time.time() - t1 > PER_FILE_S:
            die("time limit on %s" % f)
        frows = []
        for nm, a, b in functions(toks):
            frows += scan(toks, nm, a, b, rel, grp)
        # self-check: second way, regex over stripped text, function-body sites only
        st = strip_text(text)
        # remove everything outside function bodies by brace walk on text is what the token walk does; instead
        # count over the whole stripped text and compare against token counts for the whole file
        c_ret = len(re.findall(r"\breturn\s*-\s*E[A-Z0-9]+", st))
        c_log = len(re.findall(r"\b(?:ERROR|WARNING)\s*\(", st))
        t_ret = sum(1 for k in range(len(toks) - 2) if toks[k][0] == "return" and toks[k + 1][0] == "-" and re.fullmatch(r"E[A-Z0-9]+", toks[k + 2][0]))
        t_log = sum(1 for k in range(len(toks) - 1) if toks[k][0] in ("ERROR", "WARNING") and toks[k + 1][0] == "(")
        w_ret = sum(1 for r in frows if r[5].startswith("return -"))
        w_log = sum(1 for r in frows if r[5] in ("ERROR", "WARNING"))
        ok = (c_ret == t_ret == w_ret) and (c_log == t_log == w_log)
        selfc.append((grp, c_ret, w_ret, c_log, w_log, ok))
        for (nm, g, ln, kind, how, act) in frows:
            rows.append((nm, g, ln, kind, how, f))
    return rows, selfc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--linux-tag", default="v7.3")
    ap.add_argument("--at-tag", default=None)
    a = ap.parse_args()
    tag = a.linux_tag
    at = ""
    if a.at_tag:
        m = {}
        for part in a.at_tag.split(","):
            if "=" in part:
                k, v = part.split("=", 1)
                m[k] = v
            else:
                m["linux"] = part
        if "linux" in m:
            tag = m["linux"]
            at = "@" + tag
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    ci = load_clang()
    root = os.path.join(os.path.expanduser(a.src_root), "linux", tag)
    srcdir = os.path.join(root, "fs", "squashfs")
    header = "item\tgroup\tvalue\tkey\tref\thow\tnotes\n"
    if not os.path.isdir(srcdir):
        if vkey(tag) < vkey(REQUIRED_FROM):
            with open(a.out, "w", encoding="utf-8", newline="\n") as o:
                o.write(header)
                o.write("fs/squashfs\tnot-present\t-\tfs/squashfs|not-present|-\tlinux:fs/squashfs\tnot present at %s\t\n" % tag)
            print("not present at %s" % tag)
            return 0
        die("missing input %s" % srcdir)
    rows, selfc = run(ci, srcdir, tag, "", "")
    out = []
    seen = {}
    for nm, g, ln, kind, how, f in rows:
        v = str(ln)
        key = "%s|%s|%s" % (nm, g, v)
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            v = "%d#%d" % (ln, seen[key])
            key = "%s|%s|%s" % (nm, g, v)
        ref = "linux:fs/squashfs/%s:%d %s%s" % (g, ln, nm, at)
        how = how.replace("\t", " ")
        out.append((g, nm, ln, "\t".join([nm, g, v, key, ref, how, kind])))
    out.sort(key=lambda r: (r[0], r[2], r[1]))
    with open(a.out, "w", encoding="utf-8", newline="\n") as o:
        o.write(header)
        for r in out:
            o.write(r[3] + "\n")
    bad = [s for s in selfc if not s[5]]
    tot = (sum(s[1] for s in selfc), sum(s[2] for s in selfc), sum(s[3] for s in selfc), sum(s[4] for s in selfc))
    print("rows=%d files=%d return-E regex/walk=%d/%d log regex/walk=%d/%d" % ((len(out), len(selfc)) + tot))
    if bad:
        for s in bad:
            sys.stderr.write("self-check MISMATCH %s return-E %d vs %d, log %d vs %d\n" % s[:5])
        return 1
    print("self-check ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
