CASE = 'UDF-VRS-320'; ROUTE = 0
WRITER = ('udftools@2.2',)
# 4096 blocks is a choice
HOST = '$MKUDFFS --new-file --bootarea=mbr img.img 4096'

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
CHECKS = [
    ok(lambda i: i.d[510:512] == b'\x55\xaa'),
    ok(lambda i: i.d[450] == 7),                          # partition type
    ok(lambda i: i.d[447:450] == bytes(3)),               # starting CHS zero
    ok(lambda i: i.d[454:458] == bytes(4)),               # starting LBA 0
    ok(lambda i: i.d[451:454] != bytes(3)),               # ending CHS computed
]
