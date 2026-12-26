CASE = 'UDF-NAME-222'; ROUTE = 0
HOST = 'truncate -s 8M img.img; $MKUDFFS --u16 --vid=abc img.img'
CHECKS = [
    ('pvd', 24, 31, b'\x10abc'.ljust(31, b'\x00')),
    ('pvd', 55, 1, 4),
    ('lvd', 84, 9, b'\x08LinuxUDF'),             # label left at its default
    ('lvd', 211, 1, 9),
]
