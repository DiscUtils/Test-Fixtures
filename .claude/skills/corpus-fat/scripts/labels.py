"""What three tools show as the label of a FAT volume: the drivers show none (phase2.py, make-designs.py; rules.md section 8). In the build VM and
on the host. `fatlabel` is dosfstools 4.2, `mlabel` mtools 4.0.50, `blkid` the util-linux of the build system."""
import re
import subprocess

TOOLS = "/opt/corpus/tools"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "TZ": "UTC", "LC_ALL": "C.UTF-8", "MTOOLS_SKIP_CHECK": "1", "MTOOLSRC": "/dev/null"}
COMMANDS = {"fatlabel": [f"{TOOLS}/dosfstools-4.2/sbin/fatlabel", "DEV"], "mlabel": [f"{TOOLS}/mtools-4.0.50/bin/mlabel", "-s", "-i", "DEV", "::"],
            "blkid": ["blkid", "-p", "-o", "value", "-s", "LABEL", "DEV"]}
# what fatlabel prints on its standard output before the label, or without one (dosfstools 4.2, src/boot.c check_backup_boot and read_fsinfo): no part of it
NOTES = re.compile(rb"(?:There is no backup boot sector\.\n(?:And there is no space for creating one!|  Auto-creating backup boot block\.\nCreated backup of boot sector in sector \d+)"
                   rb"|There are differences between boot sector and its backup\.\n.*?\n  Not automatically fixing this\."
                   rb"|No FSINFO sector\n  Not automatically creating it\."
                   rb"|FSINFO sector has bad magic number\(s\):\n.*?\n  Auto-correcting it\.)(?:\n|\Z)", re.S)


def without_notes(text):
    while m := NOTES.match(text):
        text = text[m.end():]
    return text


def shown(dev):
    """({tool: the label as bytes, or None: it says that there is none}, [the tools that failed])."""
    out, failed = {}, []
    for name, argv in COMMANDS.items():
        try:
            r = subprocess.run([str(dev) if a == "DEV" else a for a in argv], env=ENV, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            r = None
        text = r.stdout.rstrip(b"\n") if r else b""
        if r is None or r.returncode and not (name == "blkid" and r.returncode == 2):   # blkid: 2 is `nothing found`
            out[name] = None
            failed.append(name)
        elif name == "mlabel":
            m = re.search(rb"Volume label is (.*?)(?: \(abbr=.*\))?\s*$", text, re.S)
            out[name] = m[1].rstrip(b" ") or None if m else None      # an entry of spaces only is no label, as for the other two
            if not m and b"has no label" not in text:
                failed.append(name)
        else:
            out[name] = (without_notes(text) if name == "fatlabel" else text).rstrip(b" ") or None
            if out[name] and len(out[name].decode("utf-8", "replace")) > 11:
                raise ValueError(f"{name}: no label, but something that this module does not know: {text!r}")
    return out, failed


def agree(mine, said):
    """How many of the tools show `mine`, the 11 bytes without the spaces at their end, or None: as those bytes, or as the text of code page 850, dosfstools' and mtools' own."""
    mine = mine and mine.split(b"\0")[0]                          # the tools print a text that ends at a zero
    forms = {None} if not mine else {mine, mine.decode("cp850").encode("utf-8")}
    return sum((v or None) in forms for v in said.values())
