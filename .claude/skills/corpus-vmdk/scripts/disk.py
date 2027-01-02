"""What a virtual disk holds, said before it is built (from corpus-vhd): the listing comes from here and never from a reader."""
import hashlib
import content
M = 1 << 20


class Disk:
    """What the virtual disk holds: runs of [offset, length, kind, seed, identity]; kind is content, hard (stream 1 of the generator, which does not
    compress), zero, error, bytes"""
    list = None; sector_open = False; unsaid = marks = ()                    # marks: offsets at which a range of the listing has to end
    def __init__(self, size, sector=512): self.size, self.sector, self.runs = size, sector, [[0, size, "zero", None, None]]
    def _set(self, at, n, *what):
        out = []
        for r in self.runs:
            a, b = r[0], r[0] + r[1]
            if b <= at or a >= at + n: out.append(r); continue
            if a < at: out.append([a, at - a, *r[2:]])
            if b > at + n: out.append([at + n, b - at - n, *r[2:]])
        self.runs = sorted(out + [[at, n, *what]]); return self
    def put(self, at, n, who="/image", seed=None): return self._set(at, n, "content", seed, who)
    def hard(self, at, n, who="/image", seed=None): return self._set(at, n, "hard", seed, who)
    def skip(self, at, n):
        """no right value: the listing leaves the range out, and nothing is compared there"""
        self.zero(at, n); self.unsaid = [*self.unsaid, (at, n)]; return self
    def zero(self, at, n): return self._set(at, n, "zero", None, None)
    def err(self, at, n): return self._set(at, n, "error", None, None)
    def raw(self, at, data): return self._set(at, len(data), "bytes", data, None)
    def every(self, at, step, n, count, who="/image"):
        for k in range(count): self.runs.append([at + k * step, n, "content", None, who, "over"])
        return self
    def done(self, slug):
        over = {r[0]: r for r in self.runs if len(r) == 6}; base = [r for r in self.runs if len(r) == 5]
        if over:                                              # many small runs over a few large ones: one pass
            out = []; over = [over[k] for k in sorted(over)]
            for r in base:
                at, stop = r[0], r[0] + r[1]
                for o in [o for o in over if r[0] <= o[0] < stop]:
                    if o[0] > at: out.append([at, o[0] - at, *r[2:]])
                    out.append(o[:5]); at = o[0] + o[1]
                if at < stop: out.append([at, stop - at, *r[2:]])
            base = out
        runs = []
        for r in base:
            r = [*r[:3], (r[3] or slug) if r[2] in ("content", "hard") else r[3], r[4]]
            if runs and runs[-1][2:] == r[2:] and r[2] != "bytes" and runs[-1][0] + runs[-1][1] == r[0]: runs[-1][1] += r[1]
            else: runs.append(r)
        self.runs = runs; return self
    @staticmethod
    def without(l, a, n):
        assert l[2] == "zeros"; return [p for p in ([l[0], a - l[0], "zeros", None], [a + n, l[0] + l[1] - a - n, "zeros", None]) if p[1] > 0]
    def ranges(self):
        """[offset, length, holds, sha256] of the whole disk: data by whole MiB, a stretch of zeros or of what fails as one"""
        if self.list is None:
            marks = {0, self.size, *self.marks}
            for r in self.runs:
                if r[2] == "error" or r[1] >= M: marks |= {r[0], r[0] + r[1]}
            for at, n in self.unsaid: marks |= {at, at + n}
            out = []; k = 0; marks = sorted(marks)
            for a, b in zip(marks, marks[1:]):
                while a < b:
                    while self.runs[k][0] + self.runs[k][1] <= a: k += 1
                    r = self.runs[k]
                    if r[2] not in ("content", "hard", "bytes") and r[0] + r[1] >= b: n, what, h = b - a, {"zero": "zeros", "error": "error"}[r[2]], None
                    elif r[2] == "zero" and r[0] + r[1] - a >= M: n = (r[0] + r[1]) // M * M - a; what, h = "zeros", None; n = n if n > 0 else M
                    else:
                        n = min(b, (a // M + 1) * M) - a; part = b""; j = k
                        while len(part) < n:
                            q = self.runs[j]; at = a + len(part); m = min(q[0] + q[1], a + n) - at; assert q[2] != "error"
                            part += bytes(m) if q[2] == "zero" else q[3][at - q[0]:at - q[0] + m] if q[2] == "bytes" else content.stream(q[3], q[4], at, m, 1 if q[2] == "hard" else 2); j += 1
                        what, h = ("zeros", None) if part.count(0) == n else ("data", hashlib.sha256(part).hexdigest())
                    if out and h is None and out[-1][2] == what and out[-1][0] + out[-1][1] == a: out[-1][1] += n
                    else: out.append([a, n, what, h])
                    a += n
            for a, n in self.unsaid: out = [x for l in out for x in ([l] if l[0] + l[1] <= a or a + n <= l[0] else self.without(l, a, n))]
            self.list = out
        return self.list
