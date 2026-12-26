CASE = 'UDF-VDS-049'; ROUTE = 0
# --uuid fixes the value (the route's labelled choice)
HOST = '$MKUDFFS --uuid=0123456789abcdef --new-file img.img 1024'
CHECKS = [
    ('pvd', 72, 1, 8),
    ('pvd', 73, 16, b'0123456789abcdef'),
    ('pvd', 89, 8, b'LinuxUDF'),
    ('pvd', 97, 102, bytes(102)),
    ('pvd', 199, 1, 25),
    ('pvd', 378, 2, ('ne', 0)),    # recordingDateAndTime year set
]
# NOT CHECKED recordingDateAndTime equals the build time
