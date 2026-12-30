# ByteOS 0.4.0 validation

- Booted the updated x86-64 Alpine disk with two vCPUs and 512 MiB RAM. Slate's successor session reported a 1024 × 768 canvas. QEMU disk integrity check found no errors.
- Booted through the native Windows launcher in about 15 seconds on this Windows WHPX host. The final QEMU guest used about 104 MiB available-adjusted RAM with zero swap at idle. This is Linux guest memory, not the host emulator working set.
- Checked the teal Start screen, first-party site icons, original system icons, navigation bar, file manager and Quick settings in the guest. The app switcher listed Firefox, Files and Start.
- Focused a web form field in Firefox and verified that the system keyboard appeared and entered a character. Automatic behavior in applications without AT-SPI was not tested.
- Firefox played a local HTML5 audio test tone through PulseAudio and the emulated Intel HDA device. QEMU captured a non-silent PCM stream, and the quick settings changed volume and mute during playback. Audible output on other Windows hardware, sustained YouTube playback, DRM and hardware decoding remain unverified.
- All 21 automated tests passed on Windows, including the existing checks and new host-control checks. Real driver telemetry is hardware-dependent. End-to-end Windows Remote Desktop authentication and physical iPad 2 support were not tested.
