CASE = 'UDF-VAL-VRS-009'; ROUTE = 1
# a loop device as the whole non-removable disk, 4096 sectors chosen; no --bootarea, no --startblock
HOST = '''
truncate -s 2M img.img
dev=$(losetup -f --show img.img)
trap 'losetup -d $dev' EXIT
$MKUDFFS --media-type=hd $dev
sync
'''
def holds(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)
CHECKS = [
    ('avdp', 0, 2, 2),
    holds(lambda i: i.d[446:450] == bytes.fromhex('00000100')),     # not bootable, starting CHS 00 01 00
    holds(lambda i: i.d[450] == 0x07),
    holds(lambda i: i.d[454:462] == bytes.fromhex('0000000000100000')),   # LBA 0, 4096 sectors
    holds(lambda i: i.d[462:510] == bytes(48)),
    holds(lambda i: i.d[510:512] == b'\x55\xaa'),
    holds(lambda i: i.d[32769:32774] == b'BEA01'),
]
# NOT CHECKED disk signature and ending CHS (they follow the device)
