# Troubleshooting ByteOS

- **VM fails to start:** Extract the whole archive to a writable Windows folder. Try **Start-ByteOS-Software.cmd** if WHPX acceleration fails, or `Start-ByteOS.cmd -NoAudio` if the Windows audio device fails. See **runtime/qemu-error.log** and **runtime/boot.log**.
- **No sound:** Use Quick settings to unmute or raise guest volume. Check the Windows output device and volume mixer. Start playback manually in Firefox. At 512 MiB, choose lower video quality and keep other tabs closed. The launcher supports `-MemoryMB 1024` if more RAM is acceptable.
- **Keyboard does not pop up:** Tap **Keyboard** in the bottom bar. Automatic activation depends on AT-SPI focus events. Click the field again if it was already focused while the keyboard was hidden.
- **Inbox unavailable:** Open Windows **Start-File-Drop.cmd** from the same extracted folder before using **Files → PC inbox**. Only one drop window can listen on port 8767. Files already downloaded are under **Files → Downloads**.
- **PC monitor or actions unavailable:** Check **runtime/companion-error.log**. Enable host controls with `-AllowHostControls`. See [Windows companion](HOST-COMPANION.md) for the sensor and macro settings.
- **Move or back up the disk:** Shut down ByteOS before copying **byteos.qcow2**. The guest uses a dynamically allocated disk and requires room to grow.

## Build notes

The release was prepared by installing additional Alpine packages and applying **source/build/upgrade-v04.sh** in an offline chroot of a fresh copy of the v0.3.0 disk. The package list and session scripts are in **source/build/configure.sh**. The **start** scripts use the included portable Windows QEMU and Python runtimes. To rebuild File Drop from source, compile **file-drop/FileDrop.cs** as a Windows GUI executable with the .NET Framework C# compiler and a reference to **System.Web.Extensions.dll**.
