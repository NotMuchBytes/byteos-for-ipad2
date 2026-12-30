# ByteOS for iPad 2

ByteOS 0.4.0 is an Alpine Linux tablet-interface prototype for QEMU on Windows. The guest uses 512 MiB RAM, two virtual CPUs, a 1024 × 768 display and an 8 GiB dynamic QCOW2 disk. A native Apple A5 port remains future work.

## Run

Download the ByteOS v0.4.0 Windows VM ZIP from [GitHub Releases](https://github.com/NotMuchBytes/byteos-for-ipad2/releases), extract everything, and double-click **Start-ByteOS.cmd**. The guest boots directly into ByteOS. Use **Quick settings → Shut down** before moving the disk. **Start-ByteOS-Software.cmd** forces software emulation.

- The teal Start screen has vivid tiles, official website favicons, original system icons, a clock, and touch press feedback. The color, grouping and flat icon treatment draw on Microsoft's documentation. [The Windows 8 Start screen](https://news.microsoft.com/download/presskits/windows/docs/Win8PG.pdf#page=9) · [Microsoft's tile design guidance](https://learn.microsoft.com/en-us/windows/win32/shell/desktop-app-tiles-on-the-start-screen)
- **Home**, **Apps**, and **Keyboard** stay in the system bar. The keyboard detects editable focus in apps that expose AT-SPI, including Firefox. The manual Keyboard button remains available for other apps.
- **Quick settings** has guest volume, mute, network status and power. Brightness uses output gamma and is available only when the display backend supports it.
- **Files** can open, copy, move, rename and send items to Trash. **PC inbox** preserves Windows File Drop. See [file transfer](FILE-DROP.md).
- **PC monitor** shows Windows CPU, RAM, storage and supported GPU readings. Media shortcuts, macros and Remote Desktop are opt-in. See [Windows companion](HOST-COMPANION.md).

Windows QEMU sends virtual Intel HD Audio to DirectSound. PulseAudio starts on demand for Firefox and the guest mixer. At 512 MiB, heavy pages, several tabs, and video may use swap. Lower-resolution video is more practical without guest hardware video decoding. See [validation](VALIDATION.md).

The reusable guest and host source is in [source/](source/) and [file-drop/](file-drop/). See [native iPad requirements](IPAD-PORT.md), [changelog](source/CHANGELOG.md), and [third-party notices](THIRD-PARTY.md).
