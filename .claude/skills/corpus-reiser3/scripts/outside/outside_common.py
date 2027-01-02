"""Shared driver of the three outside readers: arguments, walk, output.

Output: "OK|ERR <type> <size> <sha256, - or error text> <path>" per object, sorted by the
path's bytes; type f d l c b p s or ? (unknown); spaces in error texts become "_".
Then "<reader> <version>: N objects, E errors[, label=... uuid=...]".
Exit 0: all read. 1: volume refused. 2: errors, --limit or time limit. 64: usage.
"""
import argparse, hashlib, re, subprocess, sys, time

TIME_LIMIT = 58.0
MAX_DEPTH = 300


def esc(b):
    return "".join(chr(c) if 32 <= c < 127 and c != 92 else "\\x%02x" % c for c in b)


def unesc(b):
    return re.sub(rb"\\x([0-9a-fA-F]{2})", lambda m: bytes([int(m[1], 16)]), b)


def word(s):
    return "_".join(s.split()) or "-"


class Refused(Exception):
    pass


class Timeout(Exception):
    pass


class Result:
    def __init__(self, ok, typ, size=None, sha="-"):
        self.ok, self.type, self.size, self.sha = ok, typ, size, sha


class Reader:
    """Base. Tokens are whatever list() returns; root is the root folder's token."""
    name = "reader"
    root = b"/"
    version = ""
    label = uuid = None
    deadline = 0.0

    def remaining(self):
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise Timeout()
        return left

    def open(self, image):
        raise NotImplementedError

    def list_dirs(self, tokens):
        """-> per token ([(name, token)], error or None)"""
        raise NotImplementedError

    def read(self, tokens):
        """-> per token a Result"""
        raise NotImplementedError

    def path_token(self, path):
        return path


def walk(reader, limit, out, errors, counts):
    """Fills out, errors and counts = [files read, files seen], which keep what was done at a timeout."""
    level = [(b"", reader.root)]
    seen = {reader.root}
    depth = 0
    while level and depth <= MAX_DEPTH:
        listed = reader.list_dirs([t for _, t in level])
        entries = []
        for (dpath, _), (ents, err) in zip(level, listed):
            if err:
                errors.append((dpath or b"/", Result(False, "d", None, word(err))))
            for name, tok in ents:
                if name not in (b".", b".."):
                    entries.append((dpath + b"/" + name, tok))
        entries.sort(key=lambda e: e[0])
        if limit is not None:
            dirs = [e for e in entries if reader.is_dir(e[1])]
            files = [e for e in entries if not reader.is_dir(e[1])]
            counts[1] += len(files)
            files = files[:max(0, limit - counts[0])]
            counts[0] += len(files)
            entries = dirs + files
        level = []
        for (path, tok), res in zip(entries, reader.read([t for _, t in entries])):
            key = path
            while key in out:  # the same name twice in one folder
                key += b"\0"
            out[key] = (path, res)
            if res.type == "d" and res.ok:
                if tok in seen:
                    errors.append((path, Result(False, "d", None, "folder_seen_twice")))
                else:
                    seen.add(tok)
                    level.append((path, tok))
        depth += 1
    if level:
        errors.append((level[0][0], Result(False, "d", None, "too_deep")))


def main(reader, default_limit=None):
    ap = argparse.ArgumentParser(prog=reader.name)
    ap.add_argument("image")
    ap.add_argument("--paths", help="file with one path per line, \\xNN escapes as in the output")
    if default_limit is not None:
        ap.add_argument("--limit", type=int, default=default_limit,
                        help="files read at most (default %(default)s); 0: no limit")
    args = ap.parse_args()
    limit = getattr(args, "limit", None) or None
    reader.deadline = time.monotonic() + TIME_LIMIT
    rows, out, errs, counts, timed_out = [], {}, [], [0, 0], False
    try:
        reader.open(args.image)
        if args.paths:
            with open(args.paths, "rb") as f:
                paths = [unesc(l) for l in f.read().split(b"\n") if l]
            paths = sorted(p if p.startswith(b"/") else b"/" + p for p in paths)
            rows = list(zip(paths, reader.read([reader.path_token(p) for p in paths])))
        else:
            walk(reader, limit, out, errs, counts)
    except Refused as e:
        print("REFUSED %s" % e)
        return 1
    except (Timeout, subprocess.TimeoutExpired):
        timed_out = True
    rows = sorted(rows + [out[k] for k in sorted(out)] + errs, key=lambda r: r[0])
    errors = 0
    for path, r in rows:
        errors += not r.ok
        print("%s %s %s %s %s" % ("OK" if r.ok else "ERR", r.type,
                                  "-" if r.size is None else r.size, r.sha, esc(path)))
    limited = limit is not None and counts[1] > counts[0]
    if limited:
        print("LIMIT %s: only the first %d of %d files read (--limit %d)" % (reader.name, counts[0], counts[1], limit))
    if timed_out:
        print("TIMEOUT %s: stopped at the %d s limit, the listing above is not complete" % (reader.name, TIME_LIMIT))
    extra = ""
    if reader.label is not None:
        extra += ", label=%s" % esc(reader.label)
    if reader.uuid is not None:
        extra += " uuid=%s" % reader.uuid
    print("%s %s: %d objects, %d errors%s" % (reader.name, reader.version, len(rows), errors, extra))
    return 2 if errors or limited or timed_out else 0


def sha(data):
    return hashlib.sha256(data).hexdigest()


class HelperReader(Reader):
    """A compiled helper: requests "l|r <hex token>" on stdin; per request it answers
    "N <hexname> <hextoken>"*, "D <len>\\n<bytes>"?, "R <ok> <type> <size|-> <hexerror|->", "E".
    Its first record is "M ok <hexversion> <hexlabel|-> <hexuuid|->" or "M refused <hexmessage>"."""
    binary = None

    def run(self, requests):
        inp = b"".join(c + b" " + t.hex().encode() + b"\n" for c, t in requests)
        p = subprocess.run([self.binary, self.image], input=inp, capture_output=True,
                           timeout=self.remaining())
        buf, pos = p.stdout, 0

        def line():
            nonlocal pos
            end = buf.index(b"\n", pos)
            l, pos = buf[pos:end], end + 1
            return l.split(b" ")

        def unhex(x):
            return b"" if x == b"-" else bytes.fromhex(x.decode())

        try:
            m = line()
            if m[1] == b"refused":
                raise Refused(unhex(m[2]).decode("latin-1"))
            self.version = unhex(m[2]).decode("latin-1") or self.version
            if m[3] != b"-" or m[4] != b"-":
                self.label = unhex(m[3])
                self.uuid = unhex(m[4]).decode() or "-"
            answers = []
            for _ in requests:
                names, data, res = [], None, None
                while True:
                    f = line()
                    if f[0] == b"E":
                        break
                    if f[0] == b"N":
                        names.append((unhex(f[1]), unhex(f[2])))
                    elif f[0] == b"D":
                        n = int(f[1])
                        data, pos = buf[pos:pos + n], pos + n
                    elif f[0] == b"R":
                        res = f
                answers.append((names, data, res))
        except ValueError:
            raise Refused("helper %s ended early, status %d: %s" % (self.binary, p.returncode, p.stderr[-200:]))
        return answers

    def open(self, image):
        self.image = image
        self.run([])

    def list_dirs(self, tokens):
        out = []
        for names, _, res in self.run([(b"l", t) for t in tokens]):
            err = None
            if res is None or res[1] != b"1":
                err = bytes.fromhex(res[4].decode()).decode("latin-1") if res else "no_answer"
            if self.tokens_are_paths:
                names = [(n, tok) for n, tok in names]
            out.append((names, err))
        return out

    def read(self, tokens):
        out = []
        for _, data, res in self.run([(b"r", t) for t in tokens]):
            if res is None:
                out.append(Result(False, "?", None, "no_answer"))
                continue
            ok, typ = res[1] == b"1", res[2].decode()
            size = None if res[3] == b"-" else int(res[3])
            digest = "-"
            if not ok:
                digest = word(bytes.fromhex(res[4].decode()).decode("latin-1"))
            elif data is not None:
                digest = sha(data)
            out.append(Result(ok, typ, size, digest))
        return out

    tokens_are_paths = False
