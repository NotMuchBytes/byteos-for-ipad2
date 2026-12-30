# Native iPad 2 requirements

The physical iPad 2 uses an ARMv7 Apple A5. The included x86-64 image boots a QEMU PC. No native boot or flashing was attempted.

An ARMv7 development build needs a supported userspace and bootable test target. Keep the reusable Python/Tk UI, local file operations and HTTP protocol separate from PC image provisioning. Validate browser availability and current TLS and JavaScript support on the target architecture.

Physical iPad support additionally needs an authorized boot path, a kernel and hardware description for the exact model, and display, touchscreen, storage, Wi-Fi, audio and power support. Verify boot, recovery and responsiveness on the device before making compatibility claims. Do not write the QCOW2 to the tablet. [Apple iPad 2 specifications](https://support.apple.com/en-us/111990)

For stock iOS, use USB File Sharing if Windows detects the device and a compatible installed app supports it. [Apple File Sharing](https://support.apple.com/en-gb/120403)
