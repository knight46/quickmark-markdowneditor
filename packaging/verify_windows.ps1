param(
    [Parameter(Mandatory = $true)] [string] $Archive,
    [Parameter(Mandatory = $true)] [string] $OutputFolder
)

$ErrorActionPreference = 'Stop'
$Archive = (Resolve-Path -LiteralPath $Archive).Path
$expected = ((Get-Content -LiteralPath "$Archive.sha256" -Raw).Trim() -split '\s+')[0]
if ((Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash -ne $expected) {
    throw 'The ZIP checksum does not match.'
}

$work = New-Item -ItemType Directory -Path $OutputFolder
Expand-Archive -LiteralPath $Archive -DestinationPath $work.FullName
$exe = Join-Path $work.FullName 'Quickmark\Quickmark.exe'
$formula = @'
$$
\frac{1}{2} + \sqrt{x}
$$
'@
$diagram = @'
```mermaid
flowchart LR
    A[打开] --> B[导出]
```
'@
$samples = @{
    'formula' = $formula
    'mermaid' = $diagram
    '验证 notes' = "# Quickmark portable smoke test`n`n中文 PDF 验证。`n`n$formula`n`n$diagram"
}

# Only the extracted application and the Windows system directories are available to the process.
$previousPath = $env:Path
$previousPlatform = $env:QT_QPA_PLATFORM
try {
    $env:Path = "$env:SystemRoot\System32;$env:SystemRoot"
    # Qt's offscreen backend can draw placeholder boxes instead of system fonts.
    # The PDF command creates no windows, so use the same backend as the editor.
    $env:QT_QPA_PLATFORM = 'windows'
    foreach ($sample in $samples.GetEnumerator()) {
        $markdown = Join-Path $work.FullName "$($sample.Key).md"
        $pdf = Join-Path $work.FullName "$($sample.Key).pdf"
        $sample.Value | Set-Content -LiteralPath $markdown -Encoding utf8
        $process = Start-Process -FilePath $exe -ArgumentList @('--export-pdf', "`"$pdf`"", "`"$markdown`"") `
            -WorkingDirectory $work.FullName -WindowStyle Hidden -PassThru
        if (-not $process.WaitForExit(60000)) {
            $process.Kill()
            throw "Portable Quickmark timed out on $($sample.Key)."
        }
        if ($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $pdf)) {
            throw "Portable Quickmark failed to export $($sample.Key). Exit code $($process.ExitCode)."
        }
        $content = [Text.Encoding]::Latin1.GetString([IO.File]::ReadAllBytes($pdf))
        if (-not $content.StartsWith('%PDF-') -or $content -notmatch '/Subtype\s*/Image\b') {
            throw "The exported PDF is missing rendered content for $($sample.Key)."
        }
        if ($sample.Key -eq '验证 notes' -and $content -notmatch '/Type\s*/FontDescriptor\b') {
            throw 'The exported PDF is missing text fonts.'
        }
        Write-Output "Verified portable PDF: $pdf"
    }
} finally {
    $env:Path = $previousPath
    $env:QT_QPA_PLATFORM = $previousPlatform
}
