# Slate OS 0.3.0

Slate is an Alpine Linux touchscreen launcher for an x86-64 QEMU VM. It has a Windows 8-inspired Start screen, web shortcuts, Windows PC monitoring, and two offline games, Courier and Pulse.

## Run on Windows

1. Extract the Slate OS 0.3.0 VM bundle into a writable folder.
2. Double-click `Start-Slate.cmd`. The VM boots directly into Slate without a login.
3. Use **Settings → Shut down** to close the guest cleanly.

The bundle includes portable QEMU and Python. The VM defaults to 512 MiB RAM, two virtual CPUs, a 1024 × 768 display, and an 8 GiB dynamically allocated QCOW2 disk.

## Copy files from Windows

1. Run `Start-File-Drop.cmd` and drag individual files onto the green drop area.
2. In Slate, tap **Files**, refresh the inbox, and tap a filename to download it through Firefox.
3. Close File Drop after the downloads finish. Downloaded copies stay in the guest.

The inbox uses Windows loopback through QEMU. The drop window shares only files you select while it is open.

## What was tested

The updated disk booted through the Windows launcher with the default hardware settings. All 18 existing tests passed. Firefox downloaded a sample file from Windows using the Files tile, and `qemu-img check` reported no errors. Heavy websites can be slow at 512 MiB. Audio is not configured.

## Physical iPad 2

A hardware port is pending. The x86-64 QEMU image cannot boot on the iPad 2's Apple A5 chip. For a tablet still running iOS, USB File Sharing can transfer files into a compatible installed app if Windows recognizes the device. [Apple's USB File Sharing guide](https://support.apple.com/en-gb/120403)

This handoff describes the release. The VM disk, runtime binaries, and local inbox credentials are not included in this document.
