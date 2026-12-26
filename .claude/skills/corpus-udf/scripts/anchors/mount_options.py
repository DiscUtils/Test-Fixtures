#!/usr/bin/env python3
"""UDF anchor list: mount options (lists/recipe/mount-options.tsv).
Groups: linux:<option> (item=option name, value = argument kind), netbsd:<field> / netbsd:UDFMNT_* rows.
  linux fs/udf/super.c: v7.3 fs_parameter_spec table (fsparam_flag/_flag_no/_u32/_string("name", Opt_x)); older trees
  (match_table_t tokens {Opt_x, "name=%u"}) are read too. Required from linux v2.6.12.
  netbsd: sys/fs/udf/udf_mount.h (struct udf_args fields = mount arguments; UDFMNT_* flags). NOTE: the userland mount_udf source
  is not in the pinned NetBSD sources, so its option letters are not listed.
Run: python mount_options.py --out OUT.tsv [--src-root DIR] [--at-tag linux=TAG[,src=TAG]]
Needs: Python 3.8+. Exit: 0 ok, 1 usage, 2 missing input, 3 parse failure, 4 self-check mismatch.
Self-check: table rows vs the distinct Opt_* names of the enum (minus Opt_err, and Opt_noadinicb when the table has fsparam_flag_no);
UDFMNT_ flags vs a plain count of '#define UDFMNT_' lines.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from recipe_common import *

RF = {"linux": (2, 6, 12)}
KIND = {"flag": "flag", "flag_no": "flag (also no<name>)", "u32": "u32", "string": "string"}
SUPER = "fs/udf/super.c"


def main(a, src, tags):
    R = Rows()
    t, note = src.read("linux", SUPER, RF)
    if t is None:
        R.absent("mount-option", "linux:", note)
        return R, "not present at tag"
    t = strip_comments(t)
    n = 0
    spec = re.findall(r'fsparam_(\w+)\s*\(\s*"(\w+)"\s*,\s*(Opt_\w+)\s*\)', t)
    if spec:
        for kind, name, opt in spec:
            m = re.search(r'fsparam_\w+\s*\(\s*"%s"' % name, t)
            R.add(name, f"linux:{name}", KIND.get(kind, kind), f"linux:{SUPER}:{line_of(t, m.start())}", "table",
                  f"{opt}; fsparam_{kind}" + ("; also no" + name if kind == "flag_no" else ""))
            n += 1
    else:
        tm = re.search(r"match_table_t\s+tokens\s*=\s*\{(.*?)\};", t, re.S)
        if not tm:
            raise Fail(3, "no fs_parameter_spec and no tokens table in " + SUPER)
        for m in re.finditer(r'\{\s*(Opt_\w+)\s*,\s*"([^"]*)"\s*\}', tm.group(1)):
            opt, pat = m.groups()
            nm, _, fmt = pat.partition("=")
            kind = {"%u": "u32", "%o": "octal", "%s": "string", "": "flag"}.get(fmt, fmt or "flag")
            R.add(nm, f"linux:{nm}", kind, f"linux:{SUPER}:{line_of(t, tm.start(1) + m.start())}", "table", f"{opt}; token '{pat}'")
            n += 1
    em = re.search(r"enum\s*\{([^}]*Opt_[^}]*)\}", t)
    if not em:
        raise Fail(3, "no Opt_ enum")
    enum = {x for x in re.findall(r"Opt_\w+", em.group(1)) if x != "Opt_err"}
    cases = set(re.findall(r"case\s+(Opt_\w+)\s*:", t)) - {"Opt_err"}
    if spec and any(k == "flag_no" for k, _, _ in spec):
        enum -= {"Opt_noadinicb"}
    c1, c2 = n, len(enum)
    h, _ = src.read("src", "sys/fs/udf/udf_mount.h")
    h = strip_comments(h)
    sm = re.search(r"struct\s+udf_args\s*\{(.*?)\n\};", h, re.S)
    if not sm:
        raise Fail(3, "struct udf_args not found")
    nb = 0
    for m in re.finditer(r"^\s*([\w ]+?)\s+\*?(\w+)(\[\d+\])?;", sm.group(1), re.M):
        ty, nm = m.group(1).strip(), m.group(2)
        R.add("udf_args", f"netbsd:{nm}", ty, f"src:sys/fs/udf/udf_mount.h:{line_of(h, sm.start(1) + m.start())}", "table",
              "mount argument field of struct udf_args")
        nb += 1
    fl = 0
    for m in re.finditer(r"#define\s+(UDFMNT_\w+)\s+(0x[0-9a-fA-F]+)", h):
        if m.group(1) == "UDFMNT_VERSION":
            continue
        R.add("udfmflags", f"netbsd:{m.group(1)}", m.group(2), f"src:sys/fs/udf/udf_mount.h:{line_of(h, m.start())}", "define", "udfmflags bit")
        fl += 1
    fl2 = len(re.findall(r"#define\s+UDFMNT_(?!VERSION)\w+\s+0x", h))
    msg = (f"mount-options rows={len(R.rows)} linux={n} netbsd-args={nb} netbsd-flags={fl}; "
           f"selfcheck linux table {c1} vs enum {c2} (case labels {len(cases)}); flags {fl} vs {fl2}")
    if c1 != c2 or fl != fl2:
        raise Fail(4, "SELF-CHECK MISMATCH " + msg)
    return R, msg


if __name__ == "__main__":
    sys.exit(run(main, __doc__))
