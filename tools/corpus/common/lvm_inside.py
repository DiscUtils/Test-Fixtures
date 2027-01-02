"""LVM2's listing of what is inside a disk set (formats.Format.inside): the size that lvcreate asked for a logical volume, followed
through the log's commands. formats.load gives it to the `lvm` plug-in that has no `inside` of its own. Not run by itself. Python 3.9+,
standard library only."""
import re

import written


class Volumes(written.Tree):
    """written.py's objects, with the sizes of the logical volumes."""

    def __init__(self):
        super().__init__()
        self.extents = {}   # volume group -> bytes of an extent

    def do_lvcreate(self, args, paths):   # a plain volume with a size and a name
        at = {x: args[i + 1] for i, x in enumerate(args[:-1]) if x in ("-L", "--size", "-n", "--name")}
        size, name = at.get("-L", at.get("--size")), at.get("-n", at.get("--name"))
        group = next((x for x in args if re.fullmatch(r"(/dev/)?[\w.+-]+", x) and "/" + x + "/" + str(name) in self.nodes), None)
        m = re.fullmatch(r"(\d+)([bskmgt]?)b?", (size or "").lower())
        if group and m and not {"-V", "--virtualsize", "-s", "--snapshot"} & set(args):
            word = lambda *names: next((args[i + 1] for i, x in enumerate(args[:-1]) if x in names), None)  # noqa: E731
            step = self.extents.get(group, 4 << 20) * int(word("-i", "--stripes") or 1)   # rounded up to extents, one in each stripe
            self.nodes[f"/{group}/{name}"].said["lv_size"] = -(-self.bytes_of(m) // step) * step

    @staticmethod
    def bytes_of(m):
        return int(m[1]) << {"b": 0, "s": 9, "k": 10, "m": 20, "": 20, "g": 30, "t": 40}[m[2]]

    def do_vgcreate(self, args, paths):
        for i, x in enumerate(args[:-1]):
            m = re.fullmatch(r"(\d+)([bskmgt]?)b?", args[i + 1].lower())
            if x in ("-s", "--physicalextentsize") and m:
                self.extents.update({y: self.bytes_of(m) for y in args if re.fullmatch(r"[\w.+-]+", y) and not y.startswith("-")})

    def do_lvextend(self, args, paths):
        for p, n in self.nodes.items():
            n.said.pop("lv_size", None)

    do_lvreduce = do_lvresize = do_lvconvert = do_lvrename = do_lvextend


def inside(commands, fx):
    tree = Volumes()
    for a in commands:
        tree.run(a)
    return {p: {"length": n.said.get("lv_size")} for p, n in tree.nodes.items() if n.kind == "file"}
