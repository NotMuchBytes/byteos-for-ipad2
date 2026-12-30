# Portable ByteOS VM launcher.
[CmdletBinding()]
param(
    [ValidateRange(512,4096)][int]$MemoryMB = 512,
    [switch]$NoMonitor,
    [switch]$AllowHostWeb,
    [switch]$AllowHostControls,
    [switch]$NoAudio,
    [ValidatePattern('^$|^[a-fA-F0-9]{64}$')][string]$RdpFingerprint = '',
    [switch]$FullScreen,
    [ValidateSet('auto','tcg','whpx')][string]$Acceleration = 'auto',
    [ValidateRange(0,65535)][int]$DiagnosticPort = 0
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$companion = $null
$sessionLock = $null
try {
    foreach ($required in @('byteos.qcow2','runtime-qemu\qemu-system-x86_64w.exe','runtime-python\python.exe')) {
        if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
            throw "Missing $required. Extract the complete ByteOS archive before launching."
        }
    }
    if ($NoMonitor -and ($AllowHostWeb -or $AllowHostControls)) { throw 'Host actions require monitoring.' }
    New-Item -ItemType Directory -Force 'runtime\share' | Out-Null
    try {
        $sessionLock = [System.IO.File]::Open((Join-Path $PSScriptRoot 'runtime\session.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    } catch { throw 'ByteOS is already running from this folder. Close that VM before starting another.' }
    $listener = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback,0)
    $listener.Start()
    $port = $listener.LocalEndpoint.Port
    $listener.Stop()
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $bytes = New-Object byte[] 32
    $rng.GetBytes($bytes)
    $rng.Dispose()
    $token = [BitConverter]::ToString($bytes).Replace('-','').ToLowerInvariant()
    if ($NoMonitor) { $token = '' }
    New-Item -ItemType Directory -Force 'file-drop\runtime' | Out-Null
    $dropKeyPath = 'file-drop\runtime\inbox.key'
    if (-not (Test-Path -LiteralPath $dropKeyPath -PathType Leaf)) {
        $dropRng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        try {
            $dropBytes = New-Object byte[] 16
            $dropRng.GetBytes($dropBytes)
        } finally { $dropRng.Dispose() }
        $newKey = [BitConverter]::ToString($dropBytes).Replace('-','').ToLowerInvariant()
        $newKey | Set-Content -LiteralPath $dropKeyPath -Encoding ASCII -NoNewline
    }
    $dropKey = (Get-Content -LiteralPath $dropKeyPath -Raw).Trim()
    if ($dropKey -cnotmatch '\A[0-9a-f]{32}\z') { throw 'Invalid File Drop key. See FILE-DROP.md.' }
    $filesUrl = "http://10.0.2.2:8767/$dropKey/"
    @{ base = "http://10.0.2.2:$port"; token = $token; files_url = $filesUrl; rdp_fingerprint = $RdpFingerprint } | ConvertTo-Json | Set-Content -Encoding ASCII 'runtime\bridge.json'
    Copy-Item -LiteralPath 'runtime\bridge.json' -Destination 'runtime\share\bridge.json' -Force
    if (-not $NoMonitor) {
        $agentArgs = @('source/host/companion.py','--config','runtime/bridge.json','--port',"$port",'--options','byteos-host.json')
        if ($AllowHostWeb) { $agentArgs += '--allow-open' }
        if ($AllowHostControls) { $agentArgs += '--allow-controls' }
        $companion = Start-Process -FilePath (Join-Path $PSScriptRoot 'runtime-python\python.exe') -ArgumentList $agentArgs -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput 'runtime\companion.log' -RedirectStandardError 'runtime\companion-error.log'
        $ready = $false
        for ($i=0; $i -lt 25; $i++) {
            if ($companion.HasExited) { break }
            try {
                $null = Invoke-RestMethod -Uri "http://127.0.0.1:$port/stats" -Headers @{Authorization="Bearer $token"} -TimeoutSec 2
                $ready = $true
                break
            } catch { Start-Sleep -Milliseconds 200 }
        }
        if (-not $ready) { throw 'PC monitoring could not start. See runtime\companion-error.log, or launch with -NoMonitor.' }
    }
    $qemu = Join-Path $PSScriptRoot 'runtime-qemu\qemu-system-x86_64w.exe'
    $attempts = @($Acceleration)
    if ($Acceleration -eq 'auto') {
        $attempts = @('tcg')
        try {
            if ((Get-CimInstance Win32_ComputerSystem).HypervisorPresent) { $attempts = @('whpx','tcg') }
        } catch { }
    }
    foreach ($chosen in $attempts) {
      $cpu = 'max'
      $accel = 'tcg,thread=multi'
      if ($chosen -eq 'whpx') { $cpu = 'host'; $accel = 'whpx,kernel-irqchip=off' }
      $qargs = @('-name','ByteOS','-L','runtime-qemu/share','-machine','pc',
        '-accel',$accel,'-cpu',$cpu,'-smp','2','-m',"$MemoryMB",
        '-drive','file=byteos.qcow2,format=qcow2,if=virtio,discard=unmap',
        '-drive','file=fat:runtime/share,format=raw,if=virtio,readonly=on',
        '-vga','none','-device','VGA,xres=1024,yres=768','-usb','-device','usb-tablet',
        '-nic','user,model=virtio-net-pci','-display','sdl',
        '-serial','file:runtime/boot.log','-boot','c')
      if ($FullScreen) { $qargs += '-full-screen' }
      if (-not $NoAudio) { $qargs += @('-audiodev','dsound,id=byteos-audio','-device','intel-hda','-device','hda-output,audiodev=byteos-audio') }
      if ($DiagnosticPort) { $qargs += @('-qmp',"tcp:127.0.0.1:$DiagnosticPort,server=on,wait=off") }
      @{ acceleration = $chosen; memory_mb = $MemoryMB; vcpus = 2 } | ConvertTo-Json | Set-Content -Encoding ASCII 'runtime\launch.json'
      $launchWatch = [System.Diagnostics.Stopwatch]::StartNew()
      # Windowed QEMU returns immediately to PowerShell unless explicitly awaited.
      $qemuProcess = Start-Process -FilePath $qemu -ArgumentList $qargs -WorkingDirectory $PSScriptRoot -PassThru -RedirectStandardError 'runtime\qemu-error.log'
      $qemuProcess.WaitForExit()
      if ($qemuProcess.ExitCode -eq 0) { break }
      if ($Acceleration -eq 'auto' -and $chosen -eq 'whpx' -and $launchWatch.Elapsed.TotalSeconds -lt 15) {
          Copy-Item -LiteralPath 'runtime\qemu-error.log' -Destination 'runtime\qemu-whpx-error.log' -Force
          continue
      }
      throw "QEMU exited with code $($qemuProcess.ExitCode). See runtime\qemu-error.log."
    }
} catch {
    Add-Type -AssemblyName System.Windows.Forms
    [void][System.Windows.Forms.MessageBox]::Show($_.Exception.Message,'ByteOS could not start','OK','Error')
    exit 1
} finally {
    if ($companion -and -not $companion.HasExited) {
        Stop-Process -Id $companion.Id -ErrorAction SilentlyContinue
    }
    if ($sessionLock) { $sessionLock.Dispose() }
}
