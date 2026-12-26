#!/usr/bin/env python3
"""Run what the UDF catalog says a reader and a checker do: the breaks of the invariants, and the images of the cases.

Run in WSL Ubuntu as root, as buildcheck.py (same tools, same VM):
  wsl -d Ubuntu -u root -- python3 -I <this file> [--cases] [--ids ID,...] [--out FILE] [--observations DIR] [--breaks DIR]
                                                   [--recipes DIR] [--editor udfedit.py] [--host-only] [--keep]
  (nothing)       every break file of breaks/, and the self-test
  --cases         the images of the build check's recipes instead, against the cases' expected words
  --ids           only these: UDF-INV-VDS-017 or UDF-INV-VDS-017-b0; with --cases UDF-AD-004 or UDF-AD-004-r0; SELFTEST (then
                  also its two that crash and hang the guest). The other rows of --out are kept
  --out           default ./breaks.tsv, with --cases ./cases.tsv; written after every group of elements
  --observations  folder of the full observations, one JSON per element (default: --out without .tsv, '-json' added)
  --editor        udfedit.py for base recipes with EDITS (buildcheck.py --editor)
  --host-only     no VM: build the HOST bases, edit, udfinfo (to try break files while the VM is busy)
  --rescore       run nothing: decide the words again from the observations of an earlier run, after a change here or in the
                  records; prints every row that changes. Elements without an observation keep their rows
  --run-timeout   seconds one mount run may take before it counts as a hang (default 60)
  --keep          keep the work folder; its path is printed
Exit 0 when every element ran and the self-test holds. The format of a break file, the words of the verdicts and how each word is
decided: breaks/README.md. Positions of structures (the locators): udfwhere.py. The part in the guest: breakguest.py.
"""
import argparse
import fnmatch
import glob
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback
import uuid
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import buildcheck as bc  # noqa: E402
from udfraw import NotFound  # noqa: E402
from udfwhere import Where, cut  # noqa: E402

CATALOG = os.path.join(bc.REPO, 'catalog', 'udf')
UDFINFO = '/opt/corpus/tools/udftools-2.3/bin/udfinfo'
RUNS_PER_BOOT, STALL, GROUP, CASE_GROUP = 100, 90, 40, 60
HEAD = ['id', 'element', 'side', 'entry', 'path', 'recorded', 'observed', 'verdict', 'other_checks', 'facts']
CASE_HEAD = ['id', 'route', 'image', 'side', 'recorded', 'observed', 'verdict', 'facts', 'logical_effect']
# tag identifier of the descriptor that holds the structure, by the first word of the record's `structure`
TAGS = {'anchorVolDescPtr': 2, 'primaryVolDesc': 1, 'volDescPointer': 3, 'volDescPtr': 3, 'impUseVolDesc': 4, 'partitionDesc': 5,
        'logicalVolDesc': 6, 'genericPartitionMap': 6, 'genericPartitionMap1': 6, 'genericPartitionMap2': 6, 'udfPartitionMap2': 6,
        'sparablePartitionMap': 6, 'metadataPartitionMap': 6, 'virtualPartitionMap': 6, 'unallocSpaceDesc': 7, 'terminatingDesc': 8,
        'logicalVolIntegrityDesc': 9, 'logicalVolIntegrityDescImpUse': 9, 'fileSetDesc': 256, 'fileIdentDesc': 257, 'fileIdent': 257,
        'allocExtDesc': 258, 'indirectEntry': 259, 'terminalEntry': 260, 'fileEntry': 261, 'extendedAttrHeaderDesc': 262,
        'unallocSpaceEntry': 263, 'spaceBitmapDesc': 264, 'extendedFileEntry': 266, 'sparingTable': 0, 'sparingEntry': 0}
KEYS = {'ID', 'ELEMENT', 'BASE', 'HOST', 'GUEST', 'IMAGE', 'EDITS', 'CHECKSUM', 'PREP', 'CONTROL', 'OPTIONS', 'SUBJECT', 'WRITE', 'ENTRIES',
        'SAYS', 'NOTE', 'RECORD', 'EXPECT', 'HEARD', 'SLOW', 'SESSION'}
EDIT_KEYS = {'at', 'offset', 'size', 'value', 'old', 'extra', 'why', 'struct_ok', 'same_ok', 'tag'}


def short(x, n=300):
    x = ' '.join(str(x).split())
    return x if len(x) <= n else x[:n - 3] + '...'


def number(v, size):
    """The value of an edit as bytes; an int is little-endian."""
    return v.to_bytes(size, 'little') if isinstance(v, int) else bytes(v)


# ---------------------------------------------------------------- records and break files

def catalog(name):
    with open(os.path.join(CATALOG, name), encoding='utf-8') as f:
        return {r['id']: r for r in map(json.loads, f)}


def as_list(x):
    return x if isinstance(x, list) else [x]


def load_breaks(folder, records):
    out = []
    for f in sorted(os.listdir(folder)):
        if not f.endswith('.py'):
            continue
        path, b = os.path.join(folder, f), {}
        with open(path, encoding='utf-8') as h:
            exec(compile(h.read(), path, 'exec'), b)
        b = {k: v for k, v in b.items() if k.isupper()}
        b['name'] = '%s-b%d' % (b['ID'], b['ELEMENT'])
        record, strange = b.get('RECORD') or records.get(b['ID']), set(b) - KEYS - {'name'}
        wrong = ('the name does not match ID and ELEMENT' if f != b['name'] + '.py' else
                 'no invariant ' + b['ID'] if not record else
                 'no such break element' if b['ELEMENT'] >= len(as_list(record['break'])) else
                 'unknown names ' + ', '.join(strange) if strange else
                 'CHECKSUM' if b.get('CHECKSUM') not in ('recompute', 'leave-stale', 'none') else
                 'no BASE' if not b.get('BASE') else
                 'no EDITS' if not b.get('EDITS') else
                 'keys of an edit' if any(set(e) - EDIT_KEYS or {'at', 'offset', 'size', 'value'} - set(e)
                                          for e in b['EDITS'] + b.get('CONTROL', [])) else None)
        if wrong:
            sys.exit('breakcheck: %s: %s' % (path, wrong))
        b['record'], b['element'] = record, as_list(record['break'])[b['ELEMENT']]
        out.append(b)
    return out


def recorded_value(text, size):
    """The byte strings a record's value may mean, or None when it is prose."""
    text, out = str(text).strip(), []
    m = re.match(r'(?:(?:le16|le32|le64|u8|byte|uint8)\s*[=:]?\s*)?(0x[0-9A-Fa-f]+|\d+)\s*(?:$|[(,;])', text)
    if m:
        v = int(m[1], 16 if m[1].startswith('0x') else 10)
        if v < 1 << 8 * size:
            out.append(v.to_bytes(size, 'little'))
    m = re.match(r'(?:hex\s*[=:]?\s*)?((?:[0-9A-Fa-f]{2} ?)+)\s*(?:$|[(,;])', text)
    if m and len(bytes.fromhex(m[1])) == size:
        out.append(bytes.fromhex(m[1]))
    return out or None


# ---------------------------------------------------------------- the break

class BadBreak(Exception):
    pass


def in_order(chains):
    """The owners of all edits, inner ones first."""
    level = {}
    for chain in chains:
        for i, owner in enumerate(chain):
            level[tuple(owner)] = max(level.get(tuple(owner), 0), i)
    return [list(o) for o in sorted(level, key=lambda o: level[o])]


def against_record(e, r, label, value, tags):
    """What of an edit is not as its record says."""
    bad, word = [], re.split(r'[^A-Za-z0-9]', r['structure'])[0]
    if (r['offset'], r['size']) != (e['offset'], e['size']) and not e.get('why'):
        bad.append('%s: the record says offset %s, size %s' % (label, r['offset'], r['size']))
    says = recorded_value(r['value'], e['size'])
    if says and value not in says and not e.get('why'):
        bad.append('%s: writes %s, the record says %s' % (label, value.hex(), short(r['value'], 60)))
    if word in TAGS and TAGS[word] != (tags[0] if tags else None) and not e.get('struct_ok'):
        bad.append('%s: lies in a descriptor with tag %s, the record says %s' % (label, tags[0] if tags else 'none', short(r['structure'], 60)))
    return bad


def make_break(b, w, control=False):
    """Applies PREP and EDITS (or CONTROL) to the image w. Returns the facts of every edit; raises BadBreak when it is not the record's."""
    before, bad, facts, todo = bytes(w.d), [], [], []
    edits = b['CONTROL'] if control else b['EDITS']
    if not control:
        wanted, own = b['element']['edits'], [e for e in edits if not e.get('extra')]
        if len(own) != len(wanted):
            bad.append('the record has %d edits, the file %d (without `extra`)' % (len(wanted), len(own)))
        for e, r in zip(own, wanted):
            e['record'] = r
        if b['element']['checksum'] != b['CHECKSUM']:
            bad.append('the record says checksum %s, the file %s' % (b['element']['checksum'], b['CHECKSUM']))
        if b.get('PREP'):
            b['PREP'](w)
    for n, e in enumerate(edits):
        label = '%s@%d+%d' % (e['at'], e['offset'], e['size'])
        try:
            runs, owners = w.spot(e['at'])
            field = cut(runs, e['offset'], e['size'])
            value = number(e['value'](w) if callable(e['value']) else e['value'], e['size'])
        except NotFound as x:
            raise BadBreak('edit %d, %s: %s' % (n, label, x))
        old = b''.join(before[o:o + k] for o, k in field)
        tags = [int.from_bytes(w.raw(cut(o, 0, 2)), 'little') for o in owners]
        if len(value) != e['size']:
            bad.append('%s: the value has %d bytes' % (label, len(value)))
        if e.get('record'):
            bad += against_record(e, e['record'], label, value, tags)
        if 'old' in e:
            want = number(e['old'](w) if callable(e['old']) else e['old'], e['size'])
            if want != old:
                bad.append('%s: the base holds %s, not %s' % (label, old.hex(), want.hex()))
        if value == old and not e.get('same_ok'):
            bad.append('%s: changes nothing, the base holds %s' % (label, short(old.hex(), 60)))
        todo.append((e, field, value, owners))
        facts.append({'edit': label, 'image offset': field[0][0], 'old': old.hex(), 'new': value.hex(), 'in tags': tags,
                      **{k: e[k] for k in ('extra', 'why', 'struct_ok', 'same_ok') if e.get(k)}})
    if bad:
        raise BadBreak('; '.join(bad))
    written, left, seal, sealed = set(), [], [], []
    for e, field, value, owners in todo:
        w.poke(field, value)
        written |= {o + i for o, k in field for i in range(k)}
        how = e.get('tag') or ('recompute' if control else b['CHECKSUM'])
        if how == 'leave-stale' and owners:
            left.append(owners[0])
            seal.append(owners[1:])
        elif how == 'recompute':
            seal.append(owners)
    for owner in in_order(seal):
        if owner not in left:
            crc, checksum = cut(owner, 8, 2)[0][0], cut(owner, 4, 1)[0][0]
            w.seal(owner, crc=not written & {crc, crc + 1}, checksum=checksum not in written)
            sealed.append(owner)
    for f, (e, field, value, owners) in zip(facts, todo):
        f['read back'] = w.raw(field).hex()
        if w.raw(field) != value:       # a later edit wrote over it, or a checksum was recomputed on it
            raise BadBreak('%s: reads back as %s, not %s' % (f['edit'], f['read back'], value.hex()))
    tags, notes = [], []
    for o in in_order([[x] for x in left]) + sealed:
        right = w.tag_state(o)
        tags.append({'image offset': o[0][0], 'sealed': o in sealed, 'checksum right': right[0], 'CRC right': right[1]})
        if o not in sealed and all(right):
            notes.append('the tag at image byte %d is left stale and is still right: the edited bytes are outside its CRC' % o[0][0])
        if o in sealed and not all(right) and not any(p + i in written for p in (o[0][0],) for i in (4, 8, 9)):
            notes.append('the tag at image byte %d cannot be made right (checksum %s, CRC %s)' % (o[0][0], *right))
    changed = [i // 512 for i in range(0, len(before), 512) if before[i:i + 512] != w.d[i:i + 512]]
    return {'edits': facts, 'tags': tags, 'notes': notes, 'changed 512-byte sectors': changed[:50], 'field': [f for _, f, _, _ in todo]}


def images_of(b, path, state=None):
    """(facts of the break, {'base', 'broken' and with CONTROL 'control', 'both': bytes}); state changes the volume before all of them."""
    def start():
        w = Where(path, b.get('SESSION', 0))
        if state:
            state(w)
        return w
    base, broken = start(), start()
    made, out = make_break(b, broken), {}
    out.update(base=base.d, broken=broken.d)
    if b.get('CONTROL'):
        control, both = start(), start()
        make_break(b, control, control=True)
        more = [dict(e, extra='control', tag=e.get('tag', 'recompute')) for e in b['CONTROL']]
        make_break(dict(b, EDITS=b['EDITS'] + more), both)
        out.update(control=control.d, both=both.d)
    return made, out


def write_bytes(path, data):
    with open(path, 'wb') as f:
        f.write(data)


# ---------------------------------------------------------------- bases

class Bases:
    """Builds recipes with buildcheck.py's own functions and keeps their images."""
    def __init__(self, work, env, editor):
        self.work, self.env, self.editor, self.results, self.store = work, env, editor, {}, os.path.join(work, 'bases')
        self.table = bc.rows_of_env()
        os.makedirs(self.store)
        plain = bc.verdict

        def verdict(folder, r, rc, log, work):
            res = plain(folder, r, rc, log, work)
            images = glob.glob(os.path.join(folder, '*.img'))
            if rc == 0 and images:
                to = os.path.join(self.store, r['name'])
                os.makedirs(to, exist_ok=True)
                subprocess.run(['cp', '--sparse=always'] + images + [to], check=True)
            return res
        bc.verdict = verdict        # every way of building ends there, before the images are deleted

    def build(self, rs, vm=True):
        ready = []
        for r in rs:
            if r['name'] in self.results:
                continue
            why = r.get('NOTCHECKABLE') or bc.writers(r, self.table)
            if why:
                self.results[r['name']] = ('not-built', why)
            elif not vm and ('GUEST' in r or 'JOB' in r or 'vm-run.sh' in r.get('HOST', '')):
                self.results[r['name']] = ('not-built', 'needs the VM (--host-only)')
            else:
                ready.append(r)
        bc.run_host([r for r in ready if 'HOST' in r and 'JOB' not in r], self.work, self.env, self.results, self.editor)
        guest = [r for r in ready if 'GUEST' in r]
        for kernel in sorted({r['kernel'] for r in guest}):
            bc.run_guest([r for r in guest if r['kernel'] == kernel], self.work, self.env, self.results)
        for r in ready:
            if 'JOB' in r:
                bc.run_job(r, self.work, self.env, self.results)

    def images(self, name):
        d = os.path.join(self.store, name)
        return {f[:-4]: os.path.join(d, f) for f in sorted(os.listdir(d))} if os.path.isdir(d) else {}


# ---------------------------------------------------------------- the checker

def udfinfo(path, env):
    p = subprocess.run(['timeout', '-k', '5', '60', UDFINFO, path], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    out, err = (b.decode('utf-8', 'backslashreplace').replace(path, 'IMAGE').splitlines() for b in (p.stdout, p.stderr))
    return {'exit': p.returncode, 'stdout': [x for x in out if not x.startswith('filename=')], 'stderr': [re.sub(r'^udfinfo: ', '', x) for x in err]}


def checker_word(c):
    if c['exit'] < 0 or c['exit'] >= 124:
        return 'crashed or hung (exit %d)' % c['exit']
    if c['exit']:
        return 'report-only' if c['stdout'] else 'abort'
    return 'report-only' if c['stderr'] else 'clean'


def minus(a, b):
    """The items of a that b does not hold as often, in order."""
    left, out = Counter(map(str, b)), []
    for x in a:
        if left[str(x)] > 0:
            left[str(x)] -= 1
        else:
            out.append(x)
    return out


# ---------------------------------------------------------------- the VM

def load_json(path):
    return json.loads(bc.read(path)) if os.path.exists(path) else None


class VM:
    def __init__(self, work, timeout):
        self.work, self.boots, self.timeout = work, 0, timeout
        self.script = os.path.join(work, 'breakguest.py')        # without CR, whatever the checkout wrote
        with open(os.path.join(HERE, 'breakguest.py'), 'rb') as f:
            write_bytes(self.script, f.read().replace(b'\r', b''))

    def boot(self, runs):
        """One boot of the guest. Returns (folder it left, its output)."""
        self.boots += 1
        token, base = 'brk-' + uuid.uuid4().hex, tempfile.mkdtemp(prefix='boot.', dir=self.work)
        keep, out, job = os.path.join(base, 'job'), os.path.join(base, 'out'), os.path.join(base, 'job.json')
        with open(job, 'w') as f:
            json.dump({'token': token, 'timeout': self.timeout, 'runs': runs}, f)
        with open(out, 'wb') as o:
            p = subprocess.Popen(['timeout', '-k', '10', str(300 + 20 * len(runs)), bc.VMRUN, '--kernel', '7.3-all', '--smp', '2', '--mem', '3G',
                                  '--keep-job', keep, '--', 'python3', '-I', '-B', self.script, job],
                                 stdin=subprocess.DEVNULL, stdout=o, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                folder, state, since = None, None, time.monotonic()
                while p.poll() is None:
                    time.sleep(0.5)
                    if folder is None:
                        found = glob.glob('/tmp/vm-job.*/' + token)
                        folder = os.path.dirname(found[0]) if found else None
                    now = folder and (bc.read(folder + '/current'), len(glob.glob(folder + '/results/*')))
                    if now != state:
                        state, since = now, time.monotonic()
                    elif time.monotonic() - since > STALL + self.timeout:
                        bc.kill_qemu(p.pid)
                        since = time.monotonic()
            finally:
                if p.poll() is None:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
                said = bc.read(out) or ''
                # vm-run keeps its job folder after a failure; these are ours, by the token or by the line that names them
                mine = [os.path.dirname(t) for t in glob.glob('/tmp/vm-job.*/' + token)]
                mine += re.findall(r'\(console: (/tmp/vm-job\.\w+)/console\.log\)', said)
                for d in mine:
                    shutil.rmtree(d, ignore_errors=True)
        return keep, said

    def run(self, runs, after):
        """{key: observation} for every run; the images rw runs leave go to the folder after."""
        os.makedirs(after, exist_ok=True)
        queue, results, strikes, empty = list(runs), {}, Counter(), 0
        while queue:
            batch, queue = queue[:RUNS_PER_BOOT], queue[RUNS_PER_BOOT:]
            keep, said = self.boot(batch)
            again, progress = [], False
            current = (bc.read(keep + '/current') or '').strip('"\n')
            lines = [x for x in (bc.read(keep + '/console.log') or '').splitlines() if re.match(r'(<\d>)?\[ *\d', x)]
            crash = next((i for i, x in enumerate(lines) if re.search(bc.OOPS + '|Kernel panic', x)), None)
            for r in batch:
                path = '%s/results/%s.json' % (keep, r['key'])
                got, hang, fault = load_json(path), load_json(path + '.hang'), load_json(path + '.fault')
                if got:
                    results[r['key']], progress = got, True
                elif hang or fault or current == r['key']:
                    strikes[r['key']] += 1
                    progress = True
                    if strikes[r['key']] < 2:
                        again.append(r)
                    elif fault:
                        results[r['key']] = {'fault': fault}
                    else:
                        results[r['key']] = dict(load_json(path + '.mounted') or {}, oops='hang' if hang or crash is None else 'oops', stack=(hang or {}).get('stack'),
                                                 oops_log=[t for _, t in hang['log']] + (hang.get('stack') or 'no stack').split('\n') if hang else lines[crash:crash + 40] if crash is not None else lines[-15:])
                else:
                    again.append(r)
            if os.path.isdir(keep + '/after'):
                for f in os.listdir(keep + '/after'):
                    shutil.move(os.path.join(keep, 'after', f), os.path.join(after, f))
            empty = 0 if progress else empty + 1
            if empty == 2:
                for r in again:
                    results[r['key']] = {'fault': 'the VM gave no result: ' + bc.tail('\n'.join(lines) or said, self.work)}
                again = []
            queue = again + queue
            shutil.rmtree(os.path.dirname(keep), ignore_errors=True)
        return results


class Runs:
    """The mounts asked for; equal ones are run once."""
    def __init__(self):
        self.runs = {}

    def add(self, path, opts='', rw=False, ops=(), probe=()):
        key = hashlib.sha1(json.dumps([path, opts, rw, list(ops), list(probe)]).encode()).hexdigest()[:16]
        self.runs[key] = {'key': key, 'file': path, 'opts': opts, 'rw': rw, 'ops': [list(o) for o in ops], 'probe': list(probe)}
        return key


# ---------------------------------------------------------------- what an observation says

PHASES = ('mount', 'walk', 'write', 'walk after', 'umount', 'again')
READING = ('walk', 'umount')         # Linux looks at some things only when it drops an inode: a reader hears of them at the unmount


def smaller_blocks(o, phase, lines):
    """The lines without what the kernel says while it tries the block sizes below the volume's own (512 up, one 'No anchor found' at
    the end of each): it says that for every sound volume with larger blocks. Of a mount that fails
    at every size nothing is left out."""
    shown = o if phase == 'mount' else o.get('again', {}) if phase == 'again' else {}
    size = ((shown.get('walk') if phase == 'mount' else shown) or {'nodes': {}}).get('nodes', {}).get('(statfs)', {}).get('bsize', o.get('block size', 512))
    if shown.get('mount') in ('ok', 'EACCES'):          # EACCES ends the tries at the size that fits
        while size > 512:
            at = next((i for i, (_, t) in enumerate(lines) if t.endswith('udf_load_vrs: No anchor found')), None)
            if at is None:
                break
            lines, size = lines[at + 1:], size // 2
    return lines


def warnings(o, *phases):
    """The kernel's messages of these phases at warning level or worse; of a stack trace only the line that names the place."""
    out, trace = [], False
    for p in phases:
        for level, t in smaller_blocks(o, p, o.get('log', {}).get(p, [])):
            if 'cut here' in t:
                trace = True
            elif t.startswith('WARNING:') if trace else (level is None or level <= 4) and not re.match(r'(clocksource|hrtimer|sched|rcu|perf|TSC)\b|.*callbacks suppressed', t):
                out.append(re.sub(r', CPU#.*', '', t))
            trace = trace and 'end trace' not in t
    return out


def diff(a, b, says=()):
    """How walk b differs from walk a: ['path:attribute old -> new'], without what `says` lets through."""
    if a is None or b is None:
        return ['(no walk)'] if a is not b else []
    out, na, nb = [], a['nodes'], b['nodes']
    for p in list(na) + [p for p in nb if p not in na]:
        x, y = na.get(p), nb.get(p)
        if x is None or y is None:
            out.append((p + ':(node)', 'gone' if y is None else 'new'))
            continue
        if x and not y:                 # its lookup failed; the errors say so
            out.append((p + ':(attributes)', 'none'))
            continue
        for k in list(x) + [k for k in y if k not in x]:
            if x.get(k) != y.get(k):
                out.append(('%s:%s' % (p, k), '%s -> %s' % (short(x.get(k), 80), short(y.get(k), 80))))
    return ['%s %s' % (k, v) for k, v in out if not any(fnmatch.fnmatchcase(k, s) for s in says)]


def tell_block_size(base, others):
    """Notes the block size of the sound mount in observations that have no statfs of their own."""
    for o in others:
        o['block size'] = ((base.get('walk') or {'nodes': {}})['nodes'].get('(statfs)') or {}).get('bsize', 512)


def new_errors(base, broken):
    return [' '.join(e) for e in minus((broken or {}).get('errors', []), (base or {}).get('errors', []))]


def went(o):
    return 'oops' if 'oops' in o else 'fault' if 'fault' in o else o['mount']


def endless(walk):
    """Whether the walk cut off a listing that went on without end (breakguest.py, ENTRY_CAP)."""
    if isinstance(walk, dict):
        return bool(walk.get('capped') and 'entries' in walk) or any(map(endless, walk.values()))
    return isinstance(walk, list) and any(map(endless, walk))


def same(a, b, says=()):
    """Two mounts show the same: result, walk, errors."""
    a, b, x, y = a.get('walk'), b.get('walk'), went(a), went(b)
    return x == y and not diff(a, b, says) and not new_errors(a, b) and not new_errors(b, a)


def fallback(b, seen, use):
    """(proved, text) for uses-redundant-copy: the other copy broken alone changes nothing, both broken does. None: not tried."""
    base, brk, ctl, both = (seen.get((k, use)) for k in ('base', 'broken', 'control', 'both'))
    if not ctl or not both:
        return None, 'no CONTROL in the break file: that another copy was read is not shown'
    says = b.get('SAYS', ())
    if not same(base, ctl, says):
        return False, 'breaking only the other copy already changes the mount (%s)' % went(ctl)
    if same(base, both, says):
        return False, 'with both copies broken the mount is still as the base\'s: no copy is needed'
    x, y = base.get('walk'), both.get('walk')
    return same(base, brk, says), 'the other copy broken alone: as the base; both broken: mount %s%s' % (
        went(both), '' if went(both) != 'ok' else ', ' + short('; '.join(new_errors(x, y) + diff(x, y, says)), 200))


def mode_of(entry, own):
    """The mounts an entry speaks of: 'ro', 'rw' or 'any'."""
    dep = str(entry.get('depends_on') or '')
    ro, rw = re.search(r'\bro\b|read-only', dep), re.search(r'\brw\b|read-write', dep)
    return own.get('mode') or ('rw' if entry['path'] == 'write' else 'any' if bool(ro) == bool(rw) else 'ro' if ro else 'rw')


def write_words(b, A, B, met, obs, facts):
    """The words of a `write` entry: A the base's read-write run, B the broken image's."""
    words, says = [], tuple(b.get('SAYS', ()))
    ops = [(o, x, y) for (o, x), (_, y) in zip(A.get('ops', []), B.get('ops', []))]
    failed = [(o, y) for o, x, y in ops if y != 'ok' and x == 'ok']
    if any(x != 'ok' for _, x, _ in ops):
        words.append('the write fails on the base')
        facts.append('ON THE BASE: ' + short([(o, x) for o, x, _ in ops if x != 'ok']))
    facts.append('write: ' + (short('; '.join('%s: %s' % (' '.join(map(str, o)), y) for o, _, y in ops)) or 'mount and unmount only'))
    if failed:
        words.append('error-on-access')
    if B.get('ro after') and not A.get('ro after') or any(y == 'EROFS' for _, y in failed):
        words.append('goes-read-only')
    late = minus(warnings(B, *PHASES[2:]), warnings(A, *PHASES[2:]))
    if late:
        words.append('warn-continue')
        facts.append('kernel: ' + short(' / '.join(late), 400))
    for k in ('walk after', 'again'):
        if not A.get(k) or not B.get(k):
            continue
        if B[k].get('mount', 'ok') != 'ok':
            words.append('other-result')
            facts.append('the image after unmount does not mount: ' + B[k]['mount'])
            continue
        e, d = [x for x in new_errors(A[k], B[k]) if x not in met], diff(A[k], B[k], says)
        if e or d:
            facts.append('%s: %s' % ({'again': 'mounted again'}.get(k, k), short('; '.join(e + d), 300)))
            if not failed:          # after a failed write the difference is the write's
                words.append('other-result')
    facts += obs.get('after facts', [])
    return words


def reader_row(b, i, entry, obs, only_mount):
    """(observed words, verdict, facts) of one expected reader entry."""
    path, word, says, own = entry['path'], entry['action'], tuple(b.get('SAYS', ())), b.get('ENTRIES', {}).get(i, {})
    mode, opts = mode_of(entry, own), own.get('opts', b.get('OPTIONS', ''))
    kinds = {k + '/%d' % i if own.get('state') else k: k for k in ('base', 'broken', 'control', 'both')}
    seen = {(kinds[x[0]], x[1]): v for x, v in obs.items() if isinstance(x, tuple) and x[2] == opts and x[0] in kinds}
    use = 'rw' if mode == 'rw' else 'ro'
    A, B, rwA, rwB = seen['base', use], seen['broken', use], seen['base', 'rw'], seen['broken', 'rw']
    words, facts = [], ['%s%s mount%s: %s (base %s)' % ('in the state of ENTRIES: ' if own.get('state') else '', use, ' -o ' + opts if opts else '', went(B), went(A))]
    for x in (A, B, rwA, rwB):
        if 'fault' in x:
            return ['not run'], 'unclear', ['the harness failed in the guest: ' + x['fault']]
    crash = next((x for x in ((B, rwB) if mode == 'any' else (B,)) if 'oops' in x), None)
    if crash:
        if 'oops' in A or 'oops' in rwA:
            return ['oops'], 'unclear', facts + ['THE BASE DOES SO TOO; ' + crash['oops'] + ': ' + short(' / '.join(crash['oops_log']), 400)]
        told = facts + [crash['oops'] + ': ' + short(' / '.join(crash['oops_log']), 400)]
        seen_word = 'hangs' if crash['oops'] == 'hang' else 'crashes'
        if crash.get('mount') == 'ok' and path == 'mount':          # the mount came back, so what never ends is an access after it
            return ['not-detected'], 'fill-in' if word == 'unobserved' else 'agree' if word == 'not-detected' else 'differs', told + ['the mount itself came back']
        if path == 'read' and word != seen_word and any(e['path'] == 'read' and e['action'] == seen_word for _, e in entries_of(b, 'reader')):
            return ['not reached'], 'unclear', told + ['another read entry holds the %s; this access came after it and was not tried' % crash['oops']]
        return [seen_word], 'fill-in' if word == 'unobserved' else 'agree' if word == seen_word else 'differs', told
    if went(A) != 'ok':
        return ['the base does not mount'], 'unclear', facts + ['kernel, the broken image only: ' + short(' / '.join(minus(warnings(B, 'mount'), warnings(A, 'mount'))), 400)]
    said = minus(warnings(B, 'mount'), warnings(A, 'mount'))
    if went(B) != 'ok':
        words.append('refuses')
        facts.append('kernel: ' + short(' / '.join(said), 400))
    elif use == 'rw' and B.get('ro') and not A.get('ro'):
        words += ['refuses', 'read-only-only'] if path == 'write' else ['read-only-only']
        facts.append('the read-write mount comes up read-only')
    else:
        met, other = new_errors(A['walk'], B['walk']), diff(A['walk'], B['walk'], says)
        if mode != 'rw':
            facts.append('rw mount: %s%s (base %s)' % (went(rwB), ' read-only' if rwB.get('ro') else '', went(rwA)))
        if path == 'write':
            words += write_words(b, A, B, met, obs, facts)
        elif path == 'mount':
            if mode == 'any' and went(rwA) == 'ok' and not rwA.get('ro') and (went(rwB) != 'ok' or rwB.get('ro')):
                words.append('read-only-only')
            if said:
                words.append('warn-continue')
                facts.append('kernel: ' + short(' / '.join(said), 400))
            if met or other:
                facts.append('walk: ' + short('; '.join(met + other), 300))
                if not words and only_mount:
                    words.append('other-result')
            late = minus(warnings(B, *READING), warnings(A, *READING)) if use == 'ro' else []
            if late:
                facts.append('later, not at the mount, the kernel says: ' + short(' / '.join(late), 300))
        else:
            phases = READING if use == 'ro' else READING[:1]        # of a read-write run the unmount is the write entry's
            late = minus(warnings(B, *phases), warnings(A, *phases))
            if met:
                words.append('error-on-access')
                facts.append('errors: ' + short('; '.join(met), 300))
                if b.get('SUBJECT') and not any(e.startswith(b['SUBJECT']) for e in met):
                    facts.append('NOT AT THE SUBJECT ' + b['SUBJECT'])
            if late:
                words.append('warn-continue')
                facts.append('kernel: ' + short(' / '.join(late), 400))
            if endless(B['walk']) and not endless(A['walk']):
                words.insert(0, 'hangs')
                facts.append('a listing does not end by itself; the walk cut it off')
            if other:
                facts.append('walk: ' + short('; '.join(other), 300))
                if not met:
                    words.append('other-result')
            if said:
                facts.append('at mount the kernel says: ' + short(' / '.join(said)))
        if not set(words) - {'warn-continue'} and (word == 'uses-redundant-copy' or b.get('CONTROL')):
            proved, how = fallback(b, seen, use)
            facts.append(how)
            if proved:
                words.insert(0, 'uses-redundant-copy')
            elif proved is None:
                return words or ['as the base'], 'unclear', facts
    words = list(dict.fromkeys(words)) or ['not-detected']
    verdict = ('unclear' if 'the write fails on the base' in words else 'fill-in' if word == 'unobserved' else
               'agree' if word in words else 'differs')
    if verdict == 'agree' and path == 'mount' and 'read-only-only' in words and word != 'read-only-only' and not any(
            e['action'] in ('read-only-only', 'refuses') and mode_of(e, {}) != 'ro' for _, e in entries_of(b, 'reader')):
        verdict = 'differs'
        facts.append('no entry says that the read-write mount is refused')
    return words, verdict, facts


def problem_seen(problem, lines):
    """Whether the lines hold the record's `problem` text (printf words stand for anything); of several texts, each one."""
    parts = re.split(r'\s*(?:/|;)\s+(?=(?:Warning|Error): )', problem)
    if len(parts) > 1:
        return all(problem_seen(x, lines) for x in parts)
    want = re.sub(r'^udfinfo: ', '', problem.strip().strip('\'"`'))
    pattern = '.*'.join(re.escape(x) for x in re.split(r'%[-0-9.]*[a-z]+|\.\.\.|<[^>]*>', want))
    return any(re.search(pattern, x) for x in lines)


def checker_row(entry, a, b):
    word, new, w = entry['action'], minus(b['stderr'], a['stderr']), checker_word(b)
    seen = w if w not in ('clean', 'report-only') or b['exit'] != a['exit'] else 'report-only' if new else 'not-detected'
    facts = ['udfinfo exit %d (base %d)' % (b['exit'], a['exit'])]
    if new:
        facts.append('says: ' + short(' / '.join(new), 400))
    lines = ['-' + x for x in minus(a['stdout'], b['stdout'])] + ['+' + x for x in minus(b['stdout'], a['stdout'])]
    if lines:
        facts.append('prints: ' + short(' '.join(lines)))
    if entry.get('tool') not in (None, 'udfinfo'):
        return [seen], 'unclear', facts + ['the record names the tool ' + str(entry['tool'])]
    if word == 'unobserved':
        return [seen], 'fill-in', facts
    problem = str(entry.get('problem') or '')
    if word == seen and word in ('report-only', 'abort') and problem not in ('', 'none') and not problem_seen(problem, b['stderr']):
        return [seen], 'differs', facts + ['the record\'s problem text is not among the lines: ' + short(problem, 120)]
    return [seen], 'agree' if word == seen else 'differs', facts


def message_index(records):
    """[(message text, invariant)]: the messages the records name for each invariant."""
    out = []
    for r in records.values():
        if r.get('status') != 'retired' and r.get('break'):
            texts = {str(e.get('problem') or '') for e in r['expected'].get('checker') or [] if e['action'] in ('report-only', 'abort')}
            texts |= {x for b in as_list(r['break']) for x in b.get('exercises') or [] if ' ' in x}
            out += [(t, r['id']) for t in texts if len(t) > 12]
    return out


# ---------------------------------------------------------------- output

class Table:
    """The rows by element; the file is written anew each time, rows of elements not run are kept."""
    def __init__(self, path, head, keep):
        self.path, self.head, self.rows, self.count = path, head, {}, Counter()
        if keep and os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                for line in f.read().splitlines()[1:]:
                    self.rows.setdefault(tuple(line.split('\t')[:2]), []).append(line)

    def put(self, name, n, rows):
        self.rows[name, str(n)] = ['\t'.join(' '.join(str(c).split()) for c in r) for r in rows]
        self.count.update(r[self.head.index('verdict')] for r in rows)

    def write(self):
        with open(self.path + '.part', 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(['\t'.join(self.head)] + [x for k in sorted(self.rows) for x in self.rows[k]]) + '\n')
        os.replace(self.path + '.part', self.path)


def save_json(folder, name, obj):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name + '.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, indent=1, default=str)


# ---------------------------------------------------------------- the breaks

def entries_of(b, side):
    """[(index, entry)] of the expected entries that speak of this element."""
    out = []
    for i, e in enumerate(b['record']['expected'].get(side) or []):
        nums = re.findall(r'\d+', str(e.get('element') if e.get('element') is not None else ''))
        if not nums or str(b['ELEMENT']) in nums:
            out.append((i, e))
    return out


def prepare(b, bases, folder):
    """Makes the images of a break file: b['paths'] and b['made'], or b['bad'] = (verdict, why)."""
    b['bad'] = b['made'] = None
    res = b['base result'] = bases.results.get(b['base name'], ('not-built', 'no recipe ' + b['BASE']))
    path = bases.images(b['base name'] or '').get(b.get('IMAGE', 'img'))
    if not path:
        b['bad'] = ('base-fails', 'base %s: %s: %s' % (b['BASE'], *res))
        return
    try:
        b['made'], data = images_of(b, path)
        del data['base']
        for i, e in b.get('ENTRIES', {}).items():
            if e.get('state'):
                data.update({'%s/%d' % (k, i): v for k, v in images_of(b, path, e['state'])[1].items()})
        b['paths'] = {'base': path, **{k: os.path.join(folder, '%s.%s.img' % (b['name'], k.replace('/', '-'))) for k in data}}
        for k in data:
            write_bytes(b['paths'][k], data[k])
    except BadBreak as x:
        b['bad'] = ('bad-edit', str(x))
    except Exception as x:
        at = [l.strip() for l in traceback.format_exc().splitlines() if l.startswith('  File')][-1]
        b['bad'] = ('bad-edit', 'the break file failed: %s: %s (%s)' % (type(x).__name__, x, at))


def run_breaks(todo, recipes, a, work, env, table, records):
    bases, vm, index, spent, need, checked = Bases(work, env, a.editor), VM(work, a.run_timeout), message_index(records), Counter(), {}, {}
    for b in todo:
        r = recipes.get(b['BASE'])
        if 'HOST' in b or 'GUEST' in b:
            r = {'name': 'own-' + b['name'], 'WRITER': (), 'CHECKS': [('avdp', 0, 2, 2)], **{k: b[k] for k in ('HOST', 'GUEST') if k in b}}
        b['base name'] = r and r['name']
        if r:
            need[r['name']] = r
    t = time.monotonic()
    bases.build(need.values(), vm=not a.host_only)
    spent['bases'] = time.monotonic() - t
    for start in range(0, len(todo), GROUP):
        group, runs, folder, t = todo[start:start + GROUP], Runs(), tempfile.mkdtemp(prefix='group.', dir=work), time.monotonic()
        for b in group:
            prepare(b, bases, folder)
            if b['bad']:
                continue
            for k in ('base', 'broken'):
                if b['paths'][k] not in checked:
                    checked[b['paths'][k]] = udfinfo(b['paths'][k], env)
            b['keys'], plain = {}, b.get('OPTIONS', '')
            for opts in {plain} | {e.get('opts', plain) for e in b.get('ENTRIES', {}).values()}:
                for k, p in b['paths'].items():
                    probe = [b['SUBJECT']] if b.get('SUBJECT') else []
                    b['keys'][k, 'ro', opts] = runs.add(p, opts, probe=probe)
                    b['keys'][k, 'rw', opts] = runs.add(p, opts, True, b.get('WRITE', ()), probe)
        spent['edit and udfinfo'] += time.monotonic() - t
        t = time.monotonic()
        seen = {} if a.host_only else vm.run(list(runs.runs.values()), os.path.join(folder, 'after'))
        spent['guest'] += time.monotonic() - t
        for b in group:
            finish(b, seen, checked, folder, a, env, table, index)
        table.write()
        shutil.rmtree(folder)
    return spent, vm


def after_facts(b, folder, info, env):
    """What the read-write run left in the image: the broken fields, and udfinfo's word on it."""
    facts, plain = [], b.get('OPTIONS', '')
    after = {k: os.path.join(folder, 'after', b['keys'][k, 'rw', plain] + '.img') for k in ('base', 'broken')}
    if not all(map(os.path.exists, after.values())):
        return facts, None
    with open(after['broken'], 'rb') as h:
        d = h.read()
    for f, field in zip(b['made']['edits'], b['made']['field']):
        now = b''.join(d[o:o + n] for o, n in field).hex()
        if now != f['read back']:
            facts.append('after unmount %s holds %s' % (f['edit'], short(now, 24)))
    later = {k: udfinfo(p, env) for k, p in after.items()}
    left = minus(later['broken']['stderr'], later['base']['stderr'])
    if left != minus(info[1]['stderr'], info[0]['stderr']):
        facts.append('udfinfo after unmount: ' + (short(' / '.join(left)) or 'as the base'))
    return facts, later


def finish(b, seen, checked, folder, a, env, table, index):
    """The rows and the JSON of one element."""
    key, rows = [b['ID'], b['ELEMENT']], []
    if b['bad']:
        table.put(*key, [[*key, 'break', '-', '-', '-', '-', b['bad'][0], '-', b['bad'][1]]])
        b['verdicts'] = [b['bad'][0]]
        return
    info, plain = [checked[b['paths'][k]] for k in ('base', 'broken')], b.get('OPTIONS', '')
    heard = minus(info[1]['stderr'], info[0]['stderr'])
    full = {'id': b['ID'], 'element': b['ELEMENT'], 'note': b.get('NOTE'), 'base': b['BASE'], 'base result': b['base result'], 'break': b['made'],
            'udfinfo base': info[0], 'udfinfo broken': info[1]}
    obs = {k: seen[v] for k, v in b['keys'].items()} if seen else {}
    if seen:
        for (k, m, o), x in obs.items():
            tell_block_size(obs['base', 'ro', o], [x])
        for m in ('ro', 'rw'):
            heard += [t for t in minus(warnings(obs['broken', m, plain], *PHASES), warnings(obs['base', m, plain], *PHASES)) if t not in heard]
        facts, full['udfinfo after the read-write run'] = b['after'] if 'after' in b else after_facts(b, folder, info, env)
        full['after facts'] = facts
        full['mounts'] = {'%s %s%s' % (k, m, ' -o ' + o if o else ''): v for (k, m, o), v in obs.items()}
        obs['after facts'] = facts
    listed, other = set(b['element'].get('also_breaks') or []) | {b['ID']}, {}
    for line in heard:
        ids = sorted({i for t, i in index if problem_seen(t, [line])})
        if ids and not set(ids) & listed:
            other[line] = ids
    text = '; '.join('%s [%s]' % (short(k, 80), ' '.join(x.replace('UDF-INV-', '') for x in v[:4])) for k, v in other.items()) or '-'
    full['messages of other invariants, not in also_breaks'] = other
    expected = entries_of(b, 'reader') if seen else []
    for i, e in expected:
        if e['path'] == 'write' and 'WRITE' not in b:
            words, verdict, facts = ['not run'], 'unclear', ['the break file has no WRITE']
        elif e['path'] not in ('mount', 'attach', 'open', 'read', 'write'):
            words, verdict, facts = ['not run'], 'unclear', ['unknown path']
        else:
            words, verdict, facts = reader_row(b, i, e, obs, all(x['path'] == 'mount' for _, x in expected))
        rows.append([*key, 'reader', i, e['path'], e['action'], ', '.join(words), verdict, text, '; '.join(facts)])
    for i, e in entries_of(b, 'checker'):
        words, verdict, facts = checker_row(e, *info)
        rows.append([*key, 'checker', i, '-', e['action'], ', '.join(words), verdict, text, '; '.join(facts)])
    notes = ['edit: ' + ', '.join('%s %s->%s' % (f['edit'], short(f['old'], 24), short(f['new'], 24)) for f in b['made']['edits'][:4])] + b['made']['notes']
    if b['base result'][0] != 'made':
        notes.append('THE BASE RECIPE IS %s: %s' % b['base result'])
    if rows:
        rows[0][-1] = '; '.join(notes + [rows[0][-1]])
    full['rows'] = [dict(zip(HEAD, r)) for r in rows]
    save_json(a.observations, b['name'], full)
    table.put(*key, rows)
    b['verdicts'] = [r[HEAD.index('verdict')] for r in rows]


# ---------------------------------------------------------------- the cases

def case_words(ro, rw):
    """(words, facts) of an image as a reader meets it."""
    for x in (ro, rw):
        if 'fault' in x:
            return ['not run'], ['the harness failed in the guest: ' + x['fault']]
        if 'oops' in x:
            return ['oops'], [x['oops'] + ': ' + short(' / '.join(x['oops_log']), 400)]
    words, facts = [], ['ro mount %s, rw mount %s%s' % (went(ro), went(rw), ' read-only' if rw.get('ro') else '')]
    said = warnings(ro, 'mount', *READING)
    if went(ro) != 'ok':
        words.append('refuses')
    else:
        if ro['walk']['errors']:
            words.append('error-on-access')
            facts.append('errors: ' + short('; '.join(' '.join(e) for e in ro['walk']['errors'])))
        if went(rw) != 'ok' or rw.get('ro'):
            words.append('read-only-only')
        if said:
            words.append('warn-continue')
        more = minus(warnings(rw, *PHASES), said + said)        # a rw run mounts and walks twice
        if more:
            facts.append('kernel, rw only: ' + short(' / '.join(more)))
    if said:
        facts.append('kernel: ' + short(' / '.join(said), 400))
    return words or ['reads-as-valid'], facts


def view(o):
    """The walk in one line, for the judgement of logical_effect."""
    out = []
    for p, n in (o.get('walk') or {'nodes': {}})['nodes'].items():
        if p == '(statfs)':
            out.append('%s of %s blocks of %s free' % (n['bfree'], n['blocks'], n['bsize']))
        else:
            out.append('%s %s %s%s' % (p, n.get('mode'), n.get('size'), ' -> ' + n['target'] if 'target' in n else ' sha256 ' + n['sha256'][:12] if 'sha256' in n else ''))
    return short('; '.join(out), 500)


def case_options(case):
    """The mount options of reader_parameters (a value's first word), and a note where the value is prose."""
    opts, note = [], []
    for k, v in (case.get('reader_parameters') or {}).items():
        name, first = k.partition(':')[2], (str(v).split() or [''])[0]
        if k.startswith('mount:') and name != 'rw':
            opts.append(name if first.lower() == 'true' else '%s=%s' % (name, first))
        if str(v) != first:
            note.append('%s is prose in the record: %s' % (k, v))
    return ','.join(opts), note


def finish_case(r, case, note, images, opts, seen, a, built, table):
    rows, exp = [], case['expected']
    full = {'id': r['CASE'], 'route': r['ROUTE'], 'build': built, 'options': opts, 'expected': exp, 'images': {}}
    for n, ro, rw, info in images:
        key, full['images'][n] = [r['CASE'], r['ROUTE'], n], {'udfinfo': info}
        if seen:
            tell_block_size(seen[ro], [seen[ro], seen[rw]])
            words, facts = case_words(seen[ro], seen[rw])
            want = exp['reader']
            verdict = 'unclear' if words == ['not run'] else 'fill-in' if want == 'unobserved' else 'agree' if want in words else 'differs'
            if want == 'uses-redundant-copy' and went(seen[ro]) == 'ok':
                verdict = 'unclear'
                facts.append('whether another copy was read is to be judged from the messages')
            elif verdict == 'agree' and 'read-only-only' in words and want != 'read-only-only':
                facts.append('ALSO read-only-only')
            facts = ['THE BUILD CHECK SAYS %s: %s' % built] * (built[0] != 'made') + ['-o ' + opts] * bool(opts) + facts + note
            rows.append(key + ['reader', want, ', '.join(words), verdict, '; '.join(facts),
                               'to judge: %s || shown: %s' % (short(exp.get('logical_effect', ''), 400), view(seen[ro]))])
            full['images'][n].update(ro=seen[ro], rw=seen[rw])
        w, want = checker_word(info), exp.get('checker', 'unobserved')
        w = 'no-change' if w == 'clean' else w
        rows.append(key + ['checker', want, w, 'fill-in' if want == 'unobserved' else 'agree' if want == w else 'differs',
                           'udfinfo exit %d%s' % (info['exit'], '; says: ' + short(' / '.join(info['stderr']), 400) if info['stderr'] else ''), '-'])
    save_json(a.observations, r['name'], full)
    table.put(r['CASE'], r['ROUTE'], rows)


def run_cases(todo, cases, a, work, env, table):
    bases, vm, spent = Bases(work, env, a.editor), VM(work, a.run_timeout), Counter()
    for start in range(0, len(todo), CASE_GROUP):
        group, runs, jobs, folder = todo[start:start + CASE_GROUP], Runs(), [], tempfile.mkdtemp(prefix='group.', dir=work)
        t = time.monotonic()
        bases.build(group, vm=not a.host_only)
        spent['bases'] += time.monotonic() - t
        t = time.monotonic()
        for r in group:
            case, images = cases.get(r['CASE']), bases.images(r['name'])
            if not case or not images:
                why = '%s: %s' % bases.results[r['name']] if case else 'no such case'
                table.put(r['CASE'], r['ROUTE'], [[r['CASE'], r['ROUTE'], '-', 'build', '-', '-', 'no-image', why, '-']])
                continue
            opts, note = case_options(case)
            jobs.append((r, case, note, [(n, runs.add(p, opts), runs.add(p, opts, True), udfinfo(p, env))
                                         for n, p in images.items() if n == 'img' or 'img' not in images or r.get('MOUNTALL')], opts))
        spent['udfinfo'] += time.monotonic() - t
        t = time.monotonic()
        seen = {} if a.host_only else vm.run(list(runs.runs.values()), os.path.join(folder, 'after'))
        spent['guest'] += time.monotonic() - t
        for r, case, note, images, opts in jobs:
            finish_case(r, case, note, images, opts, seen, a, bases.results[r['name']], table)
        table.write()
        shutil.rmtree(folder)
        for r in group:
            shutil.rmtree(os.path.join(bases.store, r['name']), ignore_errors=True)
    return spent, vm


# ---------------------------------------------------------------- main

def rescore(todo, cases, a, table, records):
    """finish() and finish_case() over the stored observations instead of a run."""
    index, before = message_index(records or {}), {k: list(v) for k, v in table.rows.items()}
    for x in todo:
        path = os.path.join(a.observations, x['name'] + '.json')
        if not os.path.exists(path):
            x['verdicts'] = []
            continue
        with open(path, encoding='utf-8') as f:
            full = json.load(f)
        if a.cases:
            seen = {(n, m): i[m] for n, i in full['images'].items() for m in ('ro', 'rw') if m in i}
            opts, note = case_options(cases[x['CASE']])
            if opts != full['options']:
                print('needs a new run, the options changed:', x['name'], full['options'], '->', opts)
                continue
            finish_case(x, cases[x['CASE']], note, [(n, (n, 'ro'), (n, 'rw'), i['udfinfo']) for n, i in full['images'].items()], opts, seen, a, tuple(full['build']), table)
            continue
        seen, facts = {}, full.get('after facts')
        for k, v in full.get('mounts', {}).items():
            kind, mode, _, opts = re.fullmatch(r'(\S+) (ro|rw)( -o (.*))?', k).groups()
            seen[kind, mode, opts or ''] = v
        if facts is None:               # observations of before 2026-12-22 have them in the write rows only
            facts = list(dict.fromkeys(t for r in full['rows'] if r['path'] == 'write'
                                       for t in re.findall(r'(?:^|; )((?:after unmount |udfinfo after unmount: ).*?)(?=; after unmount |; udfinfo after unmount: |$)', r['facts'])))
        x.update({'bad': None, 'base result': tuple(full['base result']), 'made': full['break'], 'paths': {'base': 'base', 'broken': 'broken'},
                  'keys': {k: k for k in seen}, 'after': (facts, full.get('udfinfo after the read-write run'))})
        finish(x, seen, {'base': full['udfinfo base'], 'broken': full['udfinfo broken']}, '', a, {}, table, index)
    head, w, v = table.head, table.head.index('observed'), table.head.index('verdict')
    for k in sorted(table.rows):
        for o, n in zip(before.get(k, []), table.rows[k]):
            o, n = o.split('\t'), n.split('\t')
            if (o[w], o[v]) != (n[w], n[v]):
                print('\t'.join([*n[:w], '%s (%s) -> %s (%s)' % (o[w], o[v], n[w], n[v])]))
    table.write()


def pick(items, ids, names):
    """The items one of whose names is asked for; every id must name one."""
    want = set(filter(None, ids.split(',')))
    if not want:
        return items
    out = [x for x in items if want & set(names(x))]
    missing = want - {n for x in out for n in names(x)}
    if missing:
        sys.exit('breakcheck: nothing for ' + ', '.join(sorted(missing)))
    return out


def main():
    ap = argparse.ArgumentParser(description='see the header of this script')
    ap.add_argument('--run-timeout', type=int, default=60)
    for name in ('cases', 'host-only', 'keep', 'rescore'):
        ap.add_argument('--' + name, action='store_true')
    ap.add_argument('--ids', default='')
    ap.add_argument('--out')
    ap.add_argument('--observations')
    ap.add_argument('--breaks', default=os.path.join(HERE, 'breaks'))
    ap.add_argument('--recipes', default=os.path.join(HERE, 'recipes'))
    ap.add_argument('--editor', default=bc.EDITOR)
    a = ap.parse_args()
    a.out = a.out or ('cases.tsv' if a.cases else 'breaks.tsv')
    a.observations = a.observations or re.sub(r'\.tsv$', '', a.out) + '-json'
    a.editor = os.path.abspath(a.editor)
    recipes = bc.load([os.path.abspath(a.recipes)])
    if a.cases:
        cases = catalog('cases.jsonl')
        todo = pick([r for r in recipes if not r['CASE'].startswith('SELFTEST')], a.ids, lambda r: (r['name'], r['CASE']))
    else:
        records = catalog('invariants.jsonl')
        todo = load_breaks(os.path.join(HERE, 'breaks', 'selftest'), records) + load_breaks(os.path.abspath(a.breaks), records)
        todo = [b for b in todo if not b.get('SLOW') or 'SELFTEST' in a.ids]
        todo = pick(todo, a.ids, lambda b: (b['name'], b['ID'], 'SELFTEST' if 'EXPECT' in b else b['ID']))
    os.nice(19)
    for s in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda *_: sys.exit(1))
    env, table = dict(os.environ, LC_ALL='C.UTF-8'), Table(a.out, CASE_HEAD if a.cases else HEAD, bool(a.ids) or a.rescore)
    if a.rescore:
        return rescore(todo, cases if a.cases else None, a, table, None if a.cases else records)
    work, began = tempfile.mkdtemp(prefix='breakcheck.', dir='/var/tmp'), time.monotonic()
    try:
        if a.cases:
            spent, vm = run_cases(todo, cases, a, work, env, table)
        else:
            spent, vm = run_breaks(todo, {r['name']: r for r in recipes}, a, work, env, table, records)
    finally:
        if a.keep:
            print('work folder kept:', work)
        else:
            shutil.rmtree(work, ignore_errors=True)
    failed, broken = [], 0
    if not a.cases:
        failed = [b['name'] for b in todo if 'EXPECT' in b and (set(b['verdicts']) != {b['EXPECT']} or b.get('HEARD', '') not in ''.join(table.rows[b['ID'], str(b['ELEMENT'])]))]
        broken = sum(b['verdicts'][:1] in (['bad-edit'], ['base-fails']) for b in todo if 'EXPECT' not in b)
    print('%d elements; rows: %s; %d boots; seconds: %s, all %d%s -> %s' % (
        len(todo), ', '.join('%s %d' % kv for kv in sorted(table.count.items())), vm.boots,
        ', '.join('%s %d' % kv for kv in spent.items()), time.monotonic() - began,
        '; SELFTEST FAILED: ' + ' '.join(failed) if failed else '', a.out))
    return 1 if failed and not a.host_only or broken else 0


if __name__ == '__main__':
    sys.exit(main())
