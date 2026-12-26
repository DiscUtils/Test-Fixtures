#!/usr/bin/env python3
"""Runs the build routes of catalog/squashfs/cases.jsonl and checks the images they leave. See README.md.

Recipes are recipes/<feature>.py; they use only what this file exports: route, not_checkable, and the Ctx each recipe is given.
"""
import argparse
import collections
import contextlib
import ctypes
import fcntl
import glob
import importlib.util
import json
import os
import random
import re
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import traceback
import io

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *['..'] * 5))
sys.path.insert(0, HERE)
sys.modules.setdefault('buildcheck', sys.modules[__name__])     # one registry, also when run as __main__
import sqfs  # noqa: E402

ENV_TSV = '/opt/corpus/env-squashfs.tsv'
SLOTS = [f'/tmp/sqfs-buildcheck.slot{i}' for i in (0, 1)]       # machine-wide: a route holds one while it runs
RUN_PREFIX = '/dev/shm/sqfs-buildcheck.run.'      # tmpfs: ext4 caps the xattrs of a file at about 4 KiB
ROUTE_TIMEOUT = 900
MTIME = 1_000_000_000                                           # the default mtime of made files
REASONS = ('another OS', 'kernel mount', 'huge size', 'special tool build')
TOOLS = {'mksquashfs': 'squashfs-tools', 'sqfstar': 'squashfs-tools', 'unsquashfs': 'squashfs-tools',
         'sqfscat': 'squashfs-tools', 'gensquashfs': 'squashfs-tools-ng', 'tar2sqfs': 'squashfs-tools-ng',
         'rdsquashfs': 'squashfs-tools-ng', 'sqfs2tar': 'squashfs-tools-ng', 'sqfsdiff': 'squashfs-tools-ng'}
WRITERS = ('mksquashfs', 'sqfstar', 'gensquashfs', 'tar2sqfs')
HOST_TOOLS = ('tar', 'setfacl', 'setfattr', 'gcc')              # preparing a source tree, building a libsquashfs program
LONG = {'-F': '--pack-file', '-D': '--pack-dir', '-c': '--compressor', '-X': '--comp-extra', '-j': '--num-jobs',
        '-Q': '--queue-backlog', '-b': '--block-size', '-B': '--dev-block-size', '-d': '--defaults', '-u': '--set-uid',
        '-g': '--set-gid', '-S': '--sort-file', '-A': '--xattr-file', '-k': '--keep-time', '-x': '--keep-xattr',
        '-o': '--one-file-system', '-e': '--exportable', '-T': '--no-tail-packing', '-f': '--force', '-q': '--quiet',
        '-r': '--root-becomes', '-s': '--no-skip', '-E': '--exclude-dir'}
LONG_TAR = {**LONG, '-S': '--no-symlink-retarget', '-x': '--no-xattr', '-k': '--no-keep-time'}

ROUTES, SKIPPED = {}, {}                                        # (case, index) -> function / reason
_loading = None


# ---------------------------------------------------------------- what recipes import

def _register(table, case, index, value):
    if feature_file(case) != _loading:
        raise ValueError(f'{case} belongs in recipes/{feature_file(case)}.py, not in {_loading}.py')
    key = (case, index)
    if key in ROUTES or key in SKIPPED:
        raise ValueError(f'{case} route {index} is registered twice')
    if key not in LIVE:
        raise ValueError(f'{case} has no live route {index}')
    table[key] = value


def route(case, index):
    """Decorator: the function builds and checks route `index` (0-based) of the case's `build`. Stackable."""
    def wrap(f):
        _register(ROUTES, case, index, f)
        return f
    return wrap


def not_checkable(case, index, reason, why):
    """The route cannot be tried here. `reason` is one of REASONS, `why` says what exactly is missing."""
    if reason not in REASONS:
        raise ValueError(f'reason must be one of {REASONS}')
    _register(SKIPPED, case, index, f'{reason}: {why}')


class _Stop(Exception):
    """The route is not made; the failed check is recorded already."""


class _NotCheckable(Exception):
    pass


class RecipeError(Exception):
    pass


Result = collections.namedtuple('Result', 'rc out err argv')
Result.text = property(lambda r: (r.out + r.err).decode(errors='replace'))
Result.tail = property(lambda r: ' / '.join(r.text.strip().splitlines()[-4:])[-500:])


def show(v):
    s = repr(v)
    return s if len(s) <= 240 else f'{s[:150]} ...({len(s)} characters)... {s[-60:]}'


class Ctx:
    """What a recipe gets. Relative paths are inside `ctx.tmp`, a fresh directory that is also the tools' working directory."""

    def __init__(self, key, tmp):
        self.case, self.index = key
        self.record, self.route = RECORDS[self.case], LIVE[key]
        self.tmp, self._prefix = tmp, ''
        self.checks, self.failed, self.notes, self.runs = 0, [], [], []
        self.images, self.edited, self.deviations, self.variants = [], set(), [], []
        self.edited_paths, self.written = set(), []

    # -- reporting

    def check(self, label, expected, actual):
        """Record a check; the route goes on either way. `label` names the statement of the record. Returns whether it holds."""
        self.checks += 1
        if expected == actual and not (isinstance(expected, bool) ^ isinstance(actual, bool)):
            return True
        self.failed.append(f'{self._prefix}{label}: expected {show(expected)}, actual {show(actual)}')
        return False

    def expect(self, label, condition, detail=''):
        """Record a check that is no equality; `detail` holds the actual values."""
        self.checks += 1
        if not condition:
            self.failed.append(f'{self._prefix}{label}: does not hold, actual {detail if isinstance(detail, str) else show(detail)}')
        return bool(condition)

    def need(self, label, expected, actual):
        """check(), and end the route (not-made) when it fails: for what the rest of the recipe relies on."""
        if not self.check(label, expected, actual):
            raise _Stop

    def fail(self, text):
        """End the route as not-made."""
        self.checks += 1
        self.failed.append(self._prefix + text)
        raise _Stop

    def choice(self, text):
        """Say which value was chosen where the record leaves it free."""
        self.notes.append(f'choice: {self._prefix}{text}')

    def unchecked(self, text):
        """Name a statement of the record this step cannot observe (what a mount shows)."""
        self.notes.append(f'unchecked: {self._prefix}{text}')

    def note(self, text):
        self.notes.append(f'note: {self._prefix}{text}')

    def deviation(self, text):
        """The recipe departs from the record's options or edits, and why. Without it a departure is a recipe-error."""
        self.deviations.append(text)
        self.notes.append(f'deviation: {self._prefix}{text}')

    def not_checkable(self, reason, why):
        """End the route as not-checkable (found out while running)."""
        if reason not in REASONS:
            raise RecipeError(f'reason must be one of {REASONS}')
        raise _NotCheckable(f'{reason}: {why}')

    @contextlib.contextmanager
    def variant(self, value):
        """`with ctx.variant('0600'):` one value of the record's variants: a fresh directory, and labels that name the value.
        A tool failure or need() inside ends only this variant."""
        old = self.tmp, self._prefix
        self.variants.append(str(value))
        self.tmp = os.path.join(old[0], f'variant{len(self.variants)}')
        os.mkdir(self.tmp)
        self._prefix = f'[{value}] '
        try:
            yield
        except _Stop:
            pass
        finally:
            self.tmp, self._prefix = old

    # -- sources

    def path(self, rel):
        return os.path.join(os.fsencode(self.tmp), os.fsencode(rel))

    def _made(self, rel, attrs):
        attrs.setdefault('mtime', MTIME)
        self.attrs(rel, **attrs)
        return rel

    def _parent(self, rel):
        p = self.path(rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        return p

    def attrs(self, rel, mode=None, uid=None, gid=None, mtime=None, xattrs=None):
        """Set attributes of an existing object (never through a symlink). A directory's go last: adding a child changes mtime."""
        p = self.path(rel)
        if uid is not None or gid is not None:
            os.lchown(p, -1 if uid is None else uid, -1 if gid is None else gid)
        if mode is not None and not os.path.islink(p):
            os.chmod(p, mode)
        for name, value in (xattrs or {}).items():
            os.setxattr(p, name, value.encode() if isinstance(value, str) else value, follow_symlinks=False)
        if mtime is not None:
            ns = int(mtime * 10 ** 9) if isinstance(mtime, float) else mtime * 10 ** 9
            os.utime(p, ns=(ns, ns), follow_symlinks=False)

    def mkdir(self, rel, **attrs):
        """A directory (parents too), mode 0755; mtime is the present unless given."""
        os.makedirs(self.path(rel), exist_ok=True)
        self.attrs(rel, **{'mode': 0o755, **attrs})
        return rel

    def file(self, rel, data=b'', **attrs):
        """A regular file with these bytes, mode 0644."""
        with open(self._parent(rel), 'wb') as f:
            f.write(data.encode() if isinstance(data, str) else data)
        if os.path.basename(rel) == 'out.sqfs':      # kept for --keep, should the recipe remove it again (a streamed image)
            path = os.fsdecode(self.path(rel))
            with contextlib.suppress(FileNotFoundError):
                os.remove(path + '.written')
            os.link(path, path + '.written')
            self.written.append((path, self._prefix))
        return self._made(rel, {'mode': 0o644, **attrs})

    def sparse(self, rel, size, parts=(), **attrs):
        """A sparse file of `size` bytes with (offset, bytes) parts written."""
        with open(self._parent(rel), 'wb') as f:
            f.truncate(size)
            for off, data in parts:
                f.seek(off)
                f.write(data)
        return self._made(rel, {'mode': 0o644, **attrs})

    def symlink(self, rel, target, **attrs):
        os.symlink(os.fsencode(target), self._parent(rel))
        return self._made(rel, attrs)

    def hardlink(self, rel, existing):
        os.link(self.path(existing), self._parent(rel), follow_symlinks=False)
        return rel

    def node(self, rel, kind, major=0, minor=0, mode=0o644, **attrs):
        """kind: 'fifo', 'socket', 'char' or 'block'."""
        t = {'fifo': stat.S_IFIFO, 'socket': stat.S_IFSOCK, 'char': stat.S_IFCHR, 'block': stat.S_IFBLK}[kind]
        os.mknod(self._parent(rel), t | mode, os.makedev(major, minor))
        return self._made(rel, {'mode': mode, **attrs})

    @staticmethod
    def random(n, seed=0):
        """n incompressible bytes, the same for the same seed."""
        return random.Random(f'buildcheck {seed}').randbytes(n)

    @staticmethod
    def text(n, seed=0):
        """n compressible bytes, distinct per seed."""
        return b''.join(b'%s line %06d\n' % (str(seed).encode(), i) for i in range(n // 12 + 1))[:n]

    @staticmethod
    def member(name, type='file', data=b'', mode=0o644, uid=0, gid=0, mtime=MTIME, link='', major=0, minor=0, xattrs=None, pax=None):
        """A member for tar(): type is file, dir, symlink, hardlink, fifo, char or block."""
        t = tarfile.TarInfo(name)
        t.type = {'file': tarfile.REGTYPE, 'dir': tarfile.DIRTYPE, 'symlink': tarfile.SYMTYPE, 'hardlink': tarfile.LNKTYPE,
                  'fifo': tarfile.FIFOTYPE, 'char': tarfile.CHRTYPE, 'block': tarfile.BLKTYPE}[type]
        t.mode, t.uid, t.gid, t.mtime, t.linkname, t.devmajor, t.devminor = mode, uid, gid, mtime, link, major, minor
        data = data.encode() if isinstance(data, str) else data
        t.size = len(data)
        t.pax_headers = dict(pax or {})
        for k, v in (xattrs or {}).items():
            t.pax_headers['SCHILY.xattr.' + k] = v if isinstance(v, str) else v.decode('utf-8', 'surrogateescape')
        return t, data

    def tar(self, rel, members, format='pax'):
        """A tar archive of member()s, in that order. For an archive of a source tree: ctx.run('tar', ...)."""
        fmt = {'pax': tarfile.PAX_FORMAT, 'gnu': tarfile.GNU_FORMAT, 'ustar': tarfile.USTAR_FORMAT}[format]
        with tarfile.open(self._parent(rel).decode('utf-8', 'surrogateescape'), 'w', format=fmt) as t:
            for m, data in members:
                t.addfile(m, io.BytesIO(data))
        return rel

    # -- tools

    def run(self, tool, *args, stdin=None, ok=(0,), timeout=300, cwd=None, env=None):
        """Run a pinned tool: 'mksquashfs' (4.7.5), 'mksquashfs@4.0', 'mksquashfs@4.1', ... or a HOST_TOOLS name.
        stdin: a file name, or bytes. An exit code outside `ok` ends the route as not-made; ok=None accepts any.
        Returns Result(rc, out, err, argv), with .text and .tail."""
        name, _, version = tool.partition('@')
        if name in TOOLS:
            binary = f'{PINS[TOOLS[name] + (f"@{version}" if version else "")]}/bin/{name}'
        elif name in HOST_TOOLS:
            binary = name
        else:
            raise RecipeError(f'{tool} is no pinned tool')
        argv = [binary] + [a if isinstance(a, bytes) else str(a) for a in args]
        if isinstance(stdin, bytes):
            src = io.FileIO(os.memfd_create('stdin'), 'r+')
            view = memoryview(stdin)
            while view:
                view = view[src.write(view):]
            src.seek(0)
        else:
            src = open(self.path(stdin) if stdin else os.devnull, 'rb')
        e = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL': 'C.UTF-8', 'TZ': 'UTC', 'HOME': self.tmp, **(env or {})}
        with src, subprocess.Popen(argv, stdin=src, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=e,
                                   cwd=self.path(cwd) if cwd else self.tmp, preexec_fn=_die_with_parent) as p:
            try:
                out, err = p.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                p.kill()
                raise RecipeError(f'timeout: {tool} ran longer than {timeout} s') from None
            except BaseException:
                p.kill()
                raise
        text = [tool] + [os.fsdecode(a) for a in argv[1:]]
        r = Result(p.returncode, out, err, text)
        self.runs.append(r)
        if ok is not None and r.rc not in ok:
            self.fail(f'{show(" ".join(text))} exits with {r.rc}: {r.tail}')
        return r

    # -- images

    def image(self, rel='out.sqfs', offset=0):
        """Parse an image (sqfs.Image). It is also listed with unsquashfs when the route ends."""
        p = os.fsdecode(self.path(rel))
        if not os.path.exists(p):
            self.fail(f'no image {rel} was written; last tool: {self.runs[-1].tail if self.runs else "none ran"}')
        try:
            img = sqfs.Image(p, offset)
        except sqfs.SqfsError as e:
            self.fail(f'{rel} cannot be parsed: {e}')
        self.images = [i for i in self.images if (i[0], i[1]) != (p, offset)] + [(p, offset, self._prefix, img.errors)]
        return img

    def edit(self, img, k, rec, value, at=0):
        """Apply edit `k` of the route's `edits` to the image of `img` and return the image parsed again.

        `rec` is the edited structure (img.sb, an inode, an entry, img.at(pos), ...); the offset and size are the record's.
        `at` is added when the record counts from another point than rec. `value`: int (little-endian) or bytes."""
        e = self.route['edits'][k]
        size, off, field = int(e['size']), int(e['offset']) + at, e['field']
        new = value if isinstance(value, bytes) else (value % (1 << 8 * size)).to_bytes(size, 'little')
        if len(new) != size:
            raise RecipeError(f'edit {k}: the value has {len(new)} bytes, the record says {size}')
        told = _edit_values(str(e['value']), size)
        if told and new not in told and not self.deviations:
            raise RecipeError(f'edit {k}: the recipe writes {new.hex()}, the record says {e["value"]}')
        if field in rec.layout:
            self.check(f'edit {k}: (offset, size) of {field}', (off, size), rec.layout[field])
        try:
            places = [rec.byte_pos(off + i) for i in range(size)]
            old = b''.join(img.raw(p, 1) for p in places)
        except sqfs.SqfsError as x:
            self.fail(f'edit {k} cannot be made: {x}')
        self.expect(f'edit {k} changes the bytes', old != new, f'they were {old.hex()} already')
        with open(img.path, 'r+b') as f:
            for p, b in zip(places, new):
                f.seek(img.offset + p)
                f.write(bytes([b]))
        self.edited.add(k)
        self.edited_paths.add((img.path, img.offset))
        out = self.image(os.path.relpath(img.path, self.tmp), img.offset)
        self.check(f'edit {k}: bytes after the edit', new.hex(), b''.join(out.raw(p, 1) for p in places).hex())
        return out

    def insert(self, img, k, pos, data):
        """For an edit that inserts bytes: put `data` at image byte `pos`, move the rest up, and return the image parsed again.
        Positions stored after `pos` are not fixed up: the record's other edits do that, with ctx.edit."""
        e = self.route['edits'][k]
        if len(data) != int(e['size']):
            raise RecipeError(f'edit {k}: {len(data)} bytes are inserted, the record says {e["size"]}')
        told = _edit_values(str(e['value']), len(data))
        if told and data not in told and not self.deviations:
            raise RecipeError(f'edit {k}: the recipe inserts {data.hex()}, the record says {e["value"]}')
        with open(img.path, 'r+b') as f:
            f.seek(img.offset + pos)
            rest = f.read()
            f.seek(img.offset + pos)
            f.write(data + rest)
        self.edited.add(k)
        self.edited_paths.add((img.path, img.offset))
        return self.image(os.path.relpath(img.path, self.tmp), img.offset)

    def gap(self, img, pos, n):
        """The field editor's `gap`: image byte `pos` and all behind it move up by `n`, a hole of the host file before them, and every position
        that leads there is raised. The record's edits are the gap itself (edit 0) and one `old + n` for each position."""
        edits = self.route['edits']
        wrong = [e['field'] for e in edits[1:] if e['value'] != f'old + {n}'] + ([] if int(edits[0]['size']) == n else [edits[0]['field']])
        if wrong:
            raise RecipeError(f'a gap of {n} bytes, the record says other than that of {wrong}')
        r = subprocess.run([sys.executable, '-B', os.path.join(os.path.dirname(HERE), 'sqfsedit.py'), img.path,
                            *(['--at', str(img.offset)] if img.offset else []), 'gap', str(pos), str(n)], capture_output=True, text=True)
        if r.returncode:
            self.fail(f'the gap cannot be made: {r.stderr.strip()[-300:]}')
        self.check('places the gap writes, itself among them', len(edits), len(r.stdout.splitlines()))
        self.edited |= set(range(len(edits)))
        self.edited_paths.add((img.path, img.offset))
        return self.image(os.path.relpath(img.path, self.tmp), img.offset)

    def base(self, case, index=0, which=-1):
        """The image another case's recipe makes, copied to base.sqfs: for a field edit whose `base` is a case ID.
        `which` picks one of the images that recipe opened. Its failed checks end this route."""
        load(feature_file(case))
        if (case, index) not in ROUTES:
            raise RecipeError(f'the base {case} route {index} has no recipe')
        sub = Ctx((case, index), tempfile.mkdtemp(dir=self.tmp))
        try:
            ROUTES[case, index](sub)
        except _Stop:
            pass
        self.runs += sub.runs
        if sub.failed:
            self.fail(f'the base {case} route {index} is not made: {sub.failed[0]}')
        shutil.copyfile(sub.images[which][0], self.path('base.sqfs'))
        return self.image('base.sqfs', sub.images[which][1])

    # -- the end of a route

    def finish(self):
        """What the recipe forgot (RecipeError), then unsquashfs -s and -ll on each image."""
        if not self.checks:
            raise RecipeError('the recipe checks nothing')
        if self.failed:
            return
        missing = self._departures()
        if missing and not self.deviations:
            raise RecipeError('not as the record says (use it, or explain with ctx.deviation): ' + '; '.join(missing))
        want = [v for d in self.record.get('variants', []) for v in d.get('values', [])]
        if want and len(self.variants) < len(want):
            self.note(f'{len(self.variants)} of the {len(want)} variant values were run ({", ".join(self.variants) or "no ctx.variant"})')
        for path, offset, prefix, errors in self.images:
            if errors:
                self.notes.append(f'parser: {prefix}{os.path.basename(path)}: ' + '; '.join(errors[:4]))
            for opt in ('-s', '-ll'):
                n = len(self.runs)
                r = self.run('unsquashfs', *(['-o', offset] if offset else []), opt, path, ok=None)
                del self.runs[n:]
                if r.rc or r.err.strip():
                    tail = ' / '.join(r.err.decode(errors='replace').strip().splitlines()[-2:])[-300:]
                    self.notes.append(f'unsquashfs {opt}: {prefix}{os.path.basename(path)}: exit {r.rc}: {tail}')

    def _departures(self):
        """What the record's route names and the runs do not hold."""
        out, used, words = [], collections.defaultdict(set), collections.defaultdict(set)
        for r in self.runs:
            tool, _, version = r.argv[0].partition('@')
            long = LONG_TAR if tool == 'tar2sqfs' else LONG if tool == 'gensquashfs' else {}
            for a in r.argv[1:]:
                head, eq, tail = a.partition('=')
                used[tool].add(long.get(a, head if a.startswith('--') else a))
                if long and len(a) > 2 and a[0] == '-' and a[1] != '-':
                    used[tool].add(long.get(a[:2]))
                    words[tool].add(a[2:])
                words[tool] |= {a, *a.split(), *([tail] if eq and a.startswith('--') else [])}
            if version:
                used[tool].add('@')

        def option(tool, name, value, value_too):
            long = LONG_TAR if tool == 'tar2sqfs' else LONG if tool == 'gensquashfs' else {}
            if long.get(name, name) not in used[tool]:
                out.append(f'{tool} {name} was not used')
            elif value_too and re.fullmatch(r'[\w.=,%:-]+', str(value)) and str(value) not in words[tool]:
                out.append(f'{tool} {name} was not given {value}')

        writer = self.route.get('writer')
        if self.route['by'] == 'writer' and writer in WRITERS:
            if writer not in used:
                out.append(f'{writer} was not run')
            if self.route['era'].startswith('older') and '@' not in used[writer]:
                out.append(f'an older {writer} is asked for ({self.route["era"]})')
            for o in self.route['options']:
                if isinstance(o, dict):
                    name, value = (o['option'], o.get('value', '')) if 'option' in o else next(iter(o.items()))
                    option(writer, name.split(':')[-1], value, False)
                elif o.startswith('-'):
                    name, _, value = o.partition(' ')
                    option(writer, name, value, bool(re.fullmatch(r'[\w=,.%]+', value)))
                elif re.fullmatch(r'\d+', o) and o not in words[writer]:
                    out.append(f'the option value {o} was not used')
        if self.route['by'] == 'field-edit':
            left = set(range(len(self.route['edits']))) - self.edited
            if left:
                out.append(f'edits {sorted(left)} were not made with ctx.edit')
        for q in self.record.get('requires', []) + self.route.get('requires', []):
            tool, _, name = q.get('option', '').partition(':')
            if tool in WRITERS and (tool == writer or self.route['by'] == 'field-edit') and name.startswith('-'):
                option(tool, name, q.get('value', ''), q.get('value') not in ('', '*', None))
        for q in self.record.get('excludes', []) + self.route.get('excludes', []):
            tool, _, name = q.get('option', '').partition(':')
            long = LONG_TAR if tool == 'tar2sqfs' else LONG if tool == 'gensquashfs' else {}
            if name.startswith('-') and long.get(name, name) in used[tool] and (
                    q.get('value') in ('', '*', None) or str(q['value']) in words[tool]):
                out.append(f'{tool} {name} is excluded')
        return list(dict.fromkeys(out))


def _edit_values(text, size):
    """The byte strings a record's edit value can mean; empty when it is prose ('old + 16')."""
    out = set()
    m = re.match(r'0x([0-9a-fA-F]+)\b', text)
    if m:
        n = int(m[1], 16)
        return {n.to_bytes(size, 'little')} if n < 1 << 8 * size else set()
    m = re.match(r'((?:[0-9a-fA-F]{2} ?)+)(?=$|[\s(;,])', text)
    if m and len(bytes.fromhex(m[1])) == size:
        out.add(bytes.fromhex(m[1]))
        if ' ' in m[1].strip():
            return out
    m = re.match(r'(\d+)(?=$|[\s(;,])', text)
    if m and int(m[1]) < 1 << 8 * size:
        out.add(int(m[1]).to_bytes(size, 'little'))
    return out


def _die_with_parent():
    ctypes.CDLL(None).prctl(1, signal.SIGKILL)


# ---------------------------------------------------------------- records and recipes

RECORDS, LIVE, PINS, LOAD_ERRORS, _loaded = {}, {}, {}, {}, {}


def feature_file(case):
    """SQUASHFS-DIRIDX-001 -> diridx."""
    return case.split('-')[1].lower()


def read_catalog():
    with open(os.path.join(REPO, 'catalog/squashfs/cases.jsonl'), encoding='utf-8') as f:
        for r in map(json.loads, filter(str.strip, f)):
            RECORDS[r['id']] = r
            if r['status'] != 'retired':
                for i, b in enumerate(r['build'] if isinstance(r['build'], list) else [r['build']]):
                    LIVE[r['id'], i] = b
    with open(ENV_TSV) as f:
        for line in f:
            name, _, path = line.rstrip('\n').split('\t')[:3]
            PINS[name] = path


def load(feature):
    """Import recipes/<feature>.py and give the module. A broken file is that feature's recipe-error, not the end of the run."""
    global _loading
    if feature in _loaded:
        return _loaded[feature]
    _loaded[feature] = None
    path = os.path.join(HERE, 'recipes', feature + '.py')
    if not os.path.exists(path):
        return
    before, _loading = _loading, feature
    try:
        spec = importlib.util.spec_from_file_location(f'recipes_{feature}', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _loaded[feature] = module
    except Exception as e:
        at = [f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename == path][-1:]
        LOAD_ERRORS[feature] = f'{type(e).__name__}: {e}' + ''.join(f' (line {n})' for n in at)
    finally:
        _loading = before
    return _loaded[feature]


# ---------------------------------------------------------------- keeping the images (mountcheck.py)

def keep_images(ctx, key, status, keep):
    """Copy the images a route opened into `keep`, with a manifest fragment. `primary`: per variant, the image edited last,
    else out.sqfs, else the one opened last; the others are bases and controls."""
    groups = collections.defaultdict(list)
    for path, offset, prefix, _ in ctx.images:
        if os.path.isfile(path):
            groups[prefix].append((path, offset))
    gone = {}
    for path, prefix in ctx.written:
        if not os.path.exists(path):
            gone[prefix] = path + '.written'
            groups[prefix].append((path + '.written', 0))
    items = []
    for v, (prefix, images) in enumerate(sorted(groups.items())):
        main_ = ([i for i in images if i in ctx.edited_paths] or [i for i in images if os.path.basename(i[0]) == 'out.sqfs']
                 or images)[-1]
        if prefix in gone:
            main_ = (gone[prefix], 0)                # the image as the writer left it, not the copy the recipe parsed
        for n, (path, offset) in enumerate(images):
            name = f'{key[0]}.{key[1]}' + (f'.v{v}' if prefix else '') + f'.{n}-' + re.sub(r'[^\w.-]', '_', os.path.basename(path))
            subprocess.run(['cp', '--sparse=always', path, os.path.join(keep, name)], check=True)
            items.append({'key': name, 'file': name, 'record': key[0], 'route': key[1], 'variant': prefix.strip()[1:-1],
                          'offset': offset, 'primary': (path, offset) == main_, 'status': status})
    with open(os.path.join(keep, f'{key[0]}.{key[1]}.manifest'), 'w', encoding='utf-8') as f:
        f.write(''.join(json.dumps(i) + '\n' for i in items))


# ---------------------------------------------------------------- running

class _Timeout(Exception):
    pass


def work(key, folder, result, keep=None):
    """One route, in its own process: holds one of the two machine-wide slots until it is done."""
    slot, start = None, time.monotonic()
    files = [open(p, 'a') for p in SLOTS]
    while slot is None:
        for f in random.sample(files, 2):
            with contextlib.suppress(BlockingIOError):
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                slot = f
                break
        else:
            time.sleep(random.uniform(0.02, 0.1))
    os.sched_setaffinity(0, {random.choice(sorted(os.sched_getaffinity(0)))})    # so a slot is one busy CPU, tools included
    waited, start = time.monotonic() - start, time.monotonic()

    def alarm(*_):
        raise _Timeout(f'timeout: the route ran longer than {ROUTE_TIMEOUT} s')
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(ROUTE_TIMEOUT)
    os.umask(0o022)
    os.mkdir(folder)
    os.chdir(folder)
    ctx, extra = Ctx(key, folder), []
    try:
        try:
            ROUTES[key](ctx)
        except _Stop:
            pass
        ctx.finish()
        status = 'not-made' if ctx.failed else 'made'
    except _NotCheckable as e:
        status, extra = 'not-checkable', [str(e)]
    except (RecipeError, _Timeout) as e:
        status, extra = 'recipe-error', [str(e)]
    except BaseException as e:
        where = [f for f in traceback.extract_tb(e.__traceback__) if 'recipes' in f.filename][-1:]
        status = 'recipe-error'
        extra = [f'{type(e).__name__}: {e}' + ''.join(f' ({os.path.basename(f.filename)}:{f.lineno})' for f in where)]
    signal.alarm(0)
    parts = extra + [f'FAILED {f}' for f in ctx.failed] + list(dict.fromkeys(ctx.notes))
    if status == 'not-made' and ctx.runs:
        parts.append(f'last tool: {show(" ".join(ctx.runs[-1].argv))} exit {ctx.runs[-1].rc}: {ctx.runs[-1].tail}')
    parts.append(f'{ctx.checks} checks, {time.monotonic() - start:.1f} s, waited {waited:.0f} s')
    if keep:
        keep_images(ctx, key, status, keep)
    shutil.rmtree(folder, ignore_errors=True)
    with open(result + '.part', 'w', encoding='utf-8', errors='backslashreplace') as f:
        json.dump([status, ' | '.join(parts)], f)
    os.rename(result + '.part', result)


def run_all(keys, jobs, root, keep=None):
    out, todo, busy = {}, list(reversed(keys)), {}
    try:
        while todo or busy:
            while todo and len(busy) < jobs:
                key, n = todo.pop(), len(out) + len(busy)
                folder = os.path.join(root, f'{key[0]}.{key[1]}')
                sys.stdout.flush()
                pid = os.fork()
                if pid == 0:
                    try:
                        for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
                            signal.signal(s, signal.SIG_DFL)
                        os.setsid()
                        _die_with_parent()
                        work(key, folder, folder + '.json', keep)
                    except BaseException:
                        traceback.print_exc()
                    finally:
                        os._exit(0)
                busy[pid] = key, folder
            pid, code = os.wait()
            if pid not in busy:
                continue
            key, folder = busy.pop(pid)
            with contextlib.suppress(ProcessLookupError):
                os.killpg(pid, signal.SIGKILL)
            try:
                with open(folder + '.json', encoding='utf-8') as f:
                    out[key] = json.load(f)
            except FileNotFoundError:
                out[key] = ['recipe-error', f'the route\'s process died (wait status {code})']
            shutil.rmtree(folder, ignore_errors=True)
    finally:
        for pid in busy:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(pid, signal.SIGKILL)
        for pid in busy:
            with contextlib.suppress(ChildProcessError):
                os.waitpid(pid, 0)
    return out


def clean_stale():
    """Remove the folders of runs that were killed outright: nobody holds their lock."""
    for d in glob.glob(RUN_PREFIX + '*'):
        with contextlib.suppress(OSError):
            if time.time() - os.stat(d).st_mtime > 60:
                with open(os.path.join(d, 'lock'), 'a') as f:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    shutil.rmtree(d, ignore_errors=True)


def main():
    p = argparse.ArgumentParser(description='Check that the SquashFS build routes make the form their case names.')
    p.add_argument('--case', action='append', help='case ID, or ID:route; repeatable, commas allowed')
    p.add_argument('--feature', action='append', help='for example DIRIDX; repeatable, commas allowed')
    p.add_argument('--jobs', type=int, default=2, choices=(1, 2))
    p.add_argument('--report', help='default: .corpus-work/squashfs/buildcheck/<selection>.tsv')
    p.add_argument('--keep', help='keep every route\'s images in this folder, with manifest.jsonl (for mountcheck.py)')
    p.add_argument('--list-missing', action='store_true', help='list the live routes without a recipe, and run nothing')
    a = p.parse_args()
    if os.nice(0) < 19:
        os.execvp('nice', ['nice', '-n', '19', sys.executable, '-I', '-B', os.path.abspath(__file__), *sys.argv[1:]])

    read_catalog()
    cases = [c.upper() for x in a.case or [] for c in x.split(',')]
    features = [f.upper().removeprefix('SQUASHFS-') for x in a.feature or [] for f in x.split(',')]
    want = [k for k in sorted(LIVE) if not (cases or features) or k[0] in cases or f'{k[0]}:{k[1]}' in cases
            or feature_file(k[0]).upper() in features]
    if not want:
        sys.exit('no live route is selected')
    for f in sorted({feature_file(c) for c, _ in want}):
        load(f)
    known = {**ROUTES, **SKIPPED}
    missing = [k for k in want if k not in known]
    if a.list_missing:
        lines = [f'{c}\t{i}\t{LIVE[c, i].get("writer") or "field-edit"}' for c, i in missing]
        if a.report:
            with open(a.report, 'w') as f:
                f.write(''.join(x + '\n' for x in lines))
        else:
            print(*lines, sep='\n', end='\n' if lines else '')
        broken = ''.join(f'; recipes/{f}.py does not load' for f in LOAD_ERRORS)
        print(f'{len(missing)} of {len(want)} live routes have no recipe{broken}')
        return 0

    report = a.report or os.path.join(REPO, '.corpus-work/squashfs/buildcheck',
                                      '-'.join(cases + features).replace(':', '.')[:80].lower() + '.tsv' if cases or features else 'all.tsv')
    os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
    clean_stale()
    start = time.monotonic()

    def stop(sig, _):
        sys.exit(128 + sig)
    for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(s, stop)
    root = tempfile.mkdtemp(prefix=RUN_PREFIX)
    try:
        lock = open(os.path.join(root, 'lock'), 'a')
        fcntl.flock(lock, fcntl.LOCK_EX)
        rows = {k: ['not-checkable', SKIPPED[k]] for k in want if k in SKIPPED}
        keep = os.path.abspath(a.keep) if a.keep else None
        if keep:
            os.makedirs(keep, exist_ok=True)
        rows.update(run_all([k for k in want if k in ROUTES], a.jobs, root, keep))
        if keep:
            with open(os.path.join(keep, 'manifest.jsonl'), 'w', encoding='utf-8') as f:
                for c, i in want:
                    part = os.path.join(keep, f'{c}.{i}.manifest')
                    if os.path.exists(part):
                        with open(part, encoding='utf-8') as g:
                            f.write(g.read())
                        os.remove(part)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    for f, text in LOAD_ERRORS.items():
        rows.update({k: ['recipe-error', f'recipes/{f}.py does not load: {text}']
                     for k in want if feature_file(k[0]) == f and k not in known})
    clean = str.maketrans({'\t': ' ', '\n': ' / ', '\r': ' '})
    with open(report, 'w', encoding='utf-8', errors='backslashreplace', newline='\n') as f:
        f.write('case\troute\tstatus\tdetail\n')
        for (c, i), (status, detail) in sorted(rows.items()):
            f.write(f'{c}\t{i}\t{status}\t{detail.translate(clean)}\n')
    n = collections.Counter(s for s, _ in rows.values())
    print(', '.join(f'{n[s]} {s}' for s in ('made', 'not-made', 'not-checkable', 'recipe-error'))
          + f', {len([k for k in want if k not in rows])} without a recipe; {time.monotonic() - start:.0f} s; {report}')
    return 1 if n['recipe-error'] else 0


if __name__ == '__main__':
    sys.exit(main())
