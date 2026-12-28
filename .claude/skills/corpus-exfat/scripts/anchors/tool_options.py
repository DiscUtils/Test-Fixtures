#!/usr/bin/env python
"""Extract the options of the exFAT tools (exfatprogs, relan exfat) into tool-options.tsv.

Run: python tool_options.py --src-root <CORPUS_SRC> --out-dir <lists/recipe> [--at-tag exfatprogs=T,exfat=T]
Needs: git and the source checkouts <src-root>/<name>/<pinned tag>. Reads another tag with `git show`
(never fetches: GIT_NO_LAZY_FETCH=1). Exit non-zero on a missing input, a failed parse or a self-check mismatch.
"""
import argparse, os, re, subprocess, sys

PINNED = {"linux": "v7.3", "exfatprogs": "1.4.5", "exfat": "v1.4.0"}
HEADER = "item\tgroup\tvalue\tkey\tref\thow\tnotes"


def die(msg):
    sys.exit("ERROR: " + msg)


class Src:
    def __init__(self, root, at_tag):
        self.root, self.tags = root, dict(PINNED)
        for part in filter(None, (at_tag or "").split(",")):
            name, _, tag = part.partition("=")
            if name not in self.tags or not tag:
                die("bad --at-tag " + part)
            self.tags[name] = tag

    def read(self, name, path):
        """Text of a file at the chosen tag, or None if the tree of that tag has no such file."""
        tag = self.tags[name]
        direct = os.path.join(self.root, name, tag, path)
        if os.path.isfile(direct):
            return open(direct, encoding="utf-8", errors="replace").read()
        repo = os.path.join(self.root, name, PINNED[name])
        env = dict(os.environ, GIT_NO_LAZY_FETCH="1")

        def git(*a):
            return subprocess.run(["git", "-C", repo, *a], capture_output=True, env=env,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

        tree = git("ls-tree", "--name-only", tag, "--", path)
        if tree.returncode:
            die(f"{name}: cannot list tag {tag}")
        if not tree.stdout.strip():
            return None
        blob = git("show", f"{tag}:{path}")
        if blob.returncode:
            die(f"{name}:{path} at {tag}: blob not in the local checkout")
        return blob.stdout.decode("utf-8", "replace")

    def required(self, name, path, what):
        text = self.read(name, path)
        if text is None:
            if self.tags[name] == PINNED[name]:
                die(f"{name}:{path} missing ({what})")
        return text


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def row(item, group, value, ref, how, notes):
    return "\t".join([item, group, value, f"{item}|{group}|{value}", ref, how, notes.replace("\t", " ")])


def write(path, rows):
    keys = [r.split("\t")[3] for r in rows]
    dup = {k for k in keys if keys.count(k) > 1}
    if dup:
        die("duplicate keys: " + ", ".join(sorted(dup)))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join([HEADER, *rows]) + "\n")


# item, source, path (every tool here is required at its pinned tag)
TOOLS = [
    ("mkfs.exfat", "exfatprogs", "mkfs/mkfs.c"),
    ("fsck.exfat", "exfatprogs", "fsck/fsck.c"),
    ("tune.exfat", "exfatprogs", "tune/tune.c"),
    ("exfatlabel", "exfatprogs", "label/label.c"),
    ("dump.exfat", "exfatprogs", "dump/dump.c"),
    ("exfat2img", "exfatprogs", "exfat2img/exfat2img.c"),
    ("defrag.exfat", "exfatprogs", "defrag/defrag.c"),
    ("mkexfatfs", "exfat", "mkfs/main.c"),
    ("exfatfsck", "exfat", "fsck/main.c"),
    ("exfatlabel-relan", "exfat", "label/main.c"),
    ("exfatattrib", "exfat", "attrib/main.c"),
    ("dumpexfat", "exfat", "dump/main.c"),
    ("mount.exfat-fuse", "exfat", "fuse/main.c"),
]

# Defaults and limits read in the code at the pinned tags.
NOTES = {
    ("mkfs.exfat", "-L"): "volume label; default none; UTF-16 encoded, max 11 units (VOLUME_LABEL_MAX_LEN)",
    ("mkfs.exfat", "-n"): "backward-compatible alias of -L",
    ("mkfs.exfat", "-U"): "volume GUID entry; default none; empty argument ignored",
    ("mkfs.exfat", "-i"): "u32, decimal or 0x hex; default from CLOCK_REALTIME (tv_nsec<<12|tv_sec)",
    ("mkfs.exfat", "--disk-guid"): "GPT disk GUID; only used with a GPT table",
    ("mkfs.exfat", "--part-guid"): "GPT partition GUID; only used with a GPT table",
    ("mkfs.exfat", "-s"): "sector size, K suffix; power of 2, help says 512..4096; default device sector size, else 512",
    ("mkfs.exfat", "-c"): "cluster size, K/M suffix; power of 2, max 32 MiB, >= sector size; default by volume size: <7 MiB 512, <=256 MiB 4 KiB, <=32 GiB 32 KiB, else 128 KiB",
    ("mkfs.exfat", "-b"): "boundary alignment, K/M suffix; power of 2; default 1 MiB",
    ("mkfs.exfat", "--upcase"): "up-case table from a binary file, written as is; default built-in table",
    ("mkfs.exfat", "--bootcode-msg"): "message of the MBR boot code; long text truncated silently",
    ("mkfs.exfat", "--pack-bitmap"): "move bitmap to end just before the boundary if the FAT segment has room; default off",
    ("mkfs.exfat", "-f"): "full format (zero the device); default quick",
    ("mkfs.exfat", "-F"): "overwrite a foreign signature (guard applies on a terminal only); default off",
    ("mkfs.exfat", "-C"): "read back and verify written metadata; default off (manpage calls the long form --verify-written, code has --check-written)",
    ("mkfs.exfat", "-K"): "no discard; default discards",
    ("mkfs.exfat", "-P"): "partition table auto|none|mbr|gpt; default auto; short form takes the argument, the long table says --partition-table takes none",
    ("fsck.exfat", "-r"): "repair by asking; only one of -r -y -n -a/-p; not with -P",
    ("fsck.exfat", "-y"): "repair, answer yes",
    ("fsck.exfat", "-n"): "check only; also the default when no repair option is given",
    ("fsck.exfat", "-p"): "automatic repair",
    ("fsck.exfat", "-a"): "same as -p",
    ("fsck.exfat", "-b"): "ignore a bad file system name; needs a writing repair mode, not with --put-mbr/--clear-mbr",
    ("fsck.exfat", "-s"): "rescue orphan clusters into LOST+FOUND files; needs a writing repair mode",
    ("fsck.exfat", "-P"): "progress bar",
    ("fsck.exfat", "--put-mbr"): "add a whole-device MBR partition entry where needed",
    ("fsck.exfat", "--clear-mbr"): "remove MBR partition entries; needs -r, -y or -a",
    ("fsck.exfat", "-v"): "more verbose, repeatable",
    ("tune.exfat", "-l"): "print volume label",
    ("tune.exfat", "-L"): "set volume label",
    ("tune.exfat", "-u"): "print volume GUID",
    ("tune.exfat", "-U"): "set volume GUID; empty argument ignored",
    ("tune.exfat", "-i"): "print volume serial",
    ("tune.exfat", "-I"): "set volume serial, u32 (> UINT_MAX rejected)",
    ("exfatlabel", "-i"): "serial mode: get (device only) or set (device and value, u32) the volume serial",
    ("dump.exfat", "-d"): "show the entry set of a path",
    ("dump.exfat", "-s"): "scan a directory",
    ("dump.exfat", "-r"): "recursive scan",
    ("dump.exfat", "-c"): "show cluster chain",
    ("exfat2img", "-o"): "destination image file (or second operand); device operand '-' restores from stdin",
    ("defrag.exfat", "-f"): "skip the fsck warning prompt",
    ("defrag.exfat", "-a"): "assess fragmentation only",
    ("mkexfatfs", "-i"): "volume serial, hex (strtol 16); 0 or absent: derived from gettimeofday",
    ("mkexfatfs", "-n"): "volume label, converted to UTF-16; max EXFAT_ENAME_MAX units; default none",
    ("mkexfatfs", "-p"): "partition first sector (decimal); default 0",
    ("mkexfatfs", "-s"): "sectors per cluster, power of 2; default <256 MiB 4 KiB, <32 GiB 32 KiB, else >=128 KiB; rejected if clusters exceed EXFAT_LAST_DATA_CLUSTER; sector size fixed at 512",
    ("exfatfsck", "-a"): "repair=2 (same as -p, -y)",
    ("exfatfsck", "-p"): "repair=2",
    ("exfatfsck", "-y"): "repair=2",
    ("exfatfsck", "-n"): "repair=0,ro",
    ("exfatattrib", "-d"): "device or image (mandatory), file path is the operand",
    ("exfatattrib", "-r"): "set read-only",
    ("exfatattrib", "-R"): "clear read-only",
    ("exfatattrib", "-i"): "set hidden",
    ("exfatattrib", "-I"): "clear hidden",
    ("exfatattrib", "-s"): "set system",
    ("exfatattrib", "-S"): "clear system",
    ("exfatattrib", "-a"): "set archive",
    ("exfatattrib", "-A"): "clear archive",
    ("dumpexfat", "-s"): "super block only",
    ("dumpexfat", "-u"): "list used sectors",
    ("dumpexfat", "-f"): "fragments of one file",
    ("mount.exfat-fuse", "-d"): "FUSE debug",
    ("mount.exfat-fuse", "-n"): "accepted and ignored",
    ("mount.exfat-fuse", "-o"): "mount options (see mount-options.tsv); default ro_fallback",
    ("mount.exfat-fuse", "-v"): "accepted and ignored",
}

# Non-option operands that set something (matched by a text that must be in the source).
POSITIONAL = [
    ("exfatlabel", "exfatprogs", "label/label.c", "flags = EXFAT_SET_VOLUME_LABEL", "LABEL",
     "operand after the device: set the label; without it the label is printed"),
    ("exfatlabel-relan", "exfat", "label/main.c", "exfat_set_label(", "LABEL",
     "operand after the device: set the label; without it the label is printed"),
]

LONG_RE = re.compile(r'\{\s*"([^"]*)"\s*,\s*(\w+)\s*,\s*[^,]*,\s*(\'(?:\\.|[^\'])\'|\w+)\s*\}')
GETOPT_RE = re.compile(r'getopt(?:_long)?\s*\(\s*argc\s*,\s*argv\s*,\s*"([^"]*)"')


def extract(item, source, path, text, pinned):
    rows, check = [], []
    m = GETOPT_RE.search(text)
    if not m:
        if 'strcmp(*pp, "-V")' not in text:
            die(f"{item}: no getopt call")
        pos = text.index('strcmp(*pp, "-V")')
        rows.append(row(item, "option", "-V", f"{source}:{path}:{line_of(text, pos)}", "getopt",
                        "version; matched by strcmp, no getopt"))
        return rows, 1, len(re.findall(r'strcmp\([^)]*"-\w"\)', text))
    short = re.findall(r'(\w)(:?)', m.group(1))
    after = text[m.end():]
    table = re.search(r'struct option \w+\[\]\s*=\s*\{(.*?)\n\};', text, re.S)
    longs = []
    if "getopt_long" in m.group(0):
        if not table:
            die(f"{item}: no long option table")
        for e in LONG_RE.finditer(table.group(1)):
            longs.append((e.group(1), e.group(2), e.group(3), line_of(text, table.start(1) + e.start())))
        second = len(re.findall(r'^\s*\{\s*"', table.group(1), re.M))
        if second != len(longs):
            die(f"{item}: long table {len(longs)} parsed, {second} by line scan")

    def add(value, lineno, long_name, takes):
        parts = []
        if long_name:
            parts.append("long --" + long_name)
        parts.append("takes argument" if takes else "no argument")
        if pinned and (item, value) in NOTES:
            parts.append(NOTES[(item, value)])
        if len(value) == 2 and not re.search(r"case '%s':" % value[1], after):
            parts.append("in the getopt string without a case: ends in usage")
        rows.append(row(item, "option", value, f"{source}:{path}:{lineno}", "getopt", "; ".join(parts)))

    getopt_line = line_of(text, m.start())
    used = set()
    for char, colon in short:
        lg = next((l for l in longs if l[2] == f"'{char}'" and l[0] != "?"), None)
        if lg:
            used.add(lg[0])
        case = re.search(r"case '%s':" % char, after)
        lineno = lg[3] if lg else line_of(text, m.end() + case.start()) if case else getopt_line
        add("-" + char, lineno, lg[0] if lg else "", bool(colon))
    for name, arg, val, lineno in longs:
        if name != "?" and name not in used:
            value = "-" + val.strip("'") if val.startswith("'") else "--" + name
            if any(r.split("\t")[2] == value for r in rows):
                value = "--" + name
            add(value, lineno, name, arg == "required_argument")
    # self-check: every option case in main's switch is a listed option
    end = re.search(r"\n\}", after)
    cases = set(re.findall(r"case '(\w)':", after[:end.start()] if end else after))
    listed = {r.split("\t")[2][1:] for r in rows if len(r.split("\t")[2]) == 2}
    if cases - listed:
        die(f"{item}: cases without a listed option: {sorted(cases - listed)}")
    return rows, len(rows), len(short) + sum(1 for l in longs if l[0] != "?" and l[0] not in used)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--at-tag")
    a = ap.parse_args()
    src = Src(a.src_root, a.at_tag)
    rows, n1, n2 = [], 0, 0
    for item, source, path in TOOLS:
        text = src.required(source, path, item)
        if text is None:
            rows.append(row(item, "absent", f"not present at {src.tags[source]}", f"{source}:{path}:0", "getopt", ""))
            continue
        pinned = src.tags[source] == PINNED[source]
        r, c1, c2 = extract(item, source, path, text, pinned)
        rows += r
        n1, n2 = n1 + c1, n2 + c2
        for it, s, p, needle, value, note in POSITIONAL:
            if it == item:
                pos = text.find(needle)
                if pos >= 0:
                    rows.append(row(item, "operand", value, f"{s}:{p}:{line_of(text, pos)}", "getopt", note))
                elif pinned:
                    die(f"{item}: operand {value} not found")
    if n1 != n2:
        die(f"self-check: {n1} options vs {n2} counted")
    write(os.path.join(a.out_dir, "tool-options.tsv"), rows)
    print(f"tool-options.tsv: {len(rows)} rows; self-check {n1}={n2}")


if __name__ == "__main__":
    main()
