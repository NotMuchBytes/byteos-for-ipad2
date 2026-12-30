# Windows companion

The authenticated monitor is on by default and binds to Windows loopback. Use **-NoMonitor** to disable it.

Windows APIs provide CPU, RAM and storage values. If NVIDIA's utility is available, it supplies the first NVIDIA GPU's usage, temperature and VRAM. Windows GPU performance counters can supply peak engine utilization and aggregate dedicated VRAM usage as a fallback. Unsupported values show as unavailable.

## Media and macros

Use **-AllowHostControls**, then open **PC monitor → Host controls**. The built-in media controls send Windows media keys. Windows routes them to the active media session.

Copy **byteos-host.example.json** to **byteos-host.json** to add macros. Each macro has a short label and up to six predefined media or web actions. The Windows browser steps also require **-AllowHostWeb**. The guest sends an action ID. Windows looks up the steps. Arbitrary URLs, commands and key sequences are excluded.

## CPU temperature and FPS

Point the `telemetry_file` setting in **byteos-host.json** to a local sensor export. The file is read on demand. It must contain a Unix timestamp in seconds and may supply `cpu_temp_c`, `gpu_temp_c`, `gpu_percent`, `vram_used_mib`, `vram_total_mib`, and `fps`. Measurements older than 20 seconds are ignored. Use a sensor tool and a frame sampler supported by your hardware and game. A live sensor and frame sampler are not installed by ByteOS.

The optional exporter reads CPU package temperatures from LibreHardwareMonitor's WMI provider and active FPS from a compatible PresentMon CSV. Run it only when needed. For example, run `powershell -File source/host/Export-ByteOSTelemetry.ps1 -PresentMonCsv game.csv -Application Game.exe` and configure the resulting **byteos-telemetry.json** path.

## Remote Desktop

Windows Remote Desktop must already be available and configured with Network Level Authentication. The Windows companion does not start an RDP listener. If **-RdpFingerprint** receives the verified SHA-256 fingerprint of the Windows RDP certificate as 64 hex digits, **Quick settings → Remote Desktop** opens FreeRDP on demand to the QEMU host. The client requires NLA, pins the certificate and disables clipboard forwarding. Enter credentials directly in the client. No router forwarding is required for a VM on the same host. [Microsoft Remote Desktop requirements](https://learn.microsoft.com/en-us/windows-server/remote/remote-desktop-services/remotepc/remote-desktop-allow-access)
