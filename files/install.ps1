# ToLiss A320neo ROW/ROPS mod - installer / uninstaller (Windows PowerShell 5.1+)
# Messages are plain ASCII on purpose (Windows PowerShell reads BOM-less files as ANSI).
param(
    [string]$Aircraft = '',
    [switch]$Uninstall
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'xplpatch.ps1')

$manifest = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'manifest.json') -Raw | ConvertFrom-Json
$patchDir = Join-Path $PSScriptRoot 'patches'
$corePath = ($manifest.files | Where-Object { $_.group -eq 'core' }).path

function Say([string]$pt, [string]$en, [string]$color = 'Gray') {
    Write-Host $pt -ForegroundColor $color
    Write-Host "  ($en)" -ForegroundColor DarkGray
}

function Get-Sha([string]$path) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return 'MISSING' }
    (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToUpper()
}

function Get-BytesSha([byte[]]$bytes) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { ([BitConverter]::ToString($sha.ComputeHash($bytes)) -replace '-', '') } finally { $sha.Dispose() }
}

function Test-AircraftFolder([string]$dir) {
    $dir -and (Test-Path -LiteralPath (Join-Path $dir $corePath) -PathType Leaf)
}

function Find-Aircraft {
    # 1) the release folder was extracted inside the aircraft folder
    $d = $PSScriptRoot
    for ($i = 0; $i -lt 3; $i++) {
        $d = Split-Path $d -Parent
        if (-not $d) { break }
        if (Test-AircraftFolder $d) { return $d }
    }
    # 2) Steam default locations (Aircraft\X and Aircraft\Folder\X)
    $found = @()
    foreach ($root in @("${env:ProgramFiles(x86)}\Steam\steamapps\common\X-Plane 12\Aircraft",
                        'C:\X-Plane 12\Aircraft', 'D:\X-Plane 12\Aircraft')) {
        if (Test-Path -LiteralPath $root) {
            foreach ($a in Get-ChildItem -LiteralPath $root -Directory) {
                if (Test-AircraftFolder $a.FullName) { $found += $a.FullName }
                else {
                    foreach ($b in Get-ChildItem -LiteralPath $a.FullName -Directory -ErrorAction SilentlyContinue) {
                        if (Test-AircraftFolder $b.FullName) { $found += $b.FullName }
                    }
                }
            }
        }
    }
    if ($found.Count -eq 1) { return $found[0] }
    # 3) ask
    Say 'Selecione a pasta do ToLiss A320neo.' 'Select your ToLiss A320neo folder.' 'Yellow'
    try {
        Add-Type -AssemblyName System.Windows.Forms
        $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
        $dialog.Description = 'Pasta do ToLiss A320neo / ToLiss A320neo folder'
        if ($dialog.ShowDialog() -eq 'OK') { return $dialog.SelectedPath }
    } catch {
        return (Read-Host 'Caminho / Path').Trim('"')
    }
    return ''
}

# Rebuild a patched file in memory from the user's own original file.
function New-PatchedBytes($entry, [string]$source) {
    $orig = [System.IO.File]::ReadAllBytes($source)
    $patch = [System.IO.File]::ReadAllBytes((Join-Path $patchDir $entry.patch))
    if ([System.Text.Encoding]::ASCII.GetString($patch, 0, 4) -ne 'RRP1') { throw "Bad patch file: $($entry.patch)" }
    $count = [BitConverter]::ToUInt32($patch, 4)
    $out = New-Object System.IO.MemoryStream
    $pos = 0
    $p = 8
    for ($i = 0; $i -lt $count; $i++) {
        $off = [int][BitConverter]::ToUInt32($patch, $p)
        $oldLen = [int][BitConverter]::ToUInt32($patch, $p + 4)
        $newLen = [int][BitConverter]::ToUInt32($patch, $p + 8)
        $p += 12
        $out.Write($orig, $pos, $off - $pos)
        $out.Write($patch, $p, $newLen)
        $p += $newLen
        $pos = $off + $oldLen
    }
    $out.Write($orig, $pos, $orig.Length - $pos)
    $bytes = $out.ToArray()
    if ((Get-BytesSha $bytes) -ne $entry.patched) { throw "Patch result check failed: $($entry.patch)" }
    return , $bytes
}

function Write-FileSafely([string]$target, [byte[]]$bytes) {
    $tmp = "$target.rowrops-tmp"
    [System.IO.File]::WriteAllBytes($tmp, $bytes)
    Move-Item -LiteralPath $tmp -Destination $target -Force
}

# The ISCS saves "HAS ROW/ROPS" in A320.prf as an int32 at 0x208: 0 = NO, 1 = AUTO, 2 = YES.
# Returns $true when the file now holds $value.
function Set-IscsRowRops([string]$prf, [int]$value) {
    if (-not (Test-Path -LiteralPath $prf -PathType Leaf)) { return $false }
    $bytes = [System.IO.File]::ReadAllBytes($prf)
    if ($bytes.Length -lt 0x20C) { return $false }
    $now = [BitConverter]::ToInt32($bytes, 0x208)
    if ($now -lt 0 -or $now -gt 2) { return $false }
    if ($now -ne $value) {
        [BitConverter]::GetBytes([int32]$value).CopyTo($bytes, 0x208)
        Write-FileSafely $prf $bytes
    }
    return $true
}

function Get-IscsRowRops([string]$prf) {
    if (-not (Test-Path -LiteralPath $prf -PathType Leaf)) { return -1 }
    $bytes = [System.IO.File]::ReadAllBytes($prf)
    if ($bytes.Length -lt 0x20C) { return -1 }
    return [BitConverter]::ToInt32($bytes, 0x208)
}

try {
    Write-Host ''
    Write-Host "ToLiss A320neo ROW/ROPS mod $($manifest.version)" -ForegroundColor Cyan
    Write-Host ''

    if (Get-Process -Name 'X-Plane' -ErrorAction SilentlyContinue) {
        Say 'Feche o X-Plane e execute de novo.' 'Close X-Plane and run this again.' 'Red'
        exit 1
    }

    if ($Aircraft) {
        $Aircraft = $Aircraft.Trim('"').TrimEnd('\')
        if (-not (Test-AircraftFolder $Aircraft)) {
            Say "Esta pasta nao e um ToLiss A320neo: $Aircraft" 'That folder is not a ToLiss A320neo.' 'Red'
            exit 1
        }
    } else {
        $Aircraft = Find-Aircraft
        if (-not (Test-AircraftFolder $Aircraft)) {
            Say 'ToLiss A320neo nao encontrado. Nada foi alterado.' 'ToLiss A320neo not found. Nothing was changed.' 'Red'
            exit 1
        }
    }
    Write-Host "Aircraft: $Aircraft"
    Write-Host ''
    $backupDir = Join-Path $Aircraft 'ROWROPS_backup'
    $prf = Join-Path $Aircraft 'plugins\AirbusFBW_A320_XP11\A320.prf'
    $prfNote = Join-Path $backupDir 'iscs_previous.txt'

    # The plugin is recognised by its code, not by a version number or file hash.
    # The hashes of what was installed on THIS computer are recorded for uninstall.
    $record = Join-Path $backupDir 'plugin_hashes.txt'
    $recorded = @('', '')
    if (Test-Path -LiteralPath $record) { $recorded = @(Get-Content -LiteralPath $record) }

    $items = foreach ($e in $manifest.files) {
        $live = Join-Path $Aircraft $e.path
        $hash = Get-Sha $live
        $state = 'other'
        $expectOrig = $e.original
        if ($e.group -eq 'core') {
            $expectOrig = $recorded[0]
            if ($recorded[0] -and $hash -eq $recorded[0]) { $state = 'original' }
            elseif ($recorded[1] -and $hash -eq $recorded[1]) { $state = 'patched' }
        } elseif ($hash -eq $e.original) { $state = 'original' } elseif ($hash -eq $e.patched) { $state = 'patched' }
        [pscustomobject]@{ Entry = $e; Live = $live; State = $state; Original = $expectOrig; Backup = (Join-Path $backupDir $e.path) }
    }

    if ($Uninstall) {
        $coreItem = @($items | Where-Object { $_.Entry.group -eq 'core' })[0]
        if ($coreItem.State -eq 'other' -and -not (Test-Path -LiteralPath $record)) {
            # nothing recorded: fine if the plugin simply is not patched
            $probe = Invoke-RowRopsPatch ([System.IO.File]::ReadAllBytes($coreItem.Live))
            if ($probe.State -eq 'patchable') { $coreItem.State = 'original' }
        }
        $restored = 0
        $problems = 0
        foreach ($it in $items) {
            if ($it.State -eq 'original') { continue }
            if ($it.State -eq 'patched' -and (Get-Sha $it.Backup) -eq $it.Original) {
                Write-FileSafely $it.Live ([System.IO.File]::ReadAllBytes($it.Backup))
                $restored++
            } elseif ($it.State -eq 'patched') {
                Say "Sem backup valido, nao restaurado: $($it.Entry.path)" 'No valid backup, left as is.' 'Yellow'
                $problems++
            } elseif ($it.Entry.group -eq 'core' -or (Test-Path -LiteralPath $it.Backup)) {
                Say "Arquivo mudou depois da instalacao (atualizacao?), nao foi tocado: $($it.Entry.path)" 'File changed since install, not touched.' 'Yellow'
                $problems++
            }
        }
        if ($problems) {
            Say "Desinstalacao incompleta. Arquivos restaurados: $restored" 'Uninstall incomplete, see messages above.' 'Yellow'
            exit 1
        }
        # put the ISCS option back, but only if it is still the YES we set
        if ((Test-Path -LiteralPath $prfNote) -and (Get-IscsRowRops $prf) -eq 2) {
            $previous = [int](Get-Content -LiteralPath $prfNote -TotalCount 1)
            if ($previous -ge 0 -and $previous -le 2) { [void](Set-IscsRowRops $prf $previous) }
        }
        if (Test-Path -LiteralPath $prfNote) { Remove-Item -LiteralPath $prfNote -Force }
        Say "Mod removido. Arquivos restaurados: $restored" 'Mod removed, original files restored.' 'Green'
        exit 0
    }

    $core = @($items | Where-Object { $_.Entry.group -eq 'core' })
    $knob = @($items | Where-Object { $_.Entry.group -eq 'knob' })

    $knobOk = @($knob | Where-Object { $_.State -eq 'other' }).Count -eq 0

    # Prepare everything in memory before the first write.
    $ready = @()
    $corePatch = $null
    if ($core[0].State -ne 'patched') {
        Say 'Analisando o plugin (alguns segundos)...' 'Analysing the plugin, a few seconds...'
        $corePatch = Invoke-RowRopsPatch ([System.IO.File]::ReadAllBytes($core[0].Live))
        if ($corePatch.State -eq 'unknown') {
            Say 'Nao achei no plugin os trechos de codigo que o mod altera. Nada foi alterado. Mande um print desta tela.' `
                'Could not find the code this mod changes in your plugin. Nothing changed. Please send a screenshot.' 'Red'
            Write-Host "Detalhe / detail: $($corePatch.Reason)"
            Write-Host "SHA-256: $(Get-Sha $core[0].Live)"
            exit 1
        }
        if ($corePatch.State -eq 'patchable') {
            $core[0].Original = Get-Sha $core[0].Live
            $ready += [pscustomobject]@{ Item = $core[0]; Bytes = $corePatch.Bytes; Expected = (Get-BytesSha $corePatch.Bytes) }
        }
    }
    if ($knobOk) {
        foreach ($it in @($knob | Where-Object { $_.State -eq 'original' })) {
            $ready += [pscustomobject]@{ Item = $it; Bytes = (New-PatchedBytes $it.Entry $it.Live); Expected = $it.Entry.patched }
        }
    }

    foreach ($r in $ready) {
        $b = $r.Item.Backup
        New-Item -ItemType Directory -Force -Path (Split-Path $b -Parent) | Out-Null
        if ((Get-Sha $b) -ne $r.Item.Original) { Copy-Item -LiteralPath $r.Item.Live -Destination $b -Force }
        if ((Get-Sha $b) -ne $r.Item.Original) { throw "Backup failed: $($r.Item.Entry.path)" }
    }

    $written = @()
    try {
        foreach ($r in $ready) {
            $written += $r.Item
            Write-FileSafely $r.Item.Live $r.Bytes
            if ((Get-Sha $r.Item.Live) -ne $r.Expected) { throw "Write check failed: $($r.Item.Entry.path)" }
            if ($r.Item.Entry.group -eq 'core') {
                Set-Content -LiteralPath $record -Value @($r.Item.Original, $r.Expected) -Encoding ASCII
            }
        }
    } catch {
        foreach ($w in $written) { Copy-Item -LiteralPath $w.Backup -Destination $w.Live -Force }
        throw
    }
    if ($ready.Count -eq 0) {
        Say 'O mod ja esta instalado.' 'The mod is already installed.' 'Green'
    } else {
        Say 'Sistema ROW/ROPS instalado.' 'ROW/ROPS system installed.' 'Green'
    }
    if ($knobOk) {
        Say 'Knob ROW/ROP no cockpit: instalado.' 'Cockpit ROW/ROP knob: installed.' 'Green'
    } else {
        Say 'Knob do cockpit NAO instalado: seus arquivos de cockpit sao diferentes. O sistema funciona sem ele (WET por padrao).' `
            'Cockpit knob skipped: your cockpit files differ. The system works without it (defaults to WET).' 'Yellow'
    }
    # Plug and play: switch HAS ROW/ROPS to YES in the saved ISCS settings.
    $before = Get-IscsRowRops $prf
    if ($before -ge 0 -and $before -le 2 -and -not (Test-Path -LiteralPath $prfNote)) {
        New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
        Set-Content -LiteralPath $prfNote -Value $before -Encoding ASCII
    }
    Write-Host ''
    if (Set-IscsRowRops $prf 2) {
        Say 'ROW/ROPS LIGADO (ISCS: HAS ROW/ROPS = YES). E so abrir o X-Plane e voar!' `
            'ROW/ROPS is ON (ISCS HAS ROW/ROPS = YES). Just start X-Plane and fly.' 'Green'
    } else {
        Say 'Nao consegui ligar sozinho: no ISCS, coloque HAS ROW/ROPS = YES e salve.' `
            'Could not turn it on automatically: set HAS ROW/ROPS to YES in the ISCS and save.' 'Yellow'
    }
    exit 0
} catch {
    Write-Host ''
    Say "ERRO: $($_.Exception.Message)" 'If this is a permissions error, right-click the .bat and run as administrator.' 'Red'
    exit 1
}
