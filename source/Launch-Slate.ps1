# Windows PowerShell 5.1+; launch after extracting ZIP.
[CmdletBinding()]
param(
    [string]$InstallIso,
    [string]$QemuDir,
    [ValidateRange(512,4096)][int]$MemoryMB = 512,
    [switch]$NoMonitor,
    [switch]$AllowHostWeb,
    [ValidateSet('default','gtk','sdl')][string]$Display = 'default'
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
function Find-Qemu([string]$Name) {
    if ($QemuDir) {
        $candidate = Join-Path $QemuDir $Name
        if (Test-Path -LiteralPath $candidate -PathType Leaf) { return (Resolve-Path -LiteralPath $candidate).Path }
    }
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $candidate = Join-Path "$env:ProgramFiles\qemu" $Name
    if (Test-Path -LiteralPath $candidate -PathType Leaf) { return $candidate }
    throw "Can't find $Name. Install QEMU for Windows or specify -QemuDir."
}
$qemu = Find-Qemu 'qemu-system-x86_64.exe'
$qimg = Find-Qemu 'qemu-img.exe'
$iso = $null
if ($InstallIso) { $iso = (Resolve-Path -LiteralPath $InstallIso).Path }
if ((-not (Test-Path 'runtime\slate.qcow2')) -and (-not $iso)) {
    throw 'First run requires -InstallIso with an Alpine Standard x86_64 ISO. Read README.md.'
}
if ($NoMonitor -and $AllowHostWeb) { throw '-AllowHostWeb requires the companion.' }
New-Item -ItemType Directory -Force 'runtime\share' | Out-Null
if (-not (Test-Path 'runtime\bridge.json')) {
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $bytes = New-Object byte[] 32
    $rng.GetBytes($bytes); $rng.Dispose()
    $token = [BitConverter]::ToString($bytes).Replace('-','').ToLowerInvariant()
    @{ base = 'http://10.0.2.2:8765'; token = $token } | ConvertTo-Json | Set-Content -Encoding ASCII 'runtime\bridge.json'
}
Copy-Item 'guest\slate.py','guest\games.py','guest\bridge.py','guest\tile_icons.py','guest\install.sh' -Destination 'runtime\share' -Force
Copy-Item 'guest\site-icons' -Destination 'runtime\share' -Recurse -Force
Copy-Item 'runtime\bridge.json' 'runtime\share\bridge.json' -Force
if (-not (Test-Path 'runtime\slate.qcow2')) {
    & $qimg create -f qcow2 'runtime/slate.qcow2' 8G
    if ($LASTEXITCODE -ne 0) { throw 'Could not create virtual disk.' }
}
$companion = $null
try {
    if (-not $NoMonitor) {
        $py = Get-Command py.exe -ErrorAction SilentlyContinue
        if ($py) {
            $pythonExe = (& $py.Source -3 -c 'import sys; print(sys.executable)' | Select-Object -Last 1)
            if ($LASTEXITCODE -ne 0) { throw 'Python launcher found, but Python 3 could not start.' }
        } else {
            $py = Get-Command python.exe -ErrorAction SilentlyContinue
            if (-not $py) { throw 'Python 3 is required for PC monitoring. Install it or use -NoMonitor.' }
            $pythonExe = $py.Source
        }
        $agentArgs = @('host/companion.py','--config','runtime/bridge.json')
        if ($AllowHostWeb) { $agentArgs += '--allow-open' }
        $companion = Start-Process -FilePath $pythonExe -ArgumentList $agentArgs -WorkingDirectory $PSScriptRoot -PassThru -NoNewWindow
        $pair = Get-Content -Raw 'runtime\bridge.json' | ConvertFrom-Json
        $ready = $false
        for ($i=0; $i -lt 20; $i++) {
            if ($companion.HasExited) { break }
            try {
                $null = Invoke-RestMethod -Uri 'http://127.0.0.1:8765/stats' -Headers @{Authorization="Bearer $($pair.token)"} -TimeoutSec 2
                $ready = $true; break
            } catch { Start-Sleep -Milliseconds 250 }
        }
        if (-not $ready) { throw 'PC companion failed its startup check. Check Python and whether port 8765 is occupied.' }
    }
    $qargs = @('-machine','pc','-accel','tcg','-cpu','max','-smp','2','-m',"$MemoryMB",
       '-drive','file=runtime/slate.qcow2,format=qcow2,if=virtio',
       '-drive','file=fat:runtime/share,format=raw,if=virtio',
       '-vga','std','-usb','-device','usb-tablet',
       '-nic','user,model=virtio-net-pci','-no-reboot')
    if ($Display -ne 'default') { $qargs += @('-display',$Display) }
    if ($iso) { $qargs += @('-cdrom',$iso,'-boot','once=d') }
    else { $qargs += @('-boot','c') }
    Write-Host "Launching Slate VM with $MemoryMB MB RAM. Shut down the guest before closing QEMU."
    & $qemu @qargs
    if ($LASTEXITCODE -ne 0) { throw "QEMU exited with code $LASTEXITCODE." }
} finally {
    if ($companion -and -not $companion.HasExited) {
        # Stop the companion and any children that remain.
        & taskkill.exe /PID $companion.Id /T /F 2>$null | Out-Null
    }
}
