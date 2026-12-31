# Changes

## Unreleased — Browser warm-up

- Start preloads one blank guest Firefox window in the background. Web tiles reuse that session, and launching a game closes ByteOS's own Firefox session to free memory.
- Browser warm-up is limited to the Alpine VM guest. Windows desktop preview and optional Windows browser links keep their existing behavior.

## 0.4.0 — ByteOS tablet controls

- Teal Start screen, vivid tiles, first-party site logos, original system icons and short press feedback.
- Home, app switching, on-screen keyboard, network status, brightness where supported, audio and power controls.
- Windows DirectSound output and on-demand guest PulseAudio.
- File manager with copy, move, rename and Trash, plus the existing PC inbox.
- Expanded Windows monitoring, opt-in media and macros, and a certificate-pinned FreeRDP client.

## 0.3.0 — ByteOS Start and File Drop

- Added an original Start screen with flat tiles, a live date tile, keyboard navigation and direct game shortcuts.
- Added a Files tile and a portable Windows file drop window. The guest browser saves selected files through a local inbox.

## 0.2.0 — Preinstalled Alpine virtual machine

- Added reproducible Alpine provisioning, automatic ordinary-user graphical startup, fixed 1024 × 768 VGA mode, compressed RAM swap and guest power controls.
- Installed Firefox ESR with an explicitly selected ByteOS profile and conservative memory preferences.
- Added a portable Windows VM launcher, bundled QEMU/Python runtime, automatic PC pairing and instance locking.
- Corrected font sizing to use layout pixels and reduced idle polling frequency.
- Added cold-boot, resource, browser, game, networking and disk-integrity validation for the prebuilt image.

## 0.1.1 — 2026-12-29

- Windows preview now starts local PC monitoring automatically, using an available loopback port and a fresh token for each session.
- Web tiles open in the default Windows browser without VM pairing or browser-path detection.
- The preview launcher uses windowed Python when available and accepts `--fullscreen` and `--no-monitor`.
- Settings and monitoring help reflect the Windows preview environment.
- Failed HTTP responses close promptly; native browser errors are reported in the interface.
- Added regression coverage for independent preview sessions and browser success/failure handling. All 18 tests pass on Windows.
