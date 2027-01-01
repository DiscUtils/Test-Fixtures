"""Text scan of C sources: comment-free lines, function spans, one site per controlling condition. Used by the two
list extractors beside it (not run alone)."""
import re, sys

def die(msg):
    sys.exit("ERROR: " + msg)

def nocomment(t):
    rx = r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|/\*.*?\*/|//[^\n]*'
    return re.sub(rx, lambda m: m.group() if m.group()[0] in "\"'" else "\n" * m.group().count("\n"), t, flags=re.S)

def read(root, tree, tag, path):
    f = root / tree / tag / path
    if not f.is_file():
        die(f"missing {f}")
    return nocomment(f.read_text("utf-8", "replace")).split("\n")

KEYWORDS = {"if", "for", "while", "switch", "return", "sizeof", "defined"}

def functions(lines):
    """line index -> name of the function whose body holds it (a body opens with '{' in column 0)."""
    out, name, cand, inside = {}, "", "", False
    for i, l in enumerate(lines):
        if not inside:
            m = re.match(r"^(?:[A-Za-z_][\w\s\*]*?[\s\*])?\*?([A-Za-z_]\w*)\s*\(", l)
            if m and m.group(1) not in KEYWORDS:
                cand = m.group(1)
            if l.startswith("{") or (re.match(r"^\w.*\)\s*\{\s*$", l) and cand):
                inside, name = True, cand
        else:
            if l.startswith("}"):
                inside, name, cand = False, "", ""
                continue
            out[i] = name
    return out

def indent(l):
    return len(l.expandtabs(8)) - len(l.expandtabs(8).lstrip())

def statement(lines, i):
    """The statement starting at line i, joined, up to balanced parentheses and ';' or '{'."""
    s, j = "", i
    while j < len(lines) and j < i + 14:
        s += " " + lines[j].strip()
        bare = re.sub(r'"(?:\\.|[^"\\])*"', '""', s)
        if bare.count("(") == bare.count(")") and re.search(r"(;|\{|\)|:|else)\s*$", bare):
            if not re.search(r"(&&|\|\|)\s*$", bare):
                break
        j += 1
    return s.strip(), j

def controller(lines, i, fn):
    """Nearest less indented if/else/case/loop line above i inside the same function."""
    ind = indent(lines[i])
    for k in range(i - 1, -1, -1):
        if fn.get(k) != fn.get(i):
            break
        l = lines[k]
        if not l.strip() or l.strip() == "{" or l.lstrip().startswith("#") or indent(l) >= ind:
            continue
        if re.match(r"\s*(\}\s*)?(else\s+)?(if|switch|while|for)\b|\s*(\}\s*)?else\b|\s*(case\b|default\s*:)", l):
            return k
        ind = indent(l)
        if re.search(r"(&&|\|\||\(|,)\s*$", lines[k - 1]) or re.match(r"\s*[\w&!(]", l) and re.search(r"\)\s*\{?\s*$", l):
            # continuation line of a multi-line condition
            for h in range(k, max(k - 8, -1), -1):
                if re.match(r"\s*(\}\s*)?(else\s+)?(if|while|for)\b", lines[h]):
                    return h
    return None

def strings(s):
    return "".join(re.findall(r'"((?:\\.|[^"\\])*)"', s))

def owner(lines, i, fn):
    """The condition line of a hit: itself for a one-line 'if (..) action', else the controlling line."""
    if re.match(r"\s*(else\s+)?if\s*\(.*\)\s*(return\b|res\s*=|ABORT|LEAVE)", lines[i]):
        return i
    return controller(lines, i, fn)


def sites(lines, hit):
    """Yields (function, first hit line, condition line or None, [statements]) grouped by controlling condition."""
    fn, groups = functions(lines), {}
    for i, l in enumerate(lines):
        if i in fn and re.search(hit, l) and not l.lstrip().startswith("#"):
            c = owner(lines, i, fn)
            key = (fn[i], c if c is not None else -i - 1)
            groups.setdefault(key, []).append(i)
    for (name, c), idx in sorted(groups.items(), key=lambda g: g[1][0]):
        sts, done = [], -1
        for i in idx:
            if i > done:
                s, done = statement(lines, i)
                sts.append(s)
        yield name, idx[0], (c if c >= 0 else None), sts
