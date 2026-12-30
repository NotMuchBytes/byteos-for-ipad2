#!/bin/sh
# Build-only: this script formats ONLY the fresh virtual /dev/vda supplied by build_vm.py.
set -eux
[ "$(cat /sys/block/vda/size)" = 16777216 ] || { echo 'Expected the dedicated 8 GiB virtual disk'; exit 1; }
ip link set eth0 up
udhcpc -i eth0 -q -n -t 5
cat > /etc/apk/repositories <<'EOF'
https://dl-cdn.alpinelinux.org/alpine/v3.25/main
https://dl-cdn.alpinelinux.org/alpine/v3.25/community
EOF
echo slate > /etc/hostname
hostname slate
cat > /etc/network/interfaces <<'EOF'
auto lo
iface lo inet loopback
auto eth0
iface eth0 inet dhcp
EOF
rc-update add networking boot
apk update
ERASE_DISKS=/dev/vda BOOT_SIZE=128 BOOT_TIMEOUT=1 KERNELOPTS='quiet console=tty0 console=ttyS0,115200' \
    setup-disk -m sys -s 512 -k virt /dev/vda
mkdir -p /target
mount /dev/vda3 /target
mount /dev/vda1 /target/boot
for dir in dev proc sys; do mount --bind "/$dir" "/target/$dir"; done
cp /etc/resolv.conf /target/etc/resolv.conf
mkdir -p /target/tmp/slate-build
cp -R /media/slate-build/source/. /target/tmp/slate-build/
chroot /target /bin/sh /tmp/slate-build/build/configure.sh
sync
echo SLATE_BUILD_COMPLETE
poweroff
