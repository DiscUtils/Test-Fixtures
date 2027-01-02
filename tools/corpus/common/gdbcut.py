#!/usr/bin/env python3
"""Run one build-VM call with the kernel debugger attached: the cut point of a writer inside one system call (a crash step
{"crash": "gdb"}). The VM command (`vm-run.sh --gdb ...`) waits for gdb before it boots; gdb then runs the script against QEMU's
stub on tcp::1234 with the kernel's vmlinux (KASLR is off in the build VM). The script sets its breakpoints, continues, and at
the cut point ends the VM with `kill` (QEMU exits: the disk as a power cut leaves it). When the cut point is never reached, the
VM ends on its own and the build's aimed check finds the case missing.

Usage (Linux, as root):
    gdbcut.py SCRIPT VMLINUX -- VM-RUN.SH --gdb [ARG...]

Prints the VM command's output (stdout), gdb's on stderr. Exits with the VM command's exit code; 2 on bad arguments or when gdb
cannot attach. One such call at a time (the stub's port is fixed). Python 3.9+, standard library only.
"""
import socket
import subprocess
import sys
import time

PORT = 1234
GDB_TIMEOUT = 3600   # seconds: the whole VM call, boot to cut


def wait_port(proc, deadline):
    """True once QEMU's gdb stub accepts connections; False when the VM command ended or the deadline passed."""
    while time.monotonic() < deadline and proc.poll() is None:
        try:
            with socket.create_connection(("127.0.0.1", PORT), timeout=1):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def main(argv):
    if len(argv) < 4 or argv[2] != "--" or "--gdb" not in argv[3:]:
        print("usage: gdbcut.py SCRIPT VMLINUX -- VM-RUN.SH --gdb [ARG...]", file=sys.stderr)
        return 2
    script, vmlinux, cmd = argv[0], argv[1], argv[3:]
    vm = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if not wait_port(vm, time.monotonic() + 120):
        vm.kill()
        out = vm.communicate()[0]
        sys.stdout.buffer.write(out)
        print("gdbcut: the VM's gdb stub never listened", file=sys.stderr)
        return 2
    # the port probe above was a connection of its own; QEMU's stub takes the next one
    try:
        g = subprocess.run(["gdb", "-batch", "-nx", "-ex", f"target remote 127.0.0.1:{PORT}", "-x", script, vmlinux],
                           stdout=sys.stderr, stderr=sys.stderr, timeout=GDB_TIMEOUT)
        print(f"gdbcut: gdb exit {g.returncode}", file=sys.stderr)
    except subprocess.TimeoutExpired:
        print(f"gdbcut: gdb still running after {GDB_TIMEOUT} s, the VM is stopped", file=sys.stderr)
        vm.kill()
    out = vm.communicate()[0]
    sys.stdout.buffer.write(out)
    sys.stdout.flush()
    return vm.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
