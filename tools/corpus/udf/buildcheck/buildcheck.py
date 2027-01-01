#!/usr/bin/env python3
"""Settle by running whether the builds of the UDF catalog make the forms their records claim.

Run in WSL Ubuntu as root (corpus-host-setup done: udftools and kernel 7.3-all, /opt/corpus/vm/vm-run.sh; for older
recipes also setup-older-tools.sh, setup-older-kernels.sh and write-env.sh):
  wsl -d Ubuntu -u root -- python3 -I <this file> [--out results.tsv] [--ids UDF-VAL-EXTENT-004,UDF-VAL-DIR-004-r1] [--recipes DIR]...
                                                   [--pinned | --older] [--editor udfedit.py] [--list] [--keep]
  no --ids   rerun all recipes and rewrite --out (default ./results.tsv)
  --ids      run only these cases (ID or ID-rN); their rows in --out are replaced, the others kept
  --recipes  folder of recipes (default the one beside this script); may be given more than once, names must be unique
  --pinned   run only the recipes without WRITER; rows of the others in --out are kept
  --older    run only the recipes with WRITER; rows of the others in --out are kept
  --editor   the UDF field editor for EDITS recipes (default .claude/skills/corpus-udf/scripts/udfedit.py of this checkout; it
             imports tools/corpus/common/tally_udf.py four folders above itself)
  --list     print the recipes and stop
  --keep     keep the work folder (debugging; its path is printed)
Exit 0 when every recipe got a result, none is 'error' and every SELFTEST recipe is 'not-made'; else 1.

results.tsv: id, route, where (host | guest), writer (the env-udf.tsv rows used), result, detail. Result of a route:
  made           every check holds
  not-made       the build command fails (its last output), a check differs (expected and found bytes), or the recipe
                 panicked, oopsed or hung the guest in two boots (the guest's last lines); a JOB operation fails (its errno, the
                 kernel log's last lines); an edit names what the base does not have
  not-checkable  the recipe says why (NOTCHECKABLE): hand-dependent, timing, no claim bytes can show
  error          fault of the harness, the VM or the recipe's WRITER (also a build over 120 s), never a verdict on the record

Guest recipes: those of one kernel share boots, at most 40 per boot, one boot at a time. A recipe that stops the guest
(panic, oops, or no progress for 150 s) does not lose the others: the finished ones keep their results, it and the
rest run in a new boot.

The 2.6 kernels boot with corpus-host-setup's old-vm.sh, which runs its own job language and no shell: a recipe for one of
them has HOST (makes the base images) and JOB, never GUEST. One VM per recipe, one at a time; a VM that ends before the job
does is tried once more on fresh base images, then 'not-made' if the job had started, else 'error'.

Field edits: a recipe with HOST and EDITS makes the base on the host and changes it with the field editor of Phase 2 (udfedit.py,
--tag per the checksum handling). The raw reader (udfraw.py) shares no code with the editor.

Recipe: recipes/<ID>-r<route>.py, Python assignments only:
  CASE    case name, or UDF-BASE-NNN for a base that is no case            ROUTE   index of the route in the record's build list
  WRITER  (optional) tuple of rows of /opt/corpus/env-udf.tsv used besides the pinned ones: ('linux@4.4',) boots that
          kernel, ('udftools@1.3',) makes $MKUDFFS, $UDFLABEL, $WRUDF and $CDRWTOOL that release's; both may be given.
          BY      (optional) the writer of a HOST route that is not udftools, a row of env-udf.tsv: 'genisoimage' sets $GENISOIMAGE
          and is the name in the writer column.
          Without WRITER everything is the pinned udftools 2.3 and Linux 7.3. $MKUDFFS_LATEST is always 2.3. A tool the
          release does not have is a path that does not exist.
  HOST    sh script for a mkudffs route, run on the host          (exactly one of HOST, GUEST or NOTCHECKABLE)
  JOB     (with HOST, 2.6 WRITER) text of an old-vm.sh job (corpus-host-setup, "Kernel steps on a 2.6 kernel"), run on the
          images HOST left; IMAGES (default ('img',)) names those the job calls @D1, @D2, ... in this order
  EDITS   (with HOST) list of dicts as record-format section 4 writes a field edit: structure, field, offset (into the
          structure), size, value (int, little-endian; or bytes of that size), plus at (udfedit's WHERE for the structure:
          anchor:256, main:pvd, lvid, fsd, path:/f, ...) and optionally image (default img). Consecutive edits with one
          (image, at) are one editor call, so a checksum is recomputed once.
  CHECKSUM (with EDITS) 'recompute' (tag CRC and checksum), 'leave-stale' or 'none'
  GUEST   sh script for a Linux driver route, run in the VM, each in its own folder
          Scripts run with 'sh -eu' in an empty folder; they leave *.img there. $MKUDFFS, $UDFLABEL, $WRUDF, $CDRWTOOL
          and $MKUDFFS_LATEST name the tools; in the guest /mnt is a free mount point and loop devices exist (mount -o loop).
  CHECKS  list of (locator, offset, size, expected): what the RECORD claims, never what the image shows.
          locator   [image!]name, image defaults to img (img.img): avdp[:<block>|N-256|N] (default 256), vds:T, rvds:T, pvd, pd, lvd, pmap:n,
                    seq:n, rseq:n (block n of the main or reserve volume descriptor sequence extent), nfids:/dir (FIDs, 4 bytes),
                    lvid, lvidiu, fsd, st:i, vatfe, vat (VAT file data), sbd, fe:/path, data:/path, fid:/dir/name,
                    fidpos:/dir/name (offset of the FID in its directory's data), ad:/path:n, nads:/path
          offset    bytes from the start of the structure; negative counts from its end
          size      field size in bytes
          expected  int (little-endian), bytes, ('mask', m, v), ('ne', v), or a function of the image returning one of
                    int or bytes (udfraw.Image; for claims that relate two fields). It gets the image of its own check;
                    i.get('b!lvd') reads a structure of image b from any of them, i.get('lvd') of the image given
  SESSION (optional) {image: first block of its session}: that image's block 256 is counted from there ({'img': 1024})
  An image is read from the anchor at block 256, else 512, N or N-256; 'avdp' itself is always the block it names. Files
  are followed through type 1, sparable and virtual partition maps, not through a metadata partition.
  Example (recipes/UDF-BASE-001-r0.py):
    CASE = 'UDF-BASE-001'; ROUTE = 0
    GUEST = '''
    truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
    mount -t udf -o loop,noadinicb,shortad img.img /mnt
    head -c 512 /dev/zero | tr '\\0' A >/mnt/f; sync; umount /mnt
    '''
    CHECKS = [('fe:/f', 34, 2, ('mask', 7, 0)), ('ad:/f:0', 0, 4, 512)]
Keep images small (a few MiB): the guest holds them in its memory, and the reader loads each whole.
"""
import argparse
import glob
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from udfraw import Image, NotFound  # noqa: E402

ENV = '/opt/corpus/env-udf.tsv'
VMRUN = '/opt/corpus/vm/vm-run.sh'
OTHER = {'genisoimage': 'GENISOIMAGE'}      # writers of BY: env-udf.tsv row, tool variable
TOOLS = {'MKUDFFS': 'mkudffs', 'UDFLABEL': 'udflabel', 'WRUDF': 'wrudf', 'CDRWTOOL': 'cdrwtool'}
PER_BOOT, STALL = 40, 150
OOPS = 'BUG:|Oops|general protection fault|kernel BUG at|Unable to handle'


# words after the operation, by old-vm job operation (oldjob.c): a wrong count would end the job with EINVAL, which reads as a
# refusal of the kernel
JOB_OPS = {'mount': (4,), 'remount': (2,), 'umount': (1,), 'mkdir': (1,), 'rmdir': (1,), 'create': (1,), 'rm': (1,),
           'rename': (2,), 'link': (2,), 'symlink': (2,), 'mknod': (2, 4), 'fill': (3,), 'write': (4,), 'append': (3,),
           'pwrite': (3,), 'truncate': (2,), 'fallocate': (4,), 'chmod': (2,), 'chown': (3,), 'utime': (2, 3), 'setxattr': (4,),
           'removexattr': (2,), 'fsync': (1,), 'sync': (0,), 'drop_caches': (0,), 'stat': (1,), 'quotaoff': (2,),
           'shutdown': (1, 2), 'poweroff': (0,)}
CHECKSUM = {'recompute': 'both', 'leave-stale': 'none', 'none': 'none'}
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
OLDVM = os.path.join(REPO, '.claude', 'skills', 'corpus-host-setup', 'scripts')
EDITOR = os.path.join(REPO, '.claude', 'skills', 'corpus-udf', 'scripts', 'udfedit.py')


def bad_recipe(r):
    """What is wrong with the JOB or EDITS of a recipe, or None."""
    if ('JOB' in r or 'EDITS' in r) and ('HOST' not in r or ('JOB' in r and 'EDITS' in r)):
        return 'JOB and EDITS each go with HOST, not with each other'
    for n, line in enumerate(r.get('JOB', '').splitlines(), 1):
        w = line.partition('#')[0].split()
        if w and (len(w) - 1) not in JOB_OPS.get(w[0], ()):
            return 'JOB line %d: no such operation, or the wrong number of words: %s' % (n, line)
    if 'EDITS' in r:
        if r.get('CHECKSUM') not in CHECKSUM:
            return 'EDITS need CHECKSUM, one of ' + ', '.join(CHECKSUM)
        for e in r['EDITS']:
            if {'structure', 'field', 'offset', 'size', 'value', 'at'} - set(e):
                return 'an edit needs structure, field, offset, size, value and at'
            v = e['value']
            if not (isinstance(v, int) and 0 <= v < 1 << 8 * e['size'] or isinstance(v, bytes) and len(v) == e['size']):
                return 'edit of %s: value is not %d bytes' % (e['field'], e['size'])
    return None


def load(folders):
    out, seen = [], {}
    for folder in folders:
        for f in sorted(os.listdir(folder)):
            if not f.endswith('.py'):
                continue
            path = os.path.join(folder, f)
            r = {}
            with open(path, encoding='utf-8') as h:
                exec(compile(h.read(), path, 'exec'), r)
            r['name'] = '%s-r%d' % (r['CASE'], r['ROUTE'])
            if f != r['name'] + '.py' or sum(k in r for k in ('HOST', 'GUEST', 'NOTCHECKABLE')) != 1:
                sys.exit('buildcheck: recipe %s: name does not match CASE and ROUTE, or not exactly one of HOST/GUEST/NOTCHECKABLE' % path)
            if bad_recipe(r):
                sys.exit('buildcheck: recipe %s: %s' % (path, bad_recipe(r)))
            if 'NOTCHECKABLE' not in r and not r.get('CHECKS'):
                sys.exit('buildcheck: recipe %s has no CHECKS' % path)
            w = r.setdefault('WRITER', ())
            if not isinstance(w, tuple) or not all(isinstance(x, str) for x in w):
                sys.exit('buildcheck: recipe %s: WRITER is not a tuple of strings' % path)
            if r['name'] in seen:
                sys.exit('buildcheck: recipe %s is also %s' % (path, seen[r['name']]))
            seen[r['name']] = path
            out.append(r)
    if not out:
        sys.exit('buildcheck: no recipes in ' + ', '.join(folders))
    return out


def where(r):
    return 'guest' if 'GUEST' in r or 'JOB' in r else 'host' if 'HOST' in r else '-'


def rows_of_env():
    with open(ENV) as f:
        return {c[0]: c for c in (line.rstrip('\n').split('\t') for line in f) if c[0]}


def tool(folder, name):
    for sub in ('sbin', 'bin'):
        p = '%s/%s/%s' % (folder, sub, name)
        if os.path.exists(p):
            return p
    return '%s/not-in-this-release/%s' % (folder, name)


def writers(r, table):
    """Sets r['env'] (tool variables), r['kernel'] (of a guest recipe) and r['writer']; returns why it cannot run, or None."""
    chosen, why = {'linux': 'linux', 'udftools': 'udftools'}, None
    for w in r['WRITER']:
        kind = w.partition('@')[0]
        if kind not in chosen or '@' not in w or chosen[kind] != kind:
            why = 'WRITER %r: one linux@<version> and one udftools@<version> at most' % w
        elif w not in table:
            why = 'no row %s in %s' % (w, ENV)
        else:
            chosen[kind] = w
    used = [chosen['linux']] * ('GUEST' in r or 'JOB' in r) + [chosen['udftools']]
    r['writer'] = ','.join(r['WRITER']) if why else ','.join(used)
    by = r.get('BY')
    if by and not why:
        if by not in OTHER or by not in table or 'HOST' not in r or r['WRITER']:
            why = r['writer'] = 'BY %r: a writer of OTHER with a row in %s, on a HOST recipe without WRITER' % (by, ENV)
        else:
            r['writer'], r['env'] = by, {OTHER[by]: '%s/%s' % (table[by][2], by)}
            return None
    if why:
        return why
    for k in ('linux', 'udftools'):
        if chosen[k] not in table:
            sys.exit('buildcheck: no %s row in %s' % (k, ENV))
    folder = table[chosen['udftools']][2]
    r['env'] = {k: tool(folder, v) for k, v in TOOLS.items()}
    r['env']['MKUDFFS_LATEST'] = tool(table['udftools'][2], 'mkudffs')
    r['kernel'] = os.path.basename(table[chosen['linux']][3])[len('linux-'):]
    if 'GUEST' in r and r['kernel'].startswith('2.'):
        return 'kernel %s: old-vm.sh runs only its job language (no shell), not a GUEST sh script: write a JOB' % r['kernel']
    if 'JOB' in r and not r['kernel'].startswith('2.'):
        return 'JOB is for the 2.6 kernels, WRITER boots %s' % r['kernel']
    return None


def tail(text, work):
    text = text.replace(work, '$W')
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    return ' / '.join(lines[-4:])[:400]


def check(folder, checks, sessions):
    images, bad = {}, []

    def image(name):
        if name not in images:
            images[name] = Image(os.path.join(folder, name + '.img'), sessions.get(name, 0))
            images[name].sibling = image
        return images[name]

    for loc, off, size, exp in checks:
        name, _, what = loc.rpartition('!')
        name = name or 'img'
        label = '%s@%d+%d' % (loc, off, size)
        try:
            img = image(name)
            b = img.get(what)
            o = off + len(b) if off < 0 else off
            if o < 0 or o + size > len(b):
                raise NotFound('field is outside the structure (%d bytes)' % len(b))
            got = b[o:o + size]
            want = exp(img) if callable(exp) else exp
            if isinstance(want, tuple) and want[0] == 'mask':
                ok, text = int.from_bytes(got, 'little') & want[1] == want[2], '&0x%x=0x%x' % want[1:]
            elif isinstance(want, tuple) and want[0] == 'ne':
                ok, text = int.from_bytes(got, 'little') != want[1], '!=0x%x' % want[1]
            else:
                w = want.to_bytes(size, 'little') if isinstance(want, int) else want
                ok, text = got == w, w.hex()
            if not ok:
                bad.append('%s expected %s found %s' % (label, text, got.hex()))
        except (NotFound, FileNotFoundError) as e:
            msg = 'no image %s' % os.path.basename(e.filename) if isinstance(e, FileNotFoundError) else str(e)
            bad.append('%s: %s' % (label, msg))
    if not bad:
        return 'made', '%d checks' % len(checks)
    more = ' (+%d more)' % (len(bad) - 4) if len(bad) > 4 else ''
    return 'not-made', '; '.join(bad[:4]) + more


def verdict(folder, r, rc, log, work):
    if rc in (124, 126, 127, 137):     # timeout, a tool that cannot be run, killed
        return 'error', 'build did not run to its end (exit %d): %s' % (rc, tail(log, work))
    if rc != 0:
        return 'not-made', 'command exit %d: %s' % (rc, tail(log, work))
    try:
        return check(folder, r['CHECKS'], r.get('SESSION', {}))
    except Exception as e:      # a fault of the reader or the recipe, not of the record
        return 'error', 'check failed to run: %s: %s' % (type(e).__name__, e)


def host_base(r, d, env):
    """Runs HOST in the new folder d; returns (exit status, output)."""
    os.makedirs(d)
    with open(d + '.sh', 'w') as f:
        f.write(r['HOST'])
    p = subprocess.run(['timeout', '-k', '5', '120', 'sh', '-eu', d + '.sh'], cwd=d, env=dict(env, **r['env']), stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode('utf-8', 'replace')


def apply_edits(r, d, editor, work):
    """Changes the base images in d; returns None, or the (result, detail) that ends the recipe."""
    calls = []
    for e in r['EDITS']:
        key = (e.get('image', 'img'), e['at'])
        v = e['value'].to_bytes(e['size'], 'little') if isinstance(e['value'], int) else e['value']
        if not calls or calls[-1][0] != key:
            calls.append((key, []))
        calls[-1][1].append('@%d=%s' % (e['offset'], v.hex()))
    if not os.path.isfile(editor):
        return 'error', 'no field editor %s (branch corpus-udf has it; --editor)' % editor
    for (image, at), edits in calls:
        p = subprocess.run(['timeout', '-k', '5', '120', sys.executable, '-I', '-B', editor, os.path.join(d, image + '.img'), 'set', at,
                            '--tag', CHECKSUM[r['CHECKSUM']]] + edits, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = p.stdout.decode('utf-8', 'replace')
        if p.returncode:
            res = 'not-made' if p.returncode == 1 and 'Traceback' not in out else 'error'
            return res, 'field editor exit %d at %s: %s' % (p.returncode, at, tail(out, work))
    return None


def run_host(rs, work, env, results, editor):
    for r in rs:
        d = os.path.join(work, 'host', r['name'])
        rc, log = host_base(r, d, env)
        if 'EDITS' in r and rc == 0:
            results[r['name']] = apply_edits(r, d, editor, work) or verdict(d, r, rc, log, work)
        elif 'EDITS' in r:      # the base is not what the edits test
            results[r['name']] = ('error' if rc in (124, 126, 127, 137) else 'not-made', 'base: command exit %d: %s' % (rc, tail(log, work)))
        else:
            results[r['name']] = verdict(d, r, rc, log, work)
        shutil.rmtree(d)


def run_job(r, work, env, results):
    """One 2.6 recipe: base images on the host, then old-vm.sh on them. A VM that ends early gets one more run."""
    scripts = os.path.join(work, 'oldvm')
    if not os.path.isdir(scripts):         # copies without CR, whatever the checkout wrote
        os.makedirs(scripts)
        for f in ('old-vm.sh', 'oldjob.c'):
            with open(os.path.join(OLDVM, f), 'rb') as src, open(os.path.join(scripts, f), 'wb') as dst:
                dst.write(src.read().replace(b'\r', b''))
    for attempt in (1, 2):
        d = os.path.join(work, 'job', '%s.%d' % (r['name'], attempt))
        rc, log = host_base(r, d, env)
        if rc:
            results[r['name']] = ('error' if rc in (124, 126, 127, 137) else 'not-made', 'base: command exit %d: %s' % (rc, tail(log, work)))
            return
        images = [os.path.join(d, n + '.img') for n in r.get('IMAGES', ('img',))]
        if not all(map(os.path.isfile, images)):
            results[r['name']] = ('error', 'HOST did not leave every image of IMAGES')
            return
        job, out = d + '.job', d + '.vm'
        with open(job, 'w') as f:
            f.write(r['JOB'] + '\n')
        p = subprocess.run(['timeout', '-k', '10', '400', 'sh', os.path.join(scripts, 'old-vm.sh'), '--kernel', r['kernel'], '--job', job,
                            '--out', out, '--timeout', '120'] + images, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        said = p.stdout.decode('utf-8', 'replace')
        rows = [l.split('\t') for l in (read(os.path.join(out, 'results.tsv')) or '').splitlines()]
        klog = read(os.path.join(out, 'kernel.log')) or ''
        kernel = tail('\n'.join(l for l in klog.splitlines() if re.match(r'(<\d>)?(\[ *\d|\S)', l) and not l.startswith('oldjob')), work)
        failed = [c for c in rows if len(c) >= 5 and c[3] not in ('0', '-')]
        if p.returncode == 3 and attempt == 1:
            continue
        if re.search(OOPS, klog):
            results[r['name']] = ('not-made', 'oops in the kernel log: ' + kernel)
        elif p.returncode == 0:
            results[r['name']] = verdict(d, r, 0, said, work)
        elif p.returncode == 1 and failed:
            results[r['name']] = ('not-made', 'job line %s: %s; kernel: %s' % (failed[0][0], ' '.join(failed[0][1:]), kernel))
        elif p.returncode == 3 and rows:
            results[r['name']] = ('not-made', 'the VM ended (panic or hang) in two boots after job line %s; last lines: %s' % (rows[-1][0], kernel))
        else:
            results[r['name']] = ('error', 'old-vm.sh exit %d: %s' % (p.returncode, tail(said, work)))
        return


def heredoc(path, text):
    return "cat >%s <<'BUILDCHECK_EOF'\n%s\nBUILDCHECK_EOF" % (path, text)


def read(path):
    try:
        with open(path, errors='replace') as f:
            return f.read()
    except OSError:
        return None


def kill_qemu(session):
    """Kills the QEMU of our own vm-run (its session), so that vm-run goes on to hand back the job folder."""
    for d in os.listdir('/proc'):
        if d.isdigit():
            try:
                if os.getsid(int(d)) == session and (read('/proc/%s/comm' % d) or '').startswith('qemu'):
                    os.kill(int(d), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass


def boot(rs, kernel, work):
    """One boot. Returns (job folder handed back, vm-run output, hung). Each recipe leaves started, log, images, rc there."""
    token = 'bc-' + uuid.uuid4().hex
    base = tempfile.mkdtemp(prefix='boot.', dir=work)
    keep, out_path = os.path.join(base, 'job'), os.path.join(base, 'out')
    script = [': >/job/%s' % token, 'mount -t devtmpfs dev /dev', 'mkdir -p /tmp/bc /job/src', 'mount -t tmpfs mnt /mnt', 'umount /mnt']
    for r in rs:
        n = r['name']
        script += ['export %s="%s"' % kv for kv in sorted(r['env'].items())]
        script += [
            heredoc('/job/src/%s.sh' % n, r['GUEST']),
            'mkdir -p /tmp/bc/%s /job/%s' % (n, n),
            ': >/job/%s/started; sync; dmesg -C' % n,
            'cd /tmp/bc/%s' % n,
            'rc=0; timeout -k 5 120 sh -eu /job/src/%s.sh </dev/null >/job/%s/log 2>&1 || rc=$?' % (n, n),
            'cd /; while umount /mnt 2>/dev/null; do :; done; losetup -D',
            "if dmesg | grep -qE '%s'; then dmesg | tail -n 30 >/job/%s/oops; sync; exit 0; fi" % (OOPS, n),
            'cp --sparse=always /tmp/bc/%s/*.img /job/%s/ 2>/dev/null || :' % (n, n),
            'echo $rc >/job/%s/rc; sync; rm -rf /tmp/bc/%s' % (n, n),
        ]
    script.append('exit 0')
    path = os.path.join(base, 'boot.sh')     # the guest sees the host's root; too long for one argument
    with open(path, 'w') as f:
        f.write('\n'.join(script) + '\n')
    hung = False
    with open(out_path, 'wb') as o:
        p = subprocess.Popen(['timeout', '-k', '10', str(300 + 140 * len(rs)), VMRUN, '--kernel', kernel, '--keep-job', keep,
                              '--', 'sh', path], stdin=subprocess.DEVNULL, stdout=o, stderr=subprocess.STDOUT,
                             start_new_session=True)
        try:
            job, state, since = None, None, time.monotonic()
            while p.poll() is None:
                time.sleep(1)
                if job is None:
                    found = glob.glob('/tmp/vm-job.*/' + token)
                    job = os.path.dirname(found[0]) if found else None
                now = tuple(os.path.exists('%s/%s/%s' % (job, r['name'], k)) for r in rs for k in ('started', 'rc')) if job else None
                if now != state:
                    state, since = now, time.monotonic()
                elif not hung and time.monotonic() - since > STALL:
                    hung = True
                    kill_qemu(p.pid)
        finally:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
            out = read(out_path) or ''
            # vm-run keeps its job folder after a failure; these are ours, by the token or by the line that names them
            left = [os.path.dirname(t) for t in glob.glob('/tmp/vm-job.*/' + token)]
            left += re.findall(r'\(console: (/tmp/vm-job\.\w+)/console\.log\)', out)
            for d in left:
                shutil.rmtree(d, ignore_errors=True)
    return keep, out, hung


def run_guest(rs, work, env, results):
    """The recipes of one kernel, in boots of at most PER_BOOT, until each has a result."""
    queue, strikes = list(rs), {}
    while queue:
        batch, queue = queue[:PER_BOOT], queue[PER_BOOT:]
        keep, out, hung = boot(batch, batch[0]['kernel'], work)
        again, progress = [], False
        for r in batch:
            n = r['name']
            d = os.path.join(keep, n)
            rc, oops = read(os.path.join(d, 'rc')), read(os.path.join(d, 'oops'))
            if rc and rc.strip().isdigit() and oops is None:
                results[n] = verdict(d, r, int(rc), read(os.path.join(d, 'log')) or '', work)
                progress = True
            elif os.path.exists(os.path.join(d, 'started')):
                progress = True
                strikes[n] = strikes.get(n, 0) + 1
                if strikes[n] < 2:
                    again.append(r)
                    continue
                how = 'oopsed' if oops is not None else 'hung' if hung else 'stopped (panic or reset)'
                # the kernel's own lines of the console, not the firmware's
                kernel = '\n'.join(l for l in (read(os.path.join(keep, 'console.log')) or '').splitlines() if re.match(r'\[ *\d', l))
                last = oops or kernel or read(os.path.join(d, 'log')) or 'nothing from the kernel or the recipe'
                results[n] = ('not-made', 'the guest %s in two boots; last lines: %s' % (how, tail(last, work)))
            else:
                again.append(r)
        if not progress:     # the VM does not get as far as a recipe: no verdict, and no endless rebooting
            last = read(os.path.join(keep, 'console.log')) or out
            for r in again:
                results[r['name']] = ('error', 'the VM gave no result for this recipe: ' + tail(last, work))
            again = []
        queue = again + queue
        shutil.rmtree(os.path.dirname(keep), ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description='see the header of this script')
    ap.add_argument('--out', default='results.tsv')
    ap.add_argument('--ids', default='')
    ap.add_argument('--recipes', action='append')
    group = ap.add_mutually_exclusive_group()
    group.add_argument('--pinned', action='store_true')
    group.add_argument('--older', action='store_true')
    ap.add_argument('--editor', default=EDITOR)
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--keep', action='store_true')
    a = ap.parse_args()
    chosen = load([os.path.abspath(f) for f in a.recipes or [os.path.join(HERE, 'recipes')]])
    if a.ids:
        want = set(a.ids.split(','))
        chosen = [r for r in chosen if r['name'] in want or r['CASE'] in want]
        missing = want - {r['name'] for r in chosen} - {r['CASE'] for r in chosen}
        if missing:
            sys.exit('buildcheck: no recipe for ' + ', '.join(sorted(missing)))
    if a.pinned or a.older:
        chosen = [r for r in chosen if bool(r['WRITER']) == a.older]
    if a.list:
        for r in chosen:
            print(r['name'], where(r), ','.join(r['WRITER']))
        return 0
    os.nice(19)
    for s in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda *_: sys.exit(1))
    env = dict(os.environ, LC_ALL='C.UTF-8')
    table = rows_of_env()
    results, runnable = {}, []
    for r in chosen:
        if 'NOTCHECKABLE' in r:
            r['writer'] = '-'
            results[r['name']] = ('not-checkable', r['NOTCHECKABLE'])
            continue
        why = writers(r, table)
        if why:
            results[r['name']] = ('error', why)
        else:
            runnable.append(r)
    work = tempfile.mkdtemp(prefix='buildcheck.', dir='/var/tmp')
    try:
        run_host([r for r in runnable if 'HOST' in r and 'JOB' not in r], work, env, results, os.path.abspath(a.editor))
        guest = [r for r in runnable if 'GUEST' in r]
        for kernel in sorted({r['kernel'] for r in guest}):
            run_guest([r for r in guest if r['kernel'] == kernel], work, env, results)
        for r in runnable:
            if 'JOB' in r:
                run_job(r, work, env, results)
    finally:
        if a.keep:
            print('work folder kept:', work)
        else:
            shutil.rmtree(work)
    rows = {}
    if (a.ids or a.pinned or a.older) and os.path.exists(a.out):
        with open(a.out, encoding='utf-8') as f:
            for line in f.read().splitlines()[1:]:
                c = line.split('\t')
                if len(c) == 5:             # a file from before the writer column
                    c.insert(3, '-')
                    line = '\t'.join(c)
                rows['%s-r%s' % (c[0], c[1])] = line
    count, selftest_bad = {}, False
    for r in chosen:
        res, detail = results[r['name']]
        count[res] = count.get(res, 0) + 1
        selftest_bad |= r['CASE'].startswith('SELFTEST') and res != 'not-made'
        rows[r['name']] = '\t'.join([r['CASE'], str(r['ROUTE']), where(r), r['writer'], res, ' '.join(detail.split())])
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(['id\troute\twhere\twriter\tresult\tdetail'] + [rows[k] for k in sorted(rows)]) + '\n')
    print(', '.join('%s %d' % kv for kv in sorted(count.items())) + ('; SELFTEST FAILED' if selftest_bad else ''), '->', a.out)
    return 1 if selftest_bad or count.get('error') else 0


if __name__ == '__main__':
    sys.exit(main())
