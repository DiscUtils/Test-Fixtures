"""Where things are, and the locks that let several units work at once: the repository above these scripts (a draft folder or .claude/skills), and the tools of the WSL side."""
import contextlib, os, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "catalog").is_dir() and (p / "tools" / "corpus").is_dir())
sys.path[:0] = [str(HERE), str(ROOT / "tools" / "corpus" / "common")]
HOME = os.path.expanduser("~")
QEMU = os.environ.get("QEMU", HOME + "/corpus-vhd/tools/qemu-11.2.0/qemu-11.2.0/build")          # qemu-img, qemu-io
LIBVMDK = os.environ.get("LIBVMDK", HOME + "/corpus-vmdk/tools/libvmdk-20260714")
SEVENZIP = os.environ.get("SEVENZIP", HOME + "/corpus-vhd/tools/7zip-26.07/7zz")
CONVERT = os.environ.get("VMDK_CONVERT", HOME + "/corpus-vmdk/tools/open-vmdk-v0.3.13/vmdk-convert")


@contextlib.contextmanager
def lock(name):
    """(Windows) one at a time; freed by the system when the process ends, so that nothing stale is left"""
    import msvcrt
    folder = ROOT / ".corpus-work/vmdk/locks"; folder.mkdir(parents=True, exist_ok=True); told = False
    with open(folder / (name + ".lock"), "a+b") as f:
        while True:
            try: f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); break
            except OSError:
                if not told: print(f"waiting for {name}", flush=True); told = True
                time.sleep(.3)
        try: yield
        finally: f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
