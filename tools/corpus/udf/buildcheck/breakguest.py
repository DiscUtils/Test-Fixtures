#!/usr/bin/env python3
"""Runs inside the corpus VM for breakcheck.py: mounts each image of a job and records what the Linux UDF driver shows.

Usage: python3 -I -B breakguest.py JOB.json   (started by breakcheck.py through vm-run.sh; writes /job/results/<key>.json)
JOB: {"token", "timeout", "runs": [{"key", "file", "opts", "rw", "ops", "probe"}]} (probe: paths looked up even when no directory lists them). Each run gets its own copy of the image in the guest's
memory and its own process. A run: mount(2) on a loop device, walk, the write operations (rw only), a second walk, unmount, and for a
read-write run a read-only mount and walk of what it left, which goes back as /job/after/<key>.img.
A run that cannot be killed ends the boot (its .hang file is left); an oops panics the VM. breakcheck.py goes on in a new boot.
"""
import ctypes
import errno
import hashlib
import json
import os
import re
import signal
import stat
import subprocess
import sys
import time

FILE_CAP, ENTRY_CAP, DEPTH_CAP = 64 << 20, 20000, 40
M = '/run/m'
ONCE = '/sys/kernel/debug/clear_warn_once'
libc = ctypes.CDLL(None, use_errno=True)


def err(e):
    return errno.errorcode.get(e, str(e))


def text(b):
    return b.decode('utf-8', 'backslashreplace')


def save(path, obj):
    with open(path + '.part', 'w') as f:
        json.dump(obj, f)
        f.flush()
        os.fsync(f.fileno())
    os.rename(path + '.part', path)


def sh(*args):
    r = subprocess.run(args, capture_output=True)
    return r.returncode, (r.stdout + r.stderr).decode(errors='replace').strip()


def messages():
    """[level, text] of the kernel's messages since the last call; loop device numbers taken out."""
    out = []
    said = subprocess.run(['dmesg', '-r'], capture_output=True, check=True).stdout     # -r and -c exclude each other
    subprocess.run(['dmesg', '-C'], check=True)
    for line in said.decode(errors='replace').splitlines():
        m = re.match(r'<(\d+)>\[ *[\d.]+\] ?(.*)', line)
        level, line = (int(m[1]) & 7, m[2]) if m else (None, line)
        line = re.sub(r'\bloop\d+\b', 'loopN', line)
        if not re.match(r'loopN: detected capacity change', line):
            out.append([level, line])
    return out


class Walk:
    """Everything the mount shows: {path: {attribute: value}} and [[path, operation, errno]]."""
    def __init__(self, t0, probe=()):
        self.t0, self.nodes, self.errors, self.count = t0, {}, [], 0
        try:
            v = os.statvfs(M)
            self.nodes['(statfs)'] = {k: getattr(v, 'f_' + k) for k in ('bsize', 'blocks', 'bfree', 'bavail', 'files', 'ffree', 'namemax')}
        except OSError as e:
            self.fail('(statfs)', 'statfs', e)
        self.node(os.fsencode(M), b'/', ())
        for p in probe:
            if p not in self.nodes:
                self.node(os.fsencode(M + p), os.fsencode(p), ())

    def fail(self, path, op, e):
        self.errors.append([path, op, err(e.errno)])

    def when(self, ns):
        return 'now' if ns >= self.t0 else '%d.%09d' % divmod(ns, 10 ** 9)

    def node(self, full, path, above):
        p = text(path)
        n = self.nodes[p] = {}
        try:
            s = os.lstat(full)
        except OSError as e:
            return self.fail(p, 'lookup', e)
        n.update(mode='%o' % s.st_mode, uid=s.st_uid, gid=s.st_gid, size=s.st_size, nlink=s.st_nlink, ino=s.st_ino, rdev=s.st_rdev,
                 blocks=s.st_blocks, atime=self.when(s.st_atime_ns), mtime=self.when(s.st_mtime_ns), ctime=self.when(s.st_ctime_ns))
        try:
            for x in os.listxattr(full, follow_symlinks=False):
                try:
                    n['xattr ' + x] = os.getxattr(full, x, follow_symlinks=False).hex()
                except OSError as e:
                    self.fail(p, 'getxattr ' + x, e)
        except OSError as e:
            if e.errno != errno.EOPNOTSUPP:
                self.fail(p, 'listxattr', e)
        if stat.S_ISLNK(s.st_mode):
            try:
                n['target'] = text(os.readlink(full))
            except OSError as e:
                self.fail(p, 'readlink', e)
        elif stat.S_ISREG(s.st_mode):
            self.data(full, p, n)
        elif stat.S_ISDIR(s.st_mode):
            self.directory(full, path, p, n, above + (s.st_ino,))

    def data(self, full, p, n):
        try:
            fd = os.open(full, os.O_RDONLY | os.O_NOFOLLOW)
        except OSError as e:
            return self.fail(p, 'open', e)
        h, done = hashlib.sha256(), 0
        try:
            while done < FILE_CAP:
                b = os.read(fd, 1 << 17)
                if not b:
                    break
                h.update(b)
                done += len(b)
            n['sha256' if done < FILE_CAP else 'sha256 of the first 64 MiB'] = h.hexdigest()
        except OSError as e:
            n['read before the error'] = done
            self.fail(p, 'read', e)
        finally:
            os.close(fd)

    def directory(self, full, path, p, n, above):
        names = []
        try:
            with os.scandir(full) as it:
                while True:
                    try:
                        names.append(next(it).name)
                    except StopIteration:
                        break
                    if len(names) > ENTRY_CAP:
                        n['capped'] = True
                        break
        except OSError as e:
            self.fail(p, 'readdir', e)
        n['entries'] = [text(x) for x in names]
        if len(above) != len(set(above)) or len(above) > DEPTH_CAP:
            n['not entered'] = 'a directory above it has the same inode, or too deep'
            return
        for x in names:
            self.count += 1
            if self.count > ENTRY_CAP:
                n['capped'] = True
                return
            self.node(full + b'/' + x, path.rstrip(b'/') + b'/' + x, above)

    def result(self):
        return {'nodes': self.nodes, 'errors': self.errors}


def fill(n):
    return (b'corpus write ' * (n // 13 + 1))[:n]


def op(o):
    """One write operation (the list is in breaks/README.md)."""
    kind, a = o[0], [M + x if isinstance(x, str) and x.startswith('/') else x for x in o[1:]]
    if kind == 'create':
        os.close(os.open(a[0], os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644))
    elif kind in ('write', 'append'):
        fd = os.open(a[0], os.O_WRONLY | os.O_CREAT | (os.O_APPEND if kind == 'append' else 0), 0o644)
        try:
            data = fill(a[-1])
            done = os.pwrite(fd, data, a[1]) if kind == 'write' else os.write(fd, data)
            if done != len(data):
                raise OSError(errno.ENOSPC, 'short write of %d bytes' % done)
            os.fsync(fd)
        finally:
            os.close(fd)
    elif kind == 'fallocate':
        fd = os.open(a[0], os.O_WRONLY)
        try:
            os.posix_fallocate(fd, a[1], a[2])
        finally:
            os.close(fd)
    elif kind == 'mknod':
        os.mknod(a[0], a[1], os.makedev(a[2], a[3]))
    elif kind == 'sysrq':               # the self-test: 'c' crashes the guest
        with open('/proc/sysrq-trigger', 'w') as f:
            f.write(a[0])
    elif kind == 'sleep':               # the self-test: a run that does not end
        time.sleep(a[0])
    elif kind == 'symlink':
        os.symlink(o[1], a[1])
    else:
        {'mkdir': os.mkdir, 'rename': os.rename, 'unlink': os.unlink, 'rmdir': os.rmdir, 'truncate': os.truncate, 'link': os.link,
         'chmod': os.chmod, 'chown': os.chown, 'utime': lambda p, t: os.utime(p, (t, t))}[kind](*a)


def mount(dev, opts, rw):
    # EFSCORRUPTED and EUCLEAN are one number
    return 0 if libc.mount(dev.encode(), M.encode(), b'udf', 0 if rw else 1, opts.encode() or None) == 0 else ctypes.get_errno()


def is_ro():
    line = next((x for x in open('/proc/mounts') if x.split()[1] == M), '')
    return 'ro' in line.split()[3].split(',') if line else None


def loop(img, ro):
    r = subprocess.run(['losetup', '-f', '--show'] + ['-r'] * ro + [img], capture_output=True)
    if r.returncode:
        raise RuntimeError('losetup: ' + r.stderr.decode(errors='replace'))
    return r.stdout.decode().strip()


def one(run, out):
    img = '/tmp/' + run['key']
    subprocess.run(['cp', '--sparse=always', run['file'], img], check=True)
    dev = loop(img, not run['rw'])
    messages()
    t0 = time.time_ns()
    e = mount(dev, run['opts'], run['rw'])
    res = {'mount': err(e) if e else 'ok', 'log': {'mount': messages()}}
    if not e:
        res['ro'] = is_ro()
        save(out + '.mounted', res)
        res['walk'] = Walk(t0, run['probe']).result()
        res['log']['walk'] = messages()
        if run['rw']:
            res['ops'] = []
            for o in run['ops']:
                try:
                    op(o)
                    res['ops'].append([o, 'ok'])
                except OSError as x:
                    res['ops'].append([o, err(x.errno)])
            os.sync()
            res['log']['write'] = messages()
            res['ro after'] = is_ro()
            if run['ops']:
                res['walk after'] = Walk(t0).result()
                res['log']['walk after'] = messages()
        res['umount'] = 'ok' if libc.umount(M.encode()) == 0 else err(ctypes.get_errno())
        res['log']['umount'] = messages()
    sh('losetup', '-d', dev)
    if run['rw']:
        if not e:
            dev = loop(img, True)
            e = mount(dev, run['opts'], False)
            res['again'] = {'mount': err(e) if e else 'ok'}
            if not e:
                res['again'].update(Walk(t0).result())
                libc.umount(M.encode())
            res['log']['again'] = messages()
            sh('losetup', '-d', dev)
        subprocess.run(['cp', '--sparse=always', img, '/job/after/%s.img' % run['key']], check=True)
    save(out, res)


def main():
    with open(sys.argv[1]) as f:
        job = json.load(f)
    os.makedirs('/job/results')
    os.makedirs('/job/after')
    open('/job/' + job['token'], 'w').close()
    if not os.path.exists('/dev/loop-control'):
        sh('mount', '-t', 'devtmpfs', 'dev', '/dev')
    sh('mount', '-t', 'debugfs', 'none', '/sys/kernel/debug')
    for k, v in (('panic_on_oops', 1), ('panic', -1), ('printk', 7), ('printk_ratelimit', 0)):
        with open('/proc/sys/kernel/' + k, 'w') as f:
            f.write(str(v))
    for run in job['runs']:
        out = '/job/results/%s.json' % run['key']
        save('/job/current', run['key'])
        if os.path.exists(ONCE):            # a WARN_ON_ONCE speaks once per boot: make it speak in every run
            with open(ONCE, 'w') as f:
                f.write('1')
        pid = os.fork()
        if pid == 0:
            try:
                one(run, out)
            except BaseException as e:
                save(out + '.fault', '%s: %s' % (type(e).__name__, e))
            os._exit(0)
        end = time.monotonic() + job['timeout']
        while not os.waitpid(pid, os.WNOHANG)[0]:
            if time.monotonic() > end:
                stack = open('/proc/%d/stack' % pid).read() if os.path.exists('/proc/%d/stack' % pid) else ''
                save(out + '.hang', {'seconds': job['timeout'], 'stack': stack, 'log': messages()[-40:]})
                os.kill(pid, signal.SIGKILL)
                os.sync()
                return                                      # the next boot has a sound kernel
            time.sleep(0.005)
        if os.path.ismount(M):
            return
        try:
            os.remove('/tmp/' + run['key'])
        except OSError:
            pass
    save('/job/current', '')


main()
