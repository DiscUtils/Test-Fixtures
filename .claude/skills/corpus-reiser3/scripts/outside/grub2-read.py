#!/usr/bin/env python3
"""Reads a ReiserFS volume with GRUB 2's own driver (grub-fstest). No log replay, no attributes.

Types are only d and f: "ls" does not tell symlinks or special files apart, and a symlink is
followed, so it shows as f with its target's content (or ERR). Names are printed unescaped by
"ls"; a name holding a newline followed by what looks like a listing line would be split.
"""
import os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from outside_common import Reader, Refused, Result, main, sha, word

FSTEST = next((p for p in ("/opt/corpus/tools/grub-2.14/bin/grub-fstest",
                           "/opt/corpus/tools/grub-common-2.12-1ubuntu7.3/sbin/grub-fstest")
               if os.path.exists(p)), "grub-fstest")
ROW = re.compile(rb"^(DIR {9}|\?{12}|\d+ *) \d{14} (.*)$", re.S)


class Grub2(Reader):
    name = "grub2"

    def __init__(self):
        self.entries = {}  # path -> size column
        self.listed = {}
        self.pool = ThreadPoolExecutor(min(32, (os.cpu_count() or 4)))

    def fstest(self, *args):
        return subprocess.run([FSTEST, self.image, *args], capture_output=True, timeout=self.remaining())

    def open(self, image):
        self.image = os.path.abspath(image)
        self.version = \
            subprocess.run([FSTEST, "--version"], capture_output=True).stdout.decode().split()[-1]
        head = self.fstest("ls", "(loop0)").stdout
        probe = self.fstest("ls", "--", "-la", "(loop0)/")
        if b"Filesystem type reiserfs" not in head or (probe.stderr and not probe.stdout.strip()):
            err = probe.stderr.decode("latin-1").strip() or head.decode("latin-1").strip()
            raise Refused(" ".join(err.split()))
        m = re.search(rb"Label `(.*?)' ", head, re.S)
        self.label = m[1] if m else b""
        m = re.search(rb"UUID ([0-9a-f-]{36})", head)
        self.uuid = m[1].decode() if m else "-"

    def list_one(self, path):
        p = self.fstest("ls", "--", "-la", b"(loop0)" + path.rstrip(b"/") + b"/")
        data = p.stdout
        if data.endswith(b"\n\n"):
            data = data[:-1]
        rows = []
        for line in data[:-1].split(b"\n") if data.strip() else []:
            if ROW.match(line):
                rows.append(line)
            elif rows:
                rows[-1] += b"\n" + line
        ents = []
        for row in rows:
            col, name = ROW.match(row).groups()
            if col.startswith(b"DIR") and name.endswith(b"/"):
                name = name[:-1]  # "ls" appends it to folders
            child = path.rstrip(b"/") + b"/" + name
            self.entries[child] = col.strip()
            ents.append((name, child))
        err = p.stderr.decode("latin-1").strip() or (None if p.returncode == 0 else "status %d" % p.returncode)
        return ents, err

    def list_dirs(self, tokens):
        return list(self.pool.map(self.list_one, tokens))

    def is_dir(self, path):
        return self.entries.get(path) == b"DIR"

    def read_one(self, path):
        col = self.entries.get(path)
        if path == b"/" or col == b"DIR":
            return Result(True, "d")
        if col is None:
            return Result(False, "?", None, "not_listed_in_its_folder")
        size = int(col) if col.isdigit() else None
        p = self.fstest("cat", b"(loop0)" + path)
        if p.returncode or p.stderr:
            msg = p.stderr.decode("latin-1").strip().split("error: ")[-1]
            return Result(False, "f", size, word(msg or "status %d" % p.returncode))
        if size != len(p.stdout):
            return Result(False, "f", size, "read_%d_bytes" % len(p.stdout))
        return Result(True, "f", size, sha(p.stdout))

    def read(self, tokens):
        return list(self.pool.map(self.read_one, tokens))

    def path_token(self, path):
        parent = path.rsplit(b"/", 1)[0] or b"/"
        if path != b"/" and parent not in self.listed:
            self.listed[parent] = self.list_one(parent)
        return path


if __name__ == "__main__":
    sys.exit(main(Grub2(), default_limit=600))
