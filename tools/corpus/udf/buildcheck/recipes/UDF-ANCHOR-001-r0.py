CASE = 'UDF-ANCHOR-001'; ROUTE = 0
HOST = '$MKUDFFS --new-file img.img 4096'
CHECKS = [
    ('avdp:256', 12, 4, 256), ('avdp:N-256', 12, 4, 3839), ('avdp:N', 12, 4, 4095),
    ('avdp:N-256', 16, 16, lambda i: i.avdp()[16:32]),
    ('avdp:N', 16, 16, lambda i: i.avdp()[16:32]),
    ('lvd', 212, 4, 512),
]
