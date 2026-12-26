#!/usr/bin/env python3
"""Runs inside the corpus VM (see mountcheck.py): mounts each image of job.json and records what the kernel shows.

Usage: mountcheck_guest.py WORKDIR. Reads WORKDIR/job.json, writes /job/results/<key>.json per image and /job/current.
One child process per image, killed after the timeout; a child that cannot be killed ends the run (the host boots again).
"""
import ctypes
import errno
import hashlib
import json
import os
import signal
import stat
import subprocess
import sys
import time

FILE_CAP = 5 << 30          # bytes read of one file
TOTAL_CAP = 10 << 30        # bytes read of one image
COPY_CAP = 1 << 28          # a larger image is mounted where it lies, not copied into the guest's tmpfs
ENTRY_CAP = 200_000
DEPTH_CAP = 300
libc = ctypes.CDLL(None, use_errno=True)


def text(b):
    return b.decode('utf-8', 'backslashreplace')


def err(e):
    return errno.errorcode.get(e, str(e))


def save(path, obj):
    with open(path + '.part', 'w') as f:
        json.dump(obj, f)
        f.flush()
        os.fsync(f.fileno())
    os.rename(path + '.part', path)


def getdents(fd):
    """(entries [name, ino, type] in readdir order with . and .., errno or None)."""
    out, buf = [], ctypes.create_string_buffer(65536)
    while True:
        n = libc.syscall(217, fd, buf, len(buf))            # getdents64, x86_64
        if n < 0:
            return out, ctypes.get_errno()
        if n == 0:
            return out, None
        raw, p = buf.raw[:n], 0
        while p < n:
            ino = int.from_bytes(raw[p:p + 8], 'little')
            reclen = int.from_bytes(raw[p + 16:p + 18], 'little')
            out.append([raw[p + 19:p + reclen].split(b'\0', 1)[0], ino, raw[p + 18]])
            p += reclen
            if len(out) > ENTRY_CAP:
                return out, None


class Walk:
    def __init__(self, mnt):
        self.mnt, self.nodes, self.errors, self.read, self.count = mnt, {}, [], 0, 0

    def fail(self, path, op, e):
        self.errors.append([text(path), op, err(e.errno if isinstance(e, OSError) else e)])

    def xattrs(self, full, path, node):
        try:
            names = os.listxattr(full, follow_symlinks=False)
        except OSError as e:
            if e.errno != errno.EOPNOTSUPP:
                self.fail(path, 'listxattr', e)
            node['listxattr_errno'] = err(e.errno)
            return
        out = {}
        for n in names:
            try:
                v = os.getxattr(full, n, follow_symlinks=False)
                out[text(os.fsencode(n))] = {'len': len(v), 'sha256': hashlib.sha256(v).hexdigest(), 'head': v[:32].hex()}
            except OSError as e:
                self.fail(path, f'getxattr {n}', e)
                out[text(os.fsencode(n))] = {'errno': err(e.errno)}
        if out:
            node['xattrs'] = out

    def file(self, full, path, node):
        h, n = hashlib.sha256(), 0
        try:
            fd = os.open(full, os.O_RDONLY | os.O_NOFOLLOW)
        except OSError as e:
            self.fail(path, 'open', e)
            node['open_errno'] = err(e.errno)
            return
        try:
            while n < FILE_CAP and self.read < TOTAL_CAP:
                try:
                    b = os.read(fd, 1 << 17)
                except OSError as e:
                    self.fail(path, f'read at {n}', e)
                    node['read_errno'], node['read_errno_at'] = err(e.errno), n
                    break
                if not b:
                    node['sha256'] = h.hexdigest()
                    break
                h.update(b)
                n += len(b)
                self.read += len(b)
            else:
                node['capped'] = True
        finally:
            os.close(fd)
        node['read'] = n

    def node(self, full, path):
        """lstat and everything but a directory's children; returns (node, is_dir)."""
        node = self.nodes[text(path)] = {}
        try:
            s = os.lstat(full)
        except OSError as e:
            self.fail(path, 'lstat', e)
            node['lstat_errno'] = err(e.errno)
            return node, False
        node.update(mode=s.st_mode, uid=s.st_uid, gid=s.st_gid, size=s.st_size, mtime=s.st_mtime_ns // 10 ** 9,
                    nlink=s.st_nlink, ino=s.st_ino, rdev=s.st_rdev, blocks=s.st_blocks)
        self.xattrs(full, path, node)
        if stat.S_ISLNK(s.st_mode):
            try:
                t = os.readlink(full)
                node['target'], node['target_len'] = text(t), len(t)
            except OSError as e:
                self.fail(path, 'readlink', e)
                node['readlink_errno'] = err(e.errno)
        elif stat.S_ISREG(s.st_mode):
            self.file(full, path, node)
        return node, stat.S_ISDIR(s.st_mode)

    def directory(self, full, path, node, above):
        try:
            fd = os.open(full, os.O_RDONLY | os.O_DIRECTORY)
        except OSError as e:
            self.fail(path, 'opendir', e)
            node['open_errno'] = err(e.errno)
            return
        try:
            entries, e = getdents(fd)
        finally:
            os.close(fd)
        node['entries'] = [[text(n), ino, t] for n, ino, t in entries]
        if e is not None:
            self.fail(path, 'readdir', e)
            node['readdir_errno'] = err(e)
        for name, _, _ in entries:
            if name in (b'.', b'..'):
                continue
            self.count += 1
            if self.count > ENTRY_CAP:
                node['capped'] = True
                return
            p = path.rstrip(b'/') + b'/' + name
            child, isdir = self.node(os.path.join(full, name), p)
            if isdir:
                if child['ino'] in above or len(above) >= DEPTH_CAP:
                    child['not_entered'] = 'cycle' if child['ino'] in above else 'depth'
                else:
                    self.directory(os.path.join(full, name), p, child, above | {child['ino']})

    def unlisted_xattrs(self, names):
        """getxattr by name for the xattrs the image holds that listxattr did not show. Not errors: kept on the node."""
        for path, wanted in names.items():
            node = self.nodes.get(path)
            if node is None or 'mode' not in node:
                continue
            for n in wanted:
                b = bytes.fromhex(n)
                if b'\0' in b or text(b) in node.get('xattrs', {}):
                    continue
                try:
                    v = os.getxattr(self.mnt + path.encode('utf-8', 'surrogateescape'), b, follow_symlinks=False)
                    got = {'len': len(v), 'head': v[:32].hex()}
                except (OSError, ValueError) as e:
                    got = {'errno': err(getattr(e, 'errno', 0))}
                node.setdefault('unlisted_xattrs', {})[text(b)] = got

    def walk(self, probes):
        root, isdir = self.node(self.mnt, b'/')
        if isdir:
            self.directory(self.mnt, b'/', root, {root.get('ino')})
        missed = {}                                         # names the image holds that readdir did not show: look them up
        for p in probes:
            b = bytes.fromhex(p)
            if b'\0' not in b and text(b) not in self.nodes and len(missed) < 500:
                try:
                    s = os.lstat(self.mnt + b'/' + b.lstrip(b'/'))
                    missed[text(b)] = {'mode': s.st_mode, 'size': s.st_size, 'ino': s.st_ino}
                    if stat.S_ISREG(s.st_mode) and s.st_size <= 1 << 24:
                        with open(self.mnt + b'/' + b.lstrip(b'/'), 'rb') as f:
                            missed[text(b)]['sha256'] = hashlib.sha256(f.read()).hexdigest()
                except OSError as e:
                    missed[text(b)] = {'errno': err(e.errno)}
        return missed


def sh(*args):
    r = subprocess.run(args, capture_output=True)
    return r.returncode, (r.stdout + r.stderr).decode(errors='replace').strip()


def mount_errno(img, offset):
    """The errno of mount(2) itself, on a loop device set up by hand (mount(8) only prints a message)."""
    r = subprocess.run(['losetup', '-f', '--show', '-r', *(['-o', str(offset)] if offset else []), img], capture_output=True)
    dev = r.stdout.decode().strip()       # stderr apart: it warns about a file that is no multiple of 512 bytes
    if r.returncode:
        return f'losetup: {r.stderr.decode(errors="replace").strip()}'
    try:
        if libc.mount(dev.encode(), b'/run/m', b'squashfs', 1, None) == 0:
            libc.umount(b'/run/m')
            return 'none (mounted on the second try)'
        return err(ctypes.get_errno())
    finally:
        sh('losetup', '-d', dev)


def one(job, out):
    src, offset = job['file'], job.get('mount_offset', 0)
    if os.path.getsize(src) > COPY_CAP:
        img = src
    else:
        img = f'/tmp/{job["key"]}'           # a path per image: mount(8) reuses a loop device that still holds the same file
        subprocess.run(['cp', '--sparse=always', src, img], check=True)
    sh('dmesg', '-C')
    res = {'id': job['key'], 'uname': os.uname().release}
    opts = 'ro,loop' + (f',offset={offset}' if offset else '')
    rc, msg = sh('mount', '-t', 'squashfs', '-o', opts, img, '/run/m')
    res.update(mount_options=opts, mount_exit=rc, mount_message=msg)
    if rc:
        res['mount_dmesg'] = sh('dmesg')[1].splitlines()
        res['mount_errno'] = mount_errno(img, offset)
        res['dmesg'] = res.pop('mount_dmesg')
        save(out, res)
        return
    res['dmesg_mount'] = sh('dmesg')[1].splitlines()
    res['proc_mounts'] = next((x for x in open('/proc/mounts') if ' /run/m ' in x), '').strip()
    save(out, dict(res, partial='mounted'))
    try:
        v = os.statvfs('/run/m')
        res['statfs'] = {k: getattr(v, 'f_' + k) for k in ('bsize', 'blocks', 'bfree', 'bavail', 'files', 'ffree', 'namemax')}
    except OSError as e:
        res['statfs'] = {'errno': err(e.errno)}
    w = Walk(b'/run/m')
    res['nodes'] = w.nodes
    res['probes'] = w.walk(job.get('probes', []))
    w.unlisted_xattrs(job.get('xattr_probes', {}))
    res['errors'] = w.errors
    res['umount_exit'], res['umount_message'] = sh('umount', '/run/m')
    res['dmesg'] = sh('dmesg')[1].splitlines()
    save(out, res)


def main():
    work = sys.argv[1]
    with open(os.path.join(work, 'job.json')) as f:
        job = json.load(f)
    sh('mount', '-t', 'devtmpfs', 'dev', '/dev')
    for k, v in (('panic_on_oops', 1), ('softlockup_panic', 1), ('hung_task_timeout_secs', 30), ('hung_task_panic', 1), ('panic', -1)):
        try:
            with open(f'/proc/sys/kernel/{k}', 'w') as f:
                f.write(str(v))
        except OSError:
            pass
    sh('dmesg', '-n', '7')                                  # an oops reaches console.log even when the VM then ends
    os.makedirs('/job/results', exist_ok=True)
    for item in job['images']:
        out = f'/job/results/{item["key"]}.json'
        save('/job/current', item['key'])
        start = time.monotonic()
        timeout = job['timeout'] + os.path.getsize(item['file']) // (10 << 20)
        pid = os.fork()
        if pid == 0:
            try:
                one(item, out)
            except BaseException as e:
                save(out + '.fault', repr(e))
            os._exit(0)
        status = None
        while time.monotonic() - start < timeout:
            done, status = os.waitpid(pid, os.WNOHANG)
            if done:
                break
            time.sleep(0.01)
        else:
            os.kill(pid, signal.SIGKILL)
            time.sleep(2)
            gone = os.waitpid(pid, os.WNOHANG)[0]
            save(out + '.hang', {'seconds': timeout, 'killed': bool(gone), 'dmesg': sh('dmesg')[1].splitlines()[-60:]})
            if not gone or sh('umount', '/run/m')[0] and os.path.ismount('/run/m'):
                return
            continue
        if status:
            save(out + '.fault', f'child wait status {status}')
        sh('losetup', '-D')
        if os.path.exists(f'/tmp/{item["key"]}'):
            os.remove(f'/tmp/{item["key"]}')
        if os.path.ismount('/run/m') and sh('umount', '/run/m')[0]:
            return                                          # a stuck mount: leave the rest to the next boot
    save('/job/current', '')


main()
