# Installation and troubleshooting

## Normal installation

Extract every file in the release ZIP into a writable folder, then double-click **Start-Slate.cmd**. There is no guest installation step. Keep at least a few gigabytes of host free space for the dynamic disk to grow. Windows x64 is required for the included runtime. macOS, Windows ARM, Windows 7, and Linux host launchers are not provided or tested.

Use the Slate Settings page to shut down the guest. After the QEMU window closes, the launcher stops the monitoring companion and releases the session lock. Changes inside the VM persist in `slate.qcow2`.

## The VM does not start

- Extract the entire ZIP before opening the launcher. Archive-viewer previews cannot run this VM.
- Keep the files together and use a folder your Windows user can write to. Avoid a running cloud-sync operation on the image.
- If the launcher says Slate is already running, close the existing VM first. A leftover `session.lock` file alone does not block startup; only an open lock does.
- Try **Start-Slate-Software.cmd** if hardware acceleration fails or stalls. This uses TCG without changing Windows features. It is slower.
- Inspect `runtime/qemu-error.log`. If an automatic WHPX attempt failed immediately, its original error is in `runtime/qemu-whpx-error.log`.
- This build's tested WHPX host reports a `Failed to set register 00002095` warning, but completed boot and functional tests. A warning alone is not evidence that startup failed.
- An organization may restrict scripts or downloaded executables. Follow its approved software process; this package does not change machine execution policy or bypass organizational policy. The wrapper applies execution-policy bypass only to its own PowerShell process.

## Blank screen or unexpected size

Allow time for boot, especially with software emulation. `runtime/boot.log` contains Alpine boot messages and a `SLATE_READY` record with the canvas size. A normal session uses 1024 × 768 pixels inside the guest; the Windows window border and any host scaling are additional. The virtual VGA device, Xorg mode, and Slate viewport are all configured for that size.

If no ready record appears, attach the boot log and `qemu-error.log` when reporting a problem. Xorg and session logs are stored inside the guest at `/var/log/Xorg.0.log` and `/var/log/slate-session.log`. A repeated failure to start the graphical session should be handled as a maintenance/rebuild issue, not by formatting a disk or reinstalling Alpine during ordinary use.

## PC monitor says disconnected

Monitoring requires the normal launcher and the included portable Python files. It is disabled by `-NoMonitor`. Check `runtime/companion-error.log`. The companion binds only to Windows loopback, uses a fresh token and free port, and is copied into the guest pairing file at every boot. Do not publish `runtime/bridge.json` or the contents of `runtime/share`.

The pairing disk is a read-only QEMU virtual FAT volume, not a host filesystem share. Do not edit its files while the VM is active. The launcher prepares them before QEMU starts. Internet access in the guest uses NAT and does not require an inbound port or router changes. Host VPNs or endpoint software may affect NAT access; test with the organization's approved configuration.

## Browser is slow, crashes, or a website fails

Close unused tabs and return to a single small page. Browser processes, media decoding, and complex JavaScript can exceed the practical 512 MiB budget even with compressed RAM and disk swap. Opening the browser is intentionally optional; Slate and both games remain available offline. The guest has no audio device or audio server configured.

Some services require account access, compatible codecs, DRM, a working school-specific URL, or resources beyond this VM. The five shortcuts are preserved, but authenticated workflows are not preconfigured. No credentials are included. Esc goes home when Slate has focus; Alt+Tab returns from Firefox to Slate.

An optional launcher setting can provide more RAM, at the cost of departing from the requested target. For example, a shortcut to `Start-Slate.cmd -MemoryMB 1024` gives the VM 1 GiB. The default remains 512 MiB.

## Input and power

The USB tablet provides absolute coordinates, so taps do not depend on relative mouse capture. It is a single pointer, not a multitouch digitizer. Use a physical keyboard for website text entry. Ctrl+Alt+G releases QEMU's captured input. F11 belongs to Slate when it has focus; Ctrl+Alt+F toggles QEMU fullscreen.

Use **Settings → Shut down**. Closing QEMU's window can behave like removing power. If that happens, the next boot may replay the ext4 journal or check the filesystem. Do not run disk repair against a mounted/running image. Keep a powered-off backup before maintenance.

## Optional launcher parameters

These are optional shortcuts or developer command-line settings, not steps required for ordinary use:

| Parameter | Effect |
|---|---|
| `-MemoryMB 512` | Default RAM; valid range 512–4096 MiB |
| `-Acceleration auto` | Prefer reported hardware virtualization; otherwise software |
| `-Acceleration tcg` | Always use portable software emulation |
| `-Acceleration whpx` | Request Windows Hypervisor Platform explicitly |
| `-FullScreen` | Start the QEMU display fullscreen |
| `-NoMonitor` | Start the guest without the Windows companion |
| `-AllowHostWeb` | Allow only the five registered Windows-browser shortcuts |

Developers can supply `-DiagnosticPort PORT` to expose QMP on Windows loopback for local VM testing. It is disabled by default and is not needed for normal use.

## Rebuilding from source (developers only)

`source/build/build_vm.py` creates a **new** 8 GiB QCOW2, boots the official Alpine virt ISO, mounts a read-only build-source disk, and runs `install-base.sh` and `configure.sh`. It uses 1 GiB during installation to keep the live installer and package operations out of the final 512 MiB budget. The runtime VM uses 512 MiB.

Build prerequisites are Python 3, the included QEMU command-line tools, the official Alpine 3.25.1 x86_64 virt ISO, and its extracted `boot/vmlinuz-virt` and `boot/initramfs-virt`. Verify the ISO SHA256 against Alpine's published value. Extract those two boot files with an ISO reader such as 7-Zip. The builder intentionally refuses to overwrite an existing output image.

Example from the release folder, after placing the ISO and extracted boot files in a developer `build-work` folder:

```powershell
python source/build/build_vm.py --qemu-dir runtime-qemu --iso build-work/alpine.iso --kernel build-work/boot/vmlinuz-virt --initrd build-work/boot/initramfs-virt --output build-work/new-slate.qcow2 --work build-work/install
```

The provisioning scripts only attach and format the dedicated virtual `/dev/vda`; the builder does not attach physical host drives. It checks that this virtual disk is 8 GiB. The companion/source drive is `/dev/vdb`, and must never be selected as an installation target.

The intermediate build image has a temporary root serial console for validation. It is **not a release image** until the sealing procedure has removed that console, synchronized final source, cleared test data, and completed clean shutdown. See `source/build/seal.sh` and VALIDATION.md. The prebuilt release image has already completed this process; do not run sealing steps during normal use.
