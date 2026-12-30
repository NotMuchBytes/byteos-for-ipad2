#!/bin/sh
# Runs inside the installed Alpine root, not on the Windows host.
set -eux
apk add --no-cache python3 python3-tkinter font-dejavu openbox \
    xorg-server xf86-video-vesa xf86-input-libinput xinit xrandr xset xauth \
    eudev firefox-esr doas ca-certificates dbus at-spi2-core py3-gobject3 py3-gobject3-atspi \
    xdotool xprop xwininfo xterm alsa-utils pulseaudio pulseaudio-alsa pulseaudio-utils \
    ffmpeg-libavcodec freerdp
id slate >/dev/null 2>&1 || adduser -D -s /bin/sh slate
passwd -l root || true
passwd -l slate || true
for group in video input audio; do addgroup slate "$group"; done
mkdir -p /opt/slate /etc/slate /usr/local/bin /usr/local/sbin /usr/src/slate \
    /etc/X11/xorg.conf.d /etc/firefox/policies /home/slate/.mozilla/firefox/slate.default
cp -R /tmp/slate-build/. /usr/src/slate/
cp /tmp/slate-build/guest/*.py /opt/slate/
mkdir -p /opt/slate/site-icons
cp /tmp/slate-build/guest/site-icons/*.png /opt/slate/site-icons/
cp /tmp/slate-build/build/slate.initd /etc/init.d/slate
cp /tmp/slate-build/build/slate-session /usr/local/bin/slate-session
cp /tmp/slate-build/build/slate-desktop /usr/local/bin/slate-desktop
cp /tmp/slate-build/build/slate-memory.initd /etc/init.d/slate-memory
cp /tmp/slate-build/build/boot-report.py /opt/slate/boot-report.py
chmod 755 /etc/init.d/slate /etc/init.d/slate-memory /usr/local/bin/slate-session /usr/local/bin/slate-desktop
printf 'permit nopass slate cmd /sbin/poweroff\npermit nopass slate cmd /sbin/reboot\n' > /etc/doas.d/slate.conf
chmod 600 /etc/doas.d/slate.conf
cat > /etc/X11/xorg.conf.d/10-slate.conf <<'EOF'
Section "ServerFlags"
    Option "AutoAddDevices" "true"
    Option "DontVTSwitch" "false"
EndSection
Section "Device"
    Identifier "Slate VGA"
    Driver "vesa"
EndSection
Section "Monitor"
    Identifier "Slate Panel"
    HorizSync 30-80
    VertRefresh 50-75
    Modeline "1024x768" 65.00 1024 1048 1184 1344 768 771 777 806 -hsync -vsync
EndSection
Section "Screen"
    Identifier "Slate Screen"
    Device "Slate VGA"
    Monitor "Slate Panel"
    DefaultDepth 24
    SubSection "Display"
        Depth 24
        Virtual 1024 768
        Modes "1024x768"
    EndSubSection
EndSection
EOF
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
cat > /home/slate/.mozilla/firefox/slate.default/user.js <<'EOF'
// Keep browser security, sandboxing and site isolation enabled.
user_pref("dom.ipc.processCount", 1);
user_pref("dom.ipc.processCount.webIsolated", 1);
user_pref("browser.cache.disk.capacity", 32768);
user_pref("browser.sessionstore.interval", 60000);
user_pref("browser.startup.page", 0);
user_pref("browser.startup.homepage", "about:blank");
user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("browser.aboutwelcome.enabled", false);
user_pref("browser.newtabpage.enabled", false);
user_pref("browser.newtabpage.activity-stream.feeds.section.topstories", false);
user_pref("browser.newtabpage.activity-stream.showSponsored", false);
user_pref("media.autoplay.default", 5);
user_pref("gfx.webrender.software", true);
user_pref("accessibility.force_disabled", -1);
EOF
cat > /etc/firefox/policies/policies.json <<'EOF'
{"policies":{"DisableTelemetry":true,"DisableFirefoxStudies":true,"DontCheckDefaultBrowser":true,"OverrideFirstRunPage":"","OverridePostUpdatePage":""}}
EOF
chown -R slate:slate /home/slate
echo 'slate' > /etc/hostname
cat > /etc/sysctl.d/90-slate.conf <<'EOF'
vm.swappiness=80
vm.vfs_cache_pressure=100
EOF
echo 'noatime is configured for persistent filesystems; compressed RAM swap has priority over disk swap.' > /etc/slate/memory-notes
sed -i '/[[:space:]]ext4[[:space:]]/s/relatime/noatime/g' /etc/fstab
# No login manager, desktop environment, SSH, cron, printing, discovery or audio daemon.
for name in crond sshd acpid ntpd chronyd; do rc-update del "$name" default 2>/dev/null || true; done
rc-update add udev sysinit
rc-update add udev-trigger sysinit
rc-update del mdev sysinit 2>/dev/null || true
rc-update add slate-memory boot
rc-update add slate default
sed -i '/^tty[1-6]:/s/^/#/' /etc/inittab
# Build-only console: build_vm.py removes this before the release boot tests.
sed -i '/^ttyS0:/d' /etc/inittab
cat >> /etc/inittab <<'EOF'
ttyS0::respawn:/sbin/getty -n -l /usr/local/sbin/slate-build-console 115200 ttyS0 vt100
EOF
printf '#!/bin/sh\nexec /bin/sh -l\n' > /usr/local/sbin/slate-build-console
chmod 700 /usr/local/sbin/slate-build-console
cat > /etc/slate/bridge.json <<'EOF'
{"base":"http://10.0.2.2:8765","token":""}
EOF
chown slate:slate /etc/slate/bridge.json
chmod 600 /etc/slate/bridge.json
mkdir -p /etc/conf.d
printf 'rc_parallel="YES"\n' >> /etc/rc.conf
echo 'ByteOS 0.4.0' > /etc/slate/version
apk list --installed > /usr/src/slate/INSTALLED-PACKAGES.txt
rm -rf /tmp/slate-build /var/cache/apk/*
echo SLATE_CONFIGURED
