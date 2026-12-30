# Slate — iPad 2-inspired Alpine prototype
> Developer reference for the original prototype. For the preinstalled Slate VM, use the README.md in the release folder and double-click Start-Slate.cmd. The manual Alpine installation steps below are not required for normal use of the prebuilt image.
Version 0.1.1 | December 29, 2026

An original, tile-based touch console for a **1024 × 768**, **512 MiB RAM** virtual tablet. The target is a minimal Alpine Linux desktop in QEMU on a Windows PC, not a replacement firmware for your actual iPad 2 (A1396).

## What is inside?
- A native Python/Tk interface with large, mouse/touch-clickable tiles, fullscreen and windowed modes. No Electron, web framework, or bundled heavyweight browser.
- ChatGPT, YouTube, Edunation, OpenSooq and Google shortcuts. Guest-browser mode opens URLs in an installed Linux browser; optional PC-browser mode asks Windows to open them on its own display.
- PC monitoring: live CPU utilization, physical RAM use and system/home-drive use. The Windows companion uses native Windows APIs via Python ctypes; the Linux fallback reads /proc.
- Two offline arcade games: Courier (grid parcel collection) and Pulse (timed reaction game), with on-screen controls.
- Windows QEMU launcher with a sparse 8 GiB virtual disk, two virtual CPU cores, 512 MiB default memory, virtual VGA, USB tablet pointer and NAT. Uses software emulation for portability.
- Install script, code and automated tests.

## 1. Try the shell directly on Windows first
1. Extract the whole ZIP into a folder, e.g. C:\Slate.
2. Install a Windows Python 3 distribution with Tk/Tcl support (standard python.org installer): https://www.python.org/downloads/windows/
3. Double-click **Preview-Slate.cmd**. It starts the UI in a 1024 × 768 window, without a persistent console when Python's windowed launcher is available. F11 toggles fullscreen; Esc goes home. This path does not need QEMU.
4. **PC monitor works automatically.** The preview starts an internal companion on a free loopback port with a fresh session-only token. Closing Slate stops that companion. No config files or VM pairing steps are needed, and multiple previews can run independently.
5. Web tiles open in your default Windows browser. Settings shows the active local monitoring connection. Courier and Pulse work offline.

Optional preview commands, from the extracted project folder:

    .\Preview-Slate.cmd --fullscreen
    .\Preview-Slate.cmd --no-monitor

For console diagnostics, run `python host/preview.py`. If Python reports that tkinter is missing, install Python with Tcl/Tk support. The preview and VM launcher are separate entry points; `Launch-Slate.cmd` still starts QEMU.

## 2. Boot Alpine in QEMU on Windows
Prerequisites: QEMU for Windows (https://www.qemu.org/download/#windows), an official Alpine **Standard x86_64** ISO (https://alpinelinux.org/downloads/), Python 3 for the monitoring companion, enough free disk space, plus Internet access in the VM for packages. Alpine 3.22+ stable is the intended package family; package versions may change. Do not use an ARM ISO with this setup.

Open PowerShell in the extracted folder. The initial install command is:

    .\Launch-Slate.cmd -InstallIso "C:\Downloads\alpine-standard-x86_64.iso"

Replace the ISO path with its actual filename. If QEMU is not on PATH or in Program Files\qemu, pass:

    .\Launch-Slate.cmd -QemuDir "C:\Program Files\qemu" -InstallIso "C:\Downloads\alpine-standard-x86_64.iso"

The CMD wrapper runs the local PowerShell launcher with process-scoped execution policy bypass; it does not change the machine's permanent policy. You can inspect or manually run the PS1 instead if your policy permits.

After the Alpine ISO boots:
1. At the login prompt enter **root** (standard live ISO).
2. Run `setup-alpine`. Configure the keyboard, hostname, DHCP network, mirror, root password and an ordinary user named `slate` if asked. Choose no SSH server unless you knowingly want it.
3. **Install to virtual disk vda only**, using **sys** mode. vdb is the read-only source/pairing disk, not the system disk. Verify the names via `lsblk` or `fdisk -l` if uncertain. Never select a physical drive. The launcher does not attach any.
4. Once the installer has finished, enter `reboot`. QEMU is configured to exit on guest reboot. If it remains open, shut down normally and close it.
5. Launch again without the ISO:

       .\Launch-Slate.cmd

   Log in as root in the installed Alpine system. Mount the source disk and install:

       mkdir -p /mnt/slate-src
       mount -o ro /dev/vdb1 /mnt/slate-src
       ls /mnt/slate-src
       sh /mnt/slate-src/install.sh slate
       umount /mnt/slate-src

   The file listing should include install.sh, slate.py, games.py, bridge.py and bridge.json. If vdb1 is absent, inspect `fdisk -l`; depending on the QEMU virtual FAT layout you may need to mount /dev/vdb instead. If neither works, stop and check the disk rather than formatting anything.
   The installer enables Alpine's Xorg setup, installs Python/Tk, Openbox and fonts, creates the ordinary user if needed, copies the shell and pairing configuration, and writes its .xinitrc (saving an existing .xinitrc once). It does not enable auto-login.

6. Log out of root and log in as **slate**. Run:

       startx

   The X session attempts 1024 × 768, starts the minimal Openbox window manager, then opens Slate fullscreen. If Xorg cannot select the resolution, the UI scales to its viewport. QEMU mouse clicks simulate taps, not physical iPad multitouch. Exit via Settings → Exit session or use Alt+F4; shut down Alpine from the console using `poweroff` as root.

For later use, launch the CMD, log in as slate, and run startx. Only run **one instance** at a time; don't edit runtime/share or the virtual disk while QEMU is active.

### Launcher options
- `-NoMonitor` — omit the optional Python companion.
- `-AllowHostWeb` — additionally allow the five fixed PC browser shortcuts. In Slate settings select Windows PC browser. Disabled by default.
- `-MemoryMB 1024` — if a modern browser needs more RAM. This breaks the original 512 MiB target, naturally.
- `-Display gtk` or `-Display sdl` — force a graphical backend if the bundled QEMU distribution supports it; default lets QEMU choose.
- `-QemuDir "C:\Program Files\qemu"` — locate QEMU binaries.

## 3. Web apps
No web credentials or website content are bundled. Guest mode detects Firefox, Firefox ESR, NetSurf or Chromium on PATH. Install a browser separately from the Alpine repositories, e.g. as root:

    apk add firefox

Then return to the ordinary-user X session. Firefox may require substantially more RAM and storage, especially for modern websites; no promise is made that ChatGPT or YouTube will run at 512 MiB. Lightweight browsers may not implement enough JavaScript for those services. Video acceleration, audio, DRM and real website login/playback have not been validated. Edunation uses its public login URL; your school may use a different portal.

Alternatively run:

    .\Launch-Slate.cmd -AllowHostWeb

Select Windows PC browser in Settings. The selected website opens in your **Windows** browser, not inside the VM, which avoids consuming guest browser RAM. Use Alt+Tab in the guest to return from a guest browser. The browser-mode setting lasts for the current shell session.

## 4. PC companion / security
The launcher generates a persistent random 256-bit token in runtime/bridge.json, copies it onto the read-only virtual source disk, starts the companion and checks the authenticated /stats endpoint before opening the VM. Guest install copies it into /etc/slate/bridge.json with ordinary-user-only read permissions. QEMU user networking uses host alias 10.0.2.2 to reach loopback port 8765.

The companion binds only to 127.0.0.1. It has no file serving, command execution, remote shutdown or arbitrary URL support. Host browsing is opt-in and restricted to the five predefined app IDs. Token authentication is over local HTTP (not TLS); never expose it on a network. Keep runtime/bridge.json private. If you delete it, the launcher generates a new token; remount the source disk and reinstall the guest pairing configuration before monitoring works again. Don't commit runtime/ to Git.

The normal Windows preview handles monitoring automatically. For manual companion debugging, create a private JSON config with base http://127.0.0.1:8765 and a random token of at least 32 characters, then run in two consoles from the project folder:

    py -3 host/companion.py --config private-config.json
    py -3 guest/slate.py --windowed --config private-config.json

Close both processes when finished. Do not share the resulting token or config. On Windows the UI opens websites directly through the default browser; the VM's optional host-web bridge is separate.

## 5. Gaming and physical iPad limitations
Courier and Pulse are included and run without network access. Old commercial games, copyrighted ROMs, iOS firmware and Android images are not included. An ARM/iOS emulator is not implemented. A separate, licensed/free emulator setup and legally obtained game content would be a future project. The physical iPad 2 has an ARMv7 Apple A5 SoC, not the x86_64 virtual machine CPU. Its boot chain and device-specific drivers (touchscreen, GPU, storage, Wi-Fi, audio, power management and so on) would need a separate hardware port. **Do not attempt to flash this VM image to the iPad.** This release does not replace iOS or grant native iOS application compatibility.

The 512 MiB limit is a VM launch configuration, not an independently measured total memory footprint on A5 hardware.

## 6. Tests and known limitations
Run from this folder:

    python -m unittest discover -s tests -v

The included TEST-RESULTS.txt records 18 passing automated checks on Windows: game movement, boundaries, collisions, timers, HTTP bridge authentication, live Windows metrics, disabled/allowlisted browser requests (browser mocked), layout coordinate bounds, touch-style navigation, independent preview connections and native browser success/failure reporting.

This revision was tested on Windows with Python 3.15.3 and Tk 9.0. The Windows preview launcher was started successfully. A real Alpine boot, Windows QEMU launcher, guest IP networking, RAM performance and third-party site login remain **untested**. Browser launches are mocked in the automated tests. This is the editable prototype and install setup rather than a prebuilt VM disk or flashable image.

## Files
- guest/slate.py: UI, navigation, browser launcher and polling
- guest/games.py: offline game state logic
- guest/bridge.py: shared app registry and authenticated HTTP client
- guest/install.sh: Alpine installation
- host/companion.py: Windows metrics companion and optional browser bridge
- host/preview.py: Windows preview with automatic session-only local monitoring
- Launch-Slate.ps1 / Launch-Slate.cmd: Windows VM launcher
- Preview-Slate.cmd: Windows direct GUI preview
- tests/test_slate.py: automated tests
- TEST-RESULTS.txt: captured test run

Reference documentation:
- QEMU virtual FAT drives: https://www.qemu.org/docs/master/system/images.html#virtual-fat-disk-images
- Alpine xorg setup: https://github.com/alpinelinux/alpine-conf/blob/master/setup-xorg-base.in
- Alpine Python/Tk package: https://pkgs.alpinelinux.org/package/v3.22/community/x86_64/python3-tkinter
