param(
    [ValidateSet('Install','Restore','Status')][string] $Action = 'Status',
    [string] $InstallDir = (Join-Path $env:LOCALAPPDATA 'Programs\freehand-desktop')
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Get-Hash([string] $Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Set-Resource([string] $Source, [string] $Target, [string] $Previous) {
    $temp = $Target + '.freehand-zh-' + [Guid]::NewGuid().ToString('N') + '.tmp'
    $discardPrevious = [string]::IsNullOrEmpty($Previous)
    if ($discardPrevious) { $Previous = $temp + '.previous' }
    try {
        [IO.File]::Copy($Source, $temp)
        [IO.File]::Replace($temp, $Target, $Previous)
    } finally {
        if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) }
        if ($discardPrevious -and [IO.File]::Exists($Previous)) { [IO.File]::Delete($Previous) }
    }
}

$lock = $null
$transaction = $null
$keepTransaction = $false
try {
    $root = (Resolve-Path -LiteralPath $InstallDir).ProviderPath.TrimEnd('\')
    $exe = Join-Path $root 'Freehand.exe'
    if (-not [IO.File]::Exists($exe)) { throw 'Freehand.exe was not found in that installation folder.' }
    $manifest = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $backup = Join-Path $root ('resources\freehand-zh-backup-' + $manifest.version)
    if ($Action -ne 'Status') {
        [void][IO.Directory]::CreateDirectory($backup)
        $lock = [IO.File]::Open((Join-Path $backup 'patch.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    }
    $entries = @()
    foreach ($entry in $manifest.files) {
        if ($entry.path -notmatch '^resources/(?:app\.asar|freehand/_internal/freehand/web/[a-z0-9-]+\.(?:js|css))$' `
            -or $entry.payload -notmatch '^\d+\.bin$') { throw 'Invalid patch manifest.' }
        $target = Join-Path $root $entry.path
        if (-not [IO.File]::Exists($target)) { throw ('Resource missing: ' + $entry.path) }
        $actual = Get-Hash $target
        if ($actual -ne $entry.original -and $actual -ne $entry.localized -and $actual -notin @($entry.previous)) {
            throw ('Unsupported or modified Freehand build. No resources were changed: ' + $entry.path)
        }
        $entries += [pscustomobject]@{
            Entry = $entry; Target = $target; Hash = $actual;
            Saved = (Join-Path $backup $entry.payload);
            Payload = (Join-Path $PSScriptRoot ('payload\' + $entry.payload))
        }
    }
    $localized = @($entries | Where-Object { $_.Hash -eq $_.Entry.localized }).Count
    $modified = @($entries | Where-Object { $_.Hash -ne $_.Entry.original }).Count
    if ($Action -eq 'Status') {
        Write-Host ("Freehand {0}: {1}/{2} resources current, {3} from a previous patch." -f `
            $manifest.version, $localized, $entries.Count, ($modified - $localized))
        exit 0
    }
    if (($Action -eq 'Install' -and $localized -eq $entries.Count) -or ($Action -eq 'Restore' -and $modified -eq 0)) {
        Write-Host 'Nothing to change.'
        exit 0
    }
    if (@(Get-Process -Name Freehand -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $exe }).Count) {
        throw 'Close the Freehand desktop window (File > Quit), then run the patch again.'
    }
    foreach ($f in $entries) {
        if ($Action -eq 'Install') {
            if ((Get-Hash $f.Payload) -ne $f.Entry.localized) { throw ('Invalid patch payload: ' + $f.Entry.path) }
            if (-not [IO.File]::Exists($f.Saved) -and $f.Hash -eq $f.Entry.original) {
                [IO.File]::Copy($f.Target, $f.Saved)
            }
        }
        if ($Action -eq 'Install' -or $f.Hash -ne $f.Entry.original) {
            if (-not [IO.File]::Exists($f.Saved) -or (Get-Hash $f.Saved) -ne $f.Entry.original) {
                throw ('Valid original backup required: ' + $f.Entry.path)
            }
        }
    }
    $transaction = Join-Path $backup ('transaction-' + [Guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($transaction)
    $changed = @()
    try {
        foreach ($f in $entries) {
            $wanted = if ($Action -eq 'Install') { $f.Entry.localized } else { $f.Entry.original }
            if ($f.Hash -eq $wanted) { continue }
            if ((Get-Hash $f.Target) -ne $f.Hash) { throw ('Resource changed during patch: ' + $f.Entry.path) }
            $source = if ($Action -eq 'Install') { $f.Payload } else { $f.Saved }
            $changed += $f
            Set-Resource $source $f.Target (Join-Path $transaction $f.Entry.payload)
        }
    } catch {
        $failure = $_
        foreach ($f in $changed) {
            try {
                $expected = if ($Action -eq 'Install') { $f.Entry.localized } else { $f.Entry.original }
                $previous = Join-Path $transaction $f.Entry.payload
                $actual = Get-Hash $f.Target
                if ($actual -eq $f.Hash) { continue }
                if ($actual -ne $expected -or (Get-Hash $previous) -ne $f.Hash) {
                    throw 'File changed after the patch started, or the pre-change copy could not be verified.'
                }
                Set-Resource $previous $f.Target
            } catch {
                $keepTransaction = $true
                Write-Warning ('Could not roll back: ' + $f.Entry.path + ' (' + $_.Exception.Message + ')')
            }
        }
        throw $failure
    }
    Write-Host ("{0} complete. Reopen Freehand." -f $Action)
    $serviceExe = Join-Path $root 'resources\freehand\freehand.exe'
    if (@(Get-Process -Name Freehand -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $serviceExe }).Count) {
        Write-Host 'Local service still running. Finish tasks and restart it from Settings > About.'
    }
    exit 0
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
} finally {
    if ($transaction -and (Test-Path -LiteralPath $transaction)) {
        if ($keepTransaction) { Write-Warning ('Pre-change copies retained at: ' + $transaction) }
        else { Remove-Item -LiteralPath $transaction -Recurse -ErrorAction SilentlyContinue }
    }
    if ($null -ne $lock) { $lock.Dispose() }
}
