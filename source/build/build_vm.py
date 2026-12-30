"""Build a new Slate QCOW2 from Alpine's official virt ISO using QEMU/TCG.

Requires Python 3 on the build host. Never attaches physical host disks.
The --output file must not already exist. Build console access is temporary;
seal the image using the release procedure before distributing it.
"""
import argparse
import json
from pathlib import Path
import shutil
import socket
import subprocess
import time
import re


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


class VM:
    def __init__(self, qemu, disk, work, extra=(), memory=512, share=None, acceleration='tcg'):
        self.work = Path(work).resolve()
        self.work.mkdir(parents=True, exist_ok=True)
        self.serial_port, self.qmp_port = free_port(), free_port()
        self.started = time.perf_counter()
        accel='whpx,kernel-irqchip=off' if acceleration=='whpx' else 'tcg,thread=multi'
        cpu='host' if acceleration=='whpx' else 'max'
        args = [str(qemu), '-machine', 'pc', '-accel', accel,
                '-cpu', cpu, '-smp', '2', '-m', str(memory),
                '-drive', f'file={Path(disk).resolve().as_posix()},format=qcow2,if=virtio,discard=unmap',
                '-vga', 'none', '-device', 'VGA,xres=1024,yres=768', '-usb', '-device', 'usb-tablet',
                '-nic', 'user,model=virtio-net-pci', '-display', 'none',
                '-serial', f'tcp:127.0.0.1:{self.serial_port},server=on,wait=off',
                '-qmp', f'tcp:127.0.0.1:{self.qmp_port},server=on,wait=off']
        if share:
            args += ['-drive', f'file=fat:{Path(share).resolve().as_posix()},format=raw,if=virtio,readonly=on']
        args += list(extra)
        self.errors = (self.work / 'qemu-errors.log').open('w')
        self.log = (self.work / 'serial.log').open('w', encoding='utf-8')
        self.process = subprocess.Popen(args, stdout=self.errors, stderr=self.errors,
                                        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        (self.work / 'state.json').write_text(json.dumps({'pid': self.process.pid,
             'serial_port': self.serial_port, 'qmp_port': self.qmp_port}), encoding='utf-8')
        self.serial = self.connect(self.serial_port)
        self.serial.settimeout(.5)
        self.buffer = ''

    def connect(self, port):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                return socket.create_connection(('127.0.0.1', port), timeout=2)
            except OSError:
                if self.process.poll() is not None:
                    raise RuntimeError((self.work / 'qemu-errors.log').read_text())
                time.sleep(.1)
        raise TimeoutError('QEMU did not open its local management socket')

    def read(self):
        try:
            data = self.serial.recv(65536)
        except (socket.timeout, ConnectionResetError, ConnectionAbortedError):
            return ''
        decoded = data.decode(errors='replace')
        self.log.write(decoded)
        self.log.flush()
        self.buffer += decoded
        return decoded

    def until(self, marker, timeout=180):
        deadline = time.monotonic() + timeout
        while marker not in self.buffer:
            if time.monotonic() >= deadline:
                raise TimeoutError(f'No {marker!r}; see {self.work / "serial.log"}')
            self.read()
            if self.process.poll() is not None:
                raise RuntimeError(f'QEMU exited before {marker!r}')
        result, self.buffer = self.buffer.split(marker, 1)
        return result

    def send(self, command):
        self.serial.sendall((command + '\n').encode())

    def close(self):
        self.serial.close()
        self.log.close()
        self.errors.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qemu-dir', type=Path, required=True)
    parser.add_argument('--iso', type=Path, required=True)
    parser.add_argument('--kernel', type=Path, required=True)
    parser.add_argument('--initrd', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--acceleration', choices=('tcg','whpx'), default='tcg')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output already exists. Choose a new image filename.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.work.mkdir(parents=True, exist_ok=True)
    source = Path(__file__).resolve().parents[1]
    share = args.work / 'share'
    shutil.copytree(source, share / 'source', ignore=shutil.ignore_patterns('__pycache__', 'runtime'), dirs_exist_ok=True)
    # Avoid CRLF inside shell scripts when the source was edited on Windows.
    for file in (share / 'source' / 'build').rglob('*'):
        if file.is_file():
            file.write_bytes(file.read_bytes().replace(b'\r\n', b'\n'))
    subprocess.run([str(args.qemu_dir / 'qemu-img.exe'), 'create', '-f', 'qcow2', str(args.output), '8G'], check=True)
    extra = ['-no-reboot', '-cdrom', str(args.iso.resolve()),
             '-kernel', str(args.kernel.resolve()), '-initrd', str(args.initrd.resolve()),
             '-append', 'console=ttyS0,115200 modules=loop,squashfs,sd-mod,usb-storage nomodeset']
    vm = VM(args.qemu_dir / 'qemu-system-x86_64.exe', args.output, args.work,
            extra=extra, memory=1024, share=share, acceleration=args.acceleration)
    try:
        vm.until('login:', timeout=180)
        vm.send('root')
        vm.until('#', timeout=30)
        vm.send("mkdir -p /media/slate-build; mount -t vfat -o ro /dev/vdb1 /media/slate-build && sh /media/slate-build/source/build/install-base.sh; echo SLATE_INSTALL_EXIT_$?")
        while vm.process.poll() is None:
            text = vm.read()
            if text:
                print(text, end='', flush=True)
            if re.search(r'[\r\n]SLATE_INSTALL_EXIT_\d+', vm.buffer) and 'SLATE_BUILD_COMPLETE' not in vm.buffer:
                raise RuntimeError('Provisioning failed; inspect serial.log')
        if 'SLATE_BUILD_COMPLETE' not in vm.buffer:
            raise RuntimeError('No successful installation marker')
        print('\nInstalled. Boot-test and seal before release.', flush=True)
    finally:
        vm.close()


if __name__ == '__main__':
    main()
