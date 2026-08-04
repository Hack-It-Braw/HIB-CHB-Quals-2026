#!/bin/sh
set -eu

DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
exec qemu-system-x86_64 \
    -m 128M \
    -cpu qemu64 \
    -kernel "$DIR/bzImage" \
    -initrd "$DIR/rootfs.cpio.gz" \
    -append "console=ttyS0 root=/dev/ram rdinit=/init quiet nokaslr nosmep nosmap panic=1 oops=panic loglevel=3" \
    -nographic \
    -monitor none \
    -serial stdio \
    -no-reboot \
    -net none
