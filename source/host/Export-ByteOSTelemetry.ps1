[CmdletBinding()]
param(
    [string]$OutputFile = 'byteos-telemetry.json',
    [string]$PresentMonCsv,
    [string]$Application
)

$output = [IO.Path]::GetFullPath($OutputFile)
$utf8 = [Text.UTF8Encoding]::new($false)
while ($true) {
    $reading = @{ timestamp = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() }
    try {
        $temperature = Get-CimInstance -Namespace 'root/LibreHardwareMonitor' -ClassName Sensor -Filter "SensorType='Temperature'" -ErrorAction Stop
        $cpu = $temperature | Where-Object { $_.Identifier -match '^/(amd|intel)cpu/' -and $_.Name -match 'Package|Tctl/Tdie' } | Measure-Object Value -Maximum
        if ($cpu.Count) { $reading.cpu_temp_c = $cpu.Maximum }
    } catch { }
    if ($PresentMonCsv -and $Application) {
        try {
            $capture = Get-Item -LiteralPath $PresentMonCsv -ErrorAction Stop
            if (([DateTime]::UtcNow - $capture.LastWriteTimeUtc).TotalSeconds -lt 10) {
                $header = Get-Content -LiteralPath $capture.FullName -TotalCount 1
                $tail = @(Get-Content -LiteralPath $capture.FullName -Tail 100 | Where-Object { $_ -ne $header })
                $frames = @(@($header) + $tail | ConvertFrom-Csv | Where-Object { $_.Application -eq $Application })
                $intervals = foreach ($frame in $frames) {
                    $millis = 0.0
                    if ([double]::TryParse($frame.MsBetweenPresents, [Globalization.NumberStyles]::Float,
                            [Globalization.CultureInfo]::InvariantCulture, [ref]$millis) -and $millis -gt 0) { $millis }
                }
                $avg = ($intervals | Measure-Object -Average).Average
                if ($avg -gt 0) { $reading.fps = [Math]::Round(1000 / $avg, 1) }
            }
        } catch { }
    }
    $pending = $output + '.pending'
    [IO.File]::WriteAllText($pending, ($reading | ConvertTo-Json -Compress), $utf8)
    if ([IO.File]::Exists($output)) { [IO.File]::Replace($pending, $output, $null) }
    else { [IO.File]::Move($pending, $output) }
    Start-Sleep -Seconds 5
}
