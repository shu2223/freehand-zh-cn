# Run once after installing the enhanced runtime. Never change machine-wide shortcuts or global environment variables.
param(
    [switch]$Restore,
    [string]$Desktop = [Environment]::GetFolderPath('DesktopDirectory'),
    [string]$Programs = [Environment]::GetFolderPath('Programs')
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$exe = Join-Path $env:LOCALAPPDATA 'Programs\freehand-desktop\Freehand.exe'
$python = Join-Path $root 'dist\runtime\Scripts\pythonw.exe'
$cli = Join-Path $root 'dist\runtime\Scripts\freehand.exe'
$launcher = Join-Path $root 'scripts\enhanced_desktop.py'
$legacy = Join-Path $root 'start-desktop.cmd'
$arguments = '-I -S "' + $launcher + '"'
$backup = Join-Path $env:USERPROFILE '.freehand-exec\shortcut-backups'
if (!$Restore) {
    foreach ($path in @($exe, $python, $cli, $launcher)) {
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing: $path" }
    }
}
$shell = New-Object -ComObject WScript.Shell
$folders = @{ Desktop = $Desktop; Programs = $Programs }
foreach ($key in $folders.Keys) {
    $folder = $folders[$key]
    if (!$folder -or !(Test-Path -LiteralPath $folder -PathType Container)) { continue }
    foreach ($file in Get-ChildItem -LiteralPath $folder -Filter 'Freehand*.lnk' -File) {
        $link = $shell.CreateShortcut($file.FullName)
        $managed = $link.TargetPath -eq $python -and $link.Arguments -eq $arguments
        $saved = Join-Path (Join-Path $backup $key) $file.Name
        if ($Restore) {
            if ($managed -and (Test-Path -LiteralPath $saved -PathType Leaf)) {
                [IO.File]::Copy($saved, $file.FullName, $true)
                Write-Output "Restored: $($file.FullName)"
            }
            continue
        }
        if ($managed -or $link.Arguments) { continue }
        if ($link.TargetPath -ne $legacy -and !($file.Name -eq 'Freehand.lnk' -and $link.TargetPath -eq $exe)) {
            continue
        }
        if (!(Test-Path -LiteralPath $saved)) {
            [void][IO.Directory]::CreateDirectory((Split-Path -Parent $saved))
            [IO.File]::Copy($file.FullName, $saved)
        }
        $link.TargetPath = $python
        $link.Arguments = $arguments
        $link.IconLocation = "$exe,0"
        $link.WorkingDirectory = $root
        $link.WindowStyle = 1
        $link.Save()
        Write-Output "Enhanced: $($file.FullName)"
    }
}
