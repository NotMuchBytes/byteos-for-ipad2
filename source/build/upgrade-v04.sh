#!/bin/sh
# Provision an already-installed x86_64 Alpine filesystem from a live-ISO chroot.
# Run only against a powered-off copy of the v0.3.0 disk. No partitions are created.
set -eu
src="$1"
test -f "$src/guest/slate.py"
mkdir -p /opt/slate /usr/src/slate
cp -R "$src"/. /usr/src/slate/
cp "$src"/guest/*.py /opt/slate/
mkdir -p /opt/slate/site-icons
cp "$src"/guest/site-icons/*.png /opt/slate/site-icons/
cp "$src/build/slate-desktop" /usr/local/bin/slate-desktop
cp "$src/build/slate.initd" /etc/init.d/slate
cp "$src/build/slate-memory.initd" /etc/init.d/slate-memory
chmod 755 /usr/local/bin/slate-desktop /etc/init.d/slate /etc/init.d/slate-memory
printf 'ByteOS 0.4.0\n' > /etc/slate/version
printf 'ByteOS\n' > /etc/hostname
mkdir -p /home/slate/Downloads
chown slate:slate /home/slate/Downloads
# Start PulseAudio only when a browser or a sound control requests it.
mkdir -p /etc/pulse/daemon.conf.d
printf 'flat-volumes = no\nexit-idle-time = 30\n' > /etc/pulse/daemon.conf.d/90-byteos.conf
profile=/home/slate/.mozilla/firefox/slate.default/user.js
if ! grep -q 'accessibility.force_disabled' "$profile"; then
    printf 'user_pref("accessibility.force_disabled", -1);\n' >> "$profile"
fi
apk list --installed > /usr/src/slate/INSTALLED-PACKAGES.txt
