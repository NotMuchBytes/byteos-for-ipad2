#!/bin/sh
# Developer-only finalization. Run only after tests, then wait for QEMU to exit.
set -eu
[ "$(id -u)" = 0 ] || { echo 'Root is required'; exit 1; }
sed -i '/^ttyS0:/d' /etc/inittab
rm -f /usr/local/sbin/slate-build-console
cat > /etc/slate/bridge.json <<'EOF'
{"base":"http://10.0.2.2:8765","token":""}
EOF
chown slate:slate /etc/slate/bridge.json
chmod 600 /etc/slate/bridge.json
profile=/home/slate/.mozilla/firefox/slate.default
if [ -d "$profile" ]; then
    find "$profile" -mindepth 1 -maxdepth 1 ! -name user.js -exec rm -rf '{}' +
fi
rm -rf /home/slate/.cache/mozilla
find /home/slate/.mozilla/firefox -mindepth 1 -maxdepth 1 -type d ! -name slate.default -exec rm -rf '{}' +
cat > /home/slate/.mozilla/firefox/profiles.ini <<'EOF'
[General]
StartWithLastProfile=1
Version=2
[Profile0]
Name=slate
IsRelative=1
Path=slate.default
Default=1
EOF
rm -f /var/log/slate-session.log /var/log/Xorg.0.log* /var/log/messages /tmp/measure.py
chown -R slate:slate /home/slate
fstrim -av 2>/dev/null || true
sync
echo SLATE_SEALED
poweroff
