# Slate 0.3.0 validation

- Booted the updated QCOW2 through its Windows launcher in QEMU with WHPX. QMP confirmed 512 MiB and two virtual CPUs. Slate reported a mapped 1024 × 768 canvas.
- Captured the Start screen from the guest. Its web apps, PC monitor, Settings, Arcade, Files, direct game tiles and clock fit in one touch-friendly view. Keyboard navigation and error handling were smoke tested in a separate Tk preview.
- Ran the existing 18 automated tests on Windows against the updated source. All passed.
- Started the Windows File Drop window with a sample file and verified the local server returned matching bytes. Opened the Windows inbox with the Files tile inside the updated guest, then tapped the sample and verified Firefox reported a completed download.
- Verified that requests without the inbox address or with an unknown file ID or path returned HTTP 404. The QEMU test did not use any of the user's files.
- Verified the updated release disk with `qemu-img check`. The output disk is standalone and retains its 8 GiB virtual capacity.

The File Drop and guest download path was tested using a sample selected at launch. The original Slate VM session was left running. Native physical iPad 2 use and recognition by Apple Devices or iTunes were not tested.
