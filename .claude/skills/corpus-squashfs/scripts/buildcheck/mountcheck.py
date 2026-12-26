#!/usr/bin/env python3
"""Mounts images with the reference reader (linux 7.3-all in the corpus VM) and compares with the records. See README.md.

Without --images it builds them first (buildcheck.py --keep) from the selected routes of the catalog.
"""
import argparse
import collections
import glob
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *['..'] * 5))
sys.path.insert(0, HERE)
import sqfs  # noqa: E402

VM = '/opt/corpus/vm/vm-run.sh'
KERNEL = '7.3-all'
# dmesg lines of a clean mount and unmount; anything else in the log counts as a message
NOISE = re.compile(r'detected capacity change|\] squashfs: version |\] loop: module loaded|'
                   r'set_capacity_and_notify: \d+ callbacks suppressed|used greatest stack depth')
PARSE_TIMEOUT = 60
PARSE_CAP = 1 << 28         # the parser's view leaves out the content of larger files


# ---------------------------------------------------------------- records

def records():
    out = {}
    for name in ('cases', 'invariants'):
        with open(os.path.join(REPO, f'catalog/squashfs/{name}.jsonl'), encoding='utf-8') as f:
            for r in map(json.loads, filter(str.strip, f)):
                out[r['id']] = r
    return out


def expected_words(record):
    """The reader words a record allows: a case has one, an invariant a list of path entries."""
    e = (record or {}).get('expected', {}).get('reader')
    words = [e] if isinstance(e, str) else [x['action'] for x in e or []]
    return sorted({'reads-as-valid' if w == 'not-detected' else w for w in words})


def other_kernel(record):
    """The kconfig settings the record needs that this kernel does not have (only `n` where it has `y`)."""
    with open(f'/opt/corpus/kernels/linux-{KERNEL}/config') as f:
        on = {x.split('=')[0] for x in f if x.startswith('CONFIG_') and x.rstrip().endswith('=y')}
    return ', '.join(f'{k}={v[0]}' for k, v in (record or {}).get('reader_parameters', {}).items()
                     if k.startswith('kconfig:') and str(v).startswith('n') and 'CONFIG_' + k[8:] in on)


# ---------------------------------------------------------------- the parser's view of an image

def text(b):
    return b.decode('utf-8', 'backslashreplace')


class _Slow(Exception):
    pass


def parse(path, offset):
    """(view {path: fields}, probes [hex path], xattr probes {path: [hex name]}, parser errors).
    The view is what an intact image should show."""
    import hashlib

    def alarm(*_):
        raise _Slow
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(PARSE_TIMEOUT)
    view, probes, names, errors = {}, [], {}, []
    try:
        img = sqfs.Image(path, offset)
        errors = img.errors
        for p, i in img.walk():
            probes.append(p.hex())
            t = (i.inode_type - 1) % 7 + 1
            kind = {1: stat.S_IFDIR, 2: stat.S_IFREG, 3: stat.S_IFLNK, 4: stat.S_IFBLK, 5: stat.S_IFCHR, 6: stat.S_IFIFO,
                    7: stat.S_IFSOCK}[t]
            v = view[text(p)] = {'mode': kind | i.mode, 'mtime': i.mtime, 'ino': i.inode_number,
                                 'nlink': getattr(i, 'nlink', 1)}
            try:
                v['uid'], v['gid'] = img.ids.entries[i.uid].id, img.ids.entries[i.guid].id
                if t in (1, 2):
                    v['size'] = i.file_size
                elif t == 3:
                    v['size'], v['target'] = i.symlink_size, text(i.symlink)
                else:
                    v['size'] = 0
                if t in (4, 5):
                    d = i.rdev
                    v['rdev'] = os.makedev((d & 0xfff00) >> 8, (d & 0xff) | ((d >> 12) & 0xfff00))
                if t == 2 and i.file_size <= PARSE_CAP:
                    v['sha256'] = hashlib.sha256(img.content(i)).hexdigest()
                listed = img.xattr_list(i)
                if listed:
                    names[text(p)] = [e.full.hex() for e in listed][:100]
                x = {text(e.full): hashlib.sha256(e.value).hexdigest() for e in listed}
                if x:
                    v['xattrs'] = x
            except Exception as e:                      # a broken part: the rest of the view still counts
                errors.append(f'{text(p)}: {type(e).__name__}: {e}')
    except _Slow:
        errors.append('parser: timeout')
    except Exception as e:
        errors.append(f'parser: {type(e).__name__}: {e}')
    finally:
        signal.alarm(0)
    return view, probes[:5000], names, errors


def differences(view, nodes):
    """How the mount differs from the parser's view, as short lines."""
    out = []
    missing = [p for p in view if p not in nodes]
    extra = [p for p in nodes if p not in view]
    if missing:
        out.append(f'{len(missing)} names of the image not listed, e.g. {missing[:3]}')
    if extra:
        out.append(f'{len(extra)} listed names the parser does not have, e.g. {extra[:3]}')
    fields = collections.defaultdict(list)
    for p, v in view.items():
        n = nodes.get(p)
        if not n or 'mode' not in n:
            continue
        for k, want in v.items():
            if k == 'xattrs':
                got = {a: b.get('sha256') for a, b in n.get('xattrs', {}).items()}
            else:
                got = n.get(k)
            if got != want and not (k in ('sha256', 'target') and got is None):
                fields[k].append(f'{p}: image {want if k != "mode" else oct(want)} mount {got if k != "mode" else oct(got)}')
        if 'xattrs' in n and 'xattrs' not in v:
            fields['xattrs'].append(f'{p}: image none mount {list(n["xattrs"])[:4]}')
    for k, lines in fields.items():
        out.append(f'{k} differs on {len(lines)}: {lines[0][:200]}')
    return out


# ---------------------------------------------------------------- the images

def build(a, work):
    images = os.path.join(work, 'images')
    sel = [x for n in ('case', 'feature') for v in getattr(a, n) or [] for x in (f'--{n}', v)]
    name = '-'.join(v for k, v in zip(sel, sel[1:]) if k.startswith('--')).replace(':', '.').replace(',', '-')[:80].lower() or 'all'
    report = os.path.join(a.out, f'buildcheck-{name}.tsv')
    r = subprocess.run([sys.executable, '-I', '-B', os.path.join(HERE, 'buildcheck.py'), *sel, '--keep', images, '--report', report,
                        '--jobs', '2'])
    if not os.path.exists(os.path.join(images, 'manifest.jsonl')):
        sys.exit(f'mountcheck: buildcheck kept no images (exit {r.returncode})')
    return images, report


def manifest(folder):
    """manifest.jsonl: {key, file, record?, route?, variant?, offset?, primary?, status?}; without one, every file is an image."""
    path = os.path.join(folder, 'manifest.jsonl')
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            items = list(map(json.loads, filter(str.strip, f)))
    else:
        items = [{'key': os.path.splitext(n)[0], 'file': n} for n in sorted(os.listdir(folder))
                 if os.path.isfile(os.path.join(folder, n))]
    for i in items:
        i['file'] = os.path.join(folder, i['file'])
        i.setdefault('record', i['key'])
        i.setdefault('primary', True)
    keys = [i['key'] for i in items]
    if len(set(keys)) != len(keys) or not all(re.fullmatch(r'[\w.\-]+', k) for k in keys):
        sys.exit('mountcheck: image IDs must be unique and made of letters, digits, _ . -')
    return items


# ---------------------------------------------------------------- the VM

def boot(work, images, timeout):
    """One boot over `images`; returns (folder with the job's files, console lines)."""
    keep = tempfile.mkdtemp(prefix='boot.', dir=work)
    with open(os.path.join(work, 'job.json'), 'w') as f:
        json.dump({'timeout': timeout, 'images': images}, f)
    cmd = [VM, '--kernel', KERNEL, '--mem', '4G', '--keep-job', keep, '--',
           'python3', '-I', '-B', os.path.join(work, 'guest.py'), work]
    with open(os.path.join(keep, 'vm-run.out'), 'wb') as log:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
        try:
            p.wait(timeout=max(300, 120 + timeout) + 4 * len(images) + sum(os.path.getsize(i["file"]) for i in images) // (10 << 20))
        except subprocess.TimeoutExpired:
            # the guest's own watchdogs did not end it: stop our QEMU so vm-run.sh still saves the job
            subprocess.run(['pkill', '-KILL', '-P', str(p.pid), '-f', 'qemu-system'])
            p.wait(timeout=60)
    try:
        with open(os.path.join(keep, 'console.log'), errors='replace') as f:
            console = f.read().splitlines()
    except FileNotFoundError:
        console = []
    return keep, console


def load_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return None


def run_vm(work, items, timeout, batch):
    results, todo, barren = {}, list(items), 0
    shutil.copy(os.path.join(HERE, 'mountcheck_guest.py'), os.path.join(work, 'guest.py'))
    boots = 0
    while todo:
        part = todo[:batch]
        keep, console = boot(work, [{k: i[k] for k in ('key', 'file', 'mount_offset', 'probes', 'xattr_probes') if k in i} for i in part], timeout)
        boots += 1
        try:
            with open(os.path.join(keep, 'current')) as f:
                current = json.load(f)
        except (FileNotFoundError, ValueError):
            current = None
        done = 0
        for i in part:
            out = os.path.join(keep, 'results', i['key'] + '.json')
            res, hang, fault = load_json(out), load_json(out + '.hang'), load_json(out + '.fault')
            tail = [x for x in console if re.search(r'(?i)squashfs|BUG|Oops|panic|WARNING|RIP:|hung|lockup|Call Trace', x)][-30:]
            if hang:
                results[i['key']] = dict(res or {}, died='hang', dmesg=hang['dmesg'])
            elif res and 'partial' not in res:
                results[i['key']] = res
            elif fault:
                results[i['key']] = dict(res or {}, fault=fault)
            elif current == i['key']:
                results[i['key']] = dict(res or {}, died='vm-died', dmesg=tail)
            else:
                continue
            done += 1
        todo = [i for i in todo if i['key'] not in results]
        if not done:
            barren += 1
            if barren == 2:
                sys.exit(f'mountcheck: two boots ran no image; see {keep} (kept)\n' + '\n'.join(console[-15:]))
        else:
            shutil.rmtree(keep, ignore_errors=True)
        print(f'boot {boots}: {done} images, {len(todo)} left', flush=True)
    return results


# ---------------------------------------------------------------- compare and report

def classify(res):
    """(observed word, dmesg messages)."""
    log = [x for x in res.get('dmesg_mount', []) + res.get('dmesg', []) if not NOISE.search(x)]
    log = list(dict.fromkeys(log))
    if res.get('fault'):
        return 'harness-fault', log
    if res.get('died'):
        return res['died'], log
    if res['mount_exit']:
        return 'refuses', log
    if res['errors'] or any(v.get('errno') == 'EIO' for v in (res.get('probes') or {}).values()):
        return 'error-on-access', log
    return ('warn-continue' if log else 'reads-as-valid'), log


def evidence(res, log, diffs):
    out = []
    if res.get('fault'):
        out.append(f'fault: {res["fault"]}')
    if res.get('mount_exit'):
        out.append(f'mount exit {res["mount_exit"]} errno {res.get("mount_errno")}')
    errs = res.get('errors') or []
    if errs:
        n = collections.Counter((op.split()[0], e) for _, op, e in errs)
        out.append(', '.join(f'{c}x {op} {e}' for (op, e), c in n.most_common(4)) + f' (first {errs[0][0][:80]} {errs[0][1]})')
    if log:
        out.append(f'dmesg({len(log)}): ' + ' ~ '.join(re.sub(r'^\[[ \d.]+\] ', '', x) for x in log[:3])[:400])
    if res.get('umount_exit'):
        out.append(f'umount failed: {res.get("umount_message")}')
    looked = res.get('probes') or {}
    if looked:
        p, v = next(iter(looked.items()))
        out.append(f'{len(looked)} unlisted names looked up, first {p[:80]}: {v.get("errno", "found")}')
    if res.get('nodes'):
        out.append(f'{len(res["nodes"]) - 1} names')
    out += [f'DIFF {d}' for d in diffs[:4]]
    return '; '.join(out).replace('\0', '\\0')


def write_image_result(folder, item, res, word, expected, diffs, parser_errors):
    nodes = res.pop('nodes', {})
    head = dict(id=item['key'], record=item['record'], route=item.get('route'), variant=item.get('variant'),
                primary=item['primary'], observed=word, expected=expected, differences=diffs, parser_errors=parser_errors[:10])
    head.update({k: v for k, v in res.items() if k != 'id'})
    with open(os.path.join(folder, item['key'] + '.jsonl'), 'w', encoding='utf-8', errors='backslashreplace', newline='\n') as f:
        f.write(json.dumps(head) + '\n')
        for p, n in nodes.items():
            f.write(json.dumps(dict(path=p, **n)) + '\n')
    res['nodes'] = nodes


def clean(s):
    return str(s).translate(str.maketrans({'\t': ' ', '\n': ' / ', '\r': ' '}))


def report(path, rows):
    """routes.tsv: the rows of this run replace those of the same record and route; the others stay."""
    old = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            for line in f.read().splitlines()[1:]:
                p = line.split('\t')
                old[p[0], p[1]] = p
    for r in rows:
        old[r[0], r[1]] = r
    with open(path, 'w', encoding='utf-8', errors='backslashreplace', newline='\n') as f:
        f.write('record\troute\tobserved\texpected\tverdict\tevidence\n')
        for k in sorted(old):
            f.write('\t'.join(map(clean, old[k])) + '\n')


def not_run(buildreport, have):
    """Rows for the routes of the build report that left no image."""
    rows = []
    if buildreport:
        with open(buildreport, encoding='utf-8') as f:
            for line in f.read().splitlines()[1:]:
                case, route, status, detail = line.split('\t', 3)
                if (case, route) not in have:
                    rows.append([case, route, '-', '-', 'not-run', f'{status}: {detail[:300]}'])
    return rows


def main():
    p = argparse.ArgumentParser(description='Mount images with linux 7.3-all and compare with the SquashFS records.')
    p.add_argument('--case', action='append', help='as buildcheck.py')
    p.add_argument('--feature', action='append', help='as buildcheck.py')
    p.add_argument('--images', help='a folder of images (with manifest.jsonl, or file name = ID) instead of building')
    p.add_argument('--out', help='default: .corpus-work/squashfs/mountcheck')
    p.add_argument('--batch', type=int, default=300, help='images per boot')
    p.add_argument('--timeout', type=int, default=90, help='seconds per image')
    a = p.parse_args()
    if os.nice(0) < 19:
        os.execvp('nice', ['nice', '-n', '19', sys.executable, '-I', '-B', os.path.abspath(__file__), *sys.argv[1:]])
    a.out = os.path.abspath(a.out or os.path.join(REPO, '.corpus-work/squashfs/mountcheck'))
    results_dir = os.path.join(a.out, 'results')
    os.makedirs(results_dir, exist_ok=True)
    start = time.monotonic()
    work = tempfile.mkdtemp(prefix='sqfs-mountcheck.', dir='/var/tmp')     # not under /tmp: the VM mounts its own there
    try:
        buildreport = None
        if a.images:
            items = manifest(os.path.abspath(a.images))
            if os.path.exists(os.path.join(a.images, 'build.tsv')):      # a buildcheck report: names the routes not run
                buildreport = os.path.join(a.images, 'build.tsv')
            if os.path.abspath(a.images).startswith(('/tmp', '/run', '/dev', '/mnt')):
                for n, i in enumerate(items):                               # the VM cannot see it: copy
                    to = os.path.join(work, f'i{n}')
                    subprocess.run(['cp', '--sparse=always', i['file'], to], check=True)
                    i['file'] = to
        else:
            folder, buildreport = build(a, work)
            items = manifest(folder)
        views = {}
        for i in items:
            view, probes, i['xattr_probes'], errors = parse(i['file'], i.get('offset', 0))
            i['probes'] = [x.encode().hex() for x in i.get('probe', [])] + probes     # manifest `probe`: extra paths
            views[i['key']] = view, errors
        recs = records()
        for i in items:     # a built image is mounted as its record says, not where the recipe parsed it (a streamed image)
            param = (recs.get(i['record']) or {}).get('reader_parameters', {}).get('mount', '')
            i['mount_offset'] = i.get('offset', 0) if 'status' not in i or param.startswith('offset=') else 0
        results = run_vm(work, items, a.timeout, a.batch)
        routes = collections.defaultdict(list)
        for i in items:
            res = results[i['key']]
            word, log = classify(res)
            view, errors = views[i['key']]
            diffs = differences(view, res['nodes']) if res.get('nodes') and not errors else []
            expected = expected_words(recs.get(i['record']))
            write_image_result(results_dir, i, res, word, expected, diffs, errors)
            routes[i['record'], str(i.get('route', ''))].append((i, word, expected, evidence(res, log, diffs)))
        rows = []
        for (record, route), got in sorted(routes.items()):
            main_ = [g for g in got if g[0]['primary']] or got
            words = sorted({g[1] for g in main_})
            expected = main_[0][2]
            made = main_[0][0].get('status', 'made')
            if made != 'made':
                verdict = f'form-{made}'
            elif other_kernel(recs.get(record)):
                verdict = 'other-kernel'
                main_[0] = main_[0][:3] + (f'the record needs {other_kernel(recs.get(record))}; ' + main_[0][3],)
            elif not expected:
                verdict = 'no-expectation'
            elif expected == ['unobserved']:
                verdict = 'observed'
            else:
                verdict = 'agree' if set(words) <= set(expected) else 'differ'
            ev = [(f'[{g[0]["variant"]}] ' if g[0].get('variant') else '') + g[3] for g in main_]
            ev = ev[:1] + [e for n, e in enumerate(ev[1:], 1) if main_[n][1] != main_[0][1] or 'DIFF' in e][:3]
            if len(main_) > 1:
                ev.append(f'{len(main_)} variants: ' + ', '.join(f'{g[0].get("variant")}={g[1]}' for g in main_)[:200])
            others = [g for g in got if not g[0]['primary']]
            odd = [f'{g[0]["key"].split(".", 2)[-1]}={g[1]}' for g in others if g[1] != 'reads-as-valid']
            if odd:
                ev.append('other images: ' + ', '.join(odd[:4]))
            rows.append([record, route, '|'.join(words), '|'.join(expected), verdict, ' | '.join(ev)[:900]])
        rows += not_run(buildreport, {(r[0], r[1]) for r in rows})
        report(os.path.join(a.out, 'routes.tsv'), rows)
        n = collections.Counter(r[4] for r in rows)
        print(f'{len(items)} images, {len(rows)} routes: ' + ', '.join(f'{v} {k}' for k, v in sorted(n.items()))
              + f'; {time.monotonic() - start:.0f} s; {a.out}/routes.tsv')
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
