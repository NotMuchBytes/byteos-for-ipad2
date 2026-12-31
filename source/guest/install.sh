#!/bin/sh
# Run as root after installing Alpine to the VM's vda disk.
set -eu
USER_NAME="${1:-slate}"
[ "$(id -u)" = 0 ] || { echo "Run as root."; exit 1; }
case "$USER_NAME" in *[!a-zA-Z0-9_-]*|"") echo "Invalid user"; exit 1;; esac
[ "$USER_NAME" != root ] || { echo "Use an ordinary user, not root."; exit 1; }
SOURCE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
if ! id "$USER_NAME" >/dev/null 2>&1; then adduser "$USER_NAME"; fi
HOME_DIR="$(awk -F: -v u="$USER_NAME" '$1==u {print $6}' /etc/passwd)"
[ -d "$HOME_DIR" ] || { echo "User home not found"; exit 1; }
if [ -e "$HOME_DIR/.xinitrc" ] && [ ! -e "$HOME_DIR/.xinitrc.slate-backup" ]; then
    cp -p "$HOME_DIR/.xinitrc" "$HOME_DIR/.xinitrc.slate-backup"
fi
setup-xorg-base
apk add python3 python3-tkinter font-dejavu openbox xrandr
for group in video input; do
    if grep -q "^$group:" /etc/group && ! id -Gn "$USER_NAME" | tr ' ' '\n' | grep -qx "$group"; then
        addgroup "$USER_NAME" "$group"
    fi
done
mkdir -p /opt/slate /etc/slate /usr/local/bin
cp "$SOURCE/slate.py" "$SOURCE/games.py" "$SOURCE/bridge.py" /opt/slate/
cp "$SOURCE/tile_icons.py" "$SOURCE/guest_browser.py" /opt/slate/
if [ -d "$SOURCE/site-icons" ]; then
    cp -R "$SOURCE/site-icons" /opt/slate/
fi
chmod 644 /opt/slate/*.py
if [ -f "$SOURCE/bridge.json" ]; then
    cp "$SOURCE/bridge.json" /etc/slate/bridge.json
    chown "$USER_NAME" /etc/slate/bridge.json
    chmod 600 /etc/slate/bridge.json
fi
cat > /usr/local/bin/slate <<'EOF'
#!/bin/sh
exec python3 /opt/slate/slate.py "$@"
EOF
chmod 755 /usr/local/bin/slate
cat > "$HOME_DIR/.xinitrc" <<'EOF'
#!/bin/sh
xrandr -s 1024x768 2>/dev/null || true
xset s off 2>/dev/null || true
xset -dpms 2>/dev/null || true
openbox &
exec /usr/local/bin/slate
EOF
chown "$USER_NAME" "$HOME_DIR/.xinitrc"
chmod 755 "$HOME_DIR/.xinitrc"
echo "Installed. Log in at the VM console as $USER_NAME and run: startx"
