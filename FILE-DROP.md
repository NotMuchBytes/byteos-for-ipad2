# Send files to ByteOS

1. Start ByteOS with **Start-ByteOS.cmd**. Double-click **Start-File-Drop.cmd** on Windows.
2. Drag individual files from Explorer onto **Drop files here**. The **Choose files** button also works.
3. In ByteOS, tap **Files → PC inbox**, refresh the inbox, and tap a filename. The saved copy appears in **Files → Downloads**.

The drop window shares the files you select until you close it. The copies you downloaded stay in the VM. Close File Drop when you finish. Use one File Drop window at a time because it uses port 8767. To switch from a standalone drop window to the one bundled with this VM, close the standalone window first.

For an older ByteOS image, open Firefox and enter the address shown in the Windows File Drop window. You can bookmark it. If you delete or move `file-drop/runtime/inbox.key`, start ByteOS and File Drop again so the tile and inbox use the same address.

File Drop uses QEMU's connection to the Windows loopback interface. The inbox address is private to your installation. Keep it private and close File Drop before sharing your screen. [QEMU network documentation](https://www.qemu.org/docs/master/system/devices/net.html)

## Physical iPad 2

The iPad 2 uses Apple's A5 chip, while this ByteOS image targets x86-64 QEMU. Running ByteOS on the tablet would require a separate hardware port. [Apple iPad 2 specifications](https://support.apple.com/en-us/111990)

For files on the iPad today, connect it with a 30-pin USB data cable. If Windows recognizes it in Apple Devices or the applicable iTunes version, open **Files** or **File Sharing**, choose an installed app that supports the file type, and drag the file into that app's list. Then open the file from that app on the iPad. This route depends on your Windows software recognizing the iPad and the iPad having a compatible app. It has not been tested on your hardware. [Apple Devices file sharing](https://support.apple.com/guide/devices-windows/transfer-files-between-your-devices-mchl4bd77d3a/windows) · [Apple's iTunes file sharing guide](https://support.apple.com/en-hk/guide/itunes/itns32636/windows)
