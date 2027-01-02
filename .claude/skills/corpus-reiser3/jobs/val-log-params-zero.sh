# mkreiserfs 3.x.0j writes 0 for every parameter of the log; Linux 6.12 uses the volume and loses its power
. $(dirname "$0")/lib.sh
rm -f $IMG; truncate -s 64M $IMG
linux612 'yes y | /opt/corpus/tools/reiserfsprogs-3.x.0j/sbin/mkreiserfs -f -v 2 /dev/vda
mkdir -p /run/m
mount -t reiserfs -o noatime /dev/vda /run/m
mkdir /run/m/docs
head -c 200 /dev/zero | tr "\0" a >/run/m/docs/draft.txt
head -c 100 /dev/zero | tr "\0" g >/run/m/docs/grow.txt
head -c 100 /dev/zero | tr "\0" x >/run/m/docs/gone.txt
umount /run/m'
linux612 'mkdir -p /run/m
mount -t reiserfs -o noatime /dev/vda /run/m
python3 -c "
import os
d = \"/run/m/docs/\"
os.rename(d + \"draft.txt\", d + \"final.txt\")
g = open(d + \"grow.txt\", \"ab\")
g.write(b\"h\" * 4900)
os.unlink(d + \"gone.txt\")
a = open(d + \"added.txt\", \"wb\")
a.write(b\"b\" * 3000)
for f in (g, a):
    f.flush()
    os.fsync(f.fileno())
os.fsync(os.open(d, os.O_RDONLY))
open(\"/proc/sysrq-trigger\", \"w\").write(\"b\")
"
' || true
