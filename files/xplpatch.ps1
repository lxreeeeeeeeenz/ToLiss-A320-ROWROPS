# Version-independent ROW/ROPS patcher for the ToLiss A320neo win_x64 plugin.
# No file hash or version number is checked: every patch site is LOCATED inside the
# user's plugin (via the plugin's own strings and the instructions around them),
# and all addresses are computed from what is found there.

$script:Latin1 = [System.Text.Encoding]::GetEncoding(28591)

function ConvertTo-Pattern([string]$spec) {
    # "89 3D ?? ??" -> regex over the Latin-1 view of the file
    $parts = foreach ($t in ($spec.Trim() -split '\s+')) { if ($t -eq '??') { '[\s\S]' } else { '\x' + $t } }
    -join $parts
}

function Read-Image([byte[]]$bytes) {
    if ($bytes.Length -lt 0x1000 -or $bytes[0] -ne 0x4D -or $bytes[1] -ne 0x5A) { throw 'not a Windows plugin' }
    $pe = [BitConverter]::ToInt32($bytes, 0x3C)
    $count = [BitConverter]::ToUInt16($bytes, $pe + 6)
    $table = $pe + 24 + [BitConverter]::ToUInt16($bytes, $pe + 20)
    $sections = @(for ($i = 0; $i -lt $count; $i++) {
        $h = $table + 40 * $i
        [pscustomobject]@{
            Name = $script:Latin1.GetString($bytes, $h, 8).TrimEnd([char]0); Header = $h
            VSize = [BitConverter]::ToInt32($bytes, $h + 8); VA = [BitConverter]::ToInt32($bytes, $h + 12)
            RawSize = [BitConverter]::ToInt32($bytes, $h + 16); Raw = [BitConverter]::ToInt32($bytes, $h + 20)
        }
    })
    $text = $sections | Where-Object { $_.Name -eq '.text' } | Select-Object -First 1
    if (-not $text) { throw 'no code section' }
    [pscustomobject]@{ Bytes = $bytes; Str = $script:Latin1.GetString($bytes); Sections = $sections; Text = $text }
}

function Get-Rva($img, [int]$off) {
    foreach ($s in $img.Sections) { if ($off -ge $s.Raw -and $off -lt $s.Raw + $s.RawSize) { return $s.VA + $off - $s.Raw } }
    return -1
}

# RVA addressed by the 32-bit displacement stored at file offset $at ($tail = bytes after it in the instruction)
function Get-Target($img, [int]$at, [int]$tail) {
    (Get-Rva $img $at) + 4 + $tail + [BitConverter]::ToInt32($img.Bytes, $at)
}

function Find-Code($img, [string]$spec, [int]$from = -1, [int]$to = -1) {
    if ($from -lt 0) { $from = $img.Text.Raw }
    if ($to -lt 0) { $to = $img.Text.Raw + $img.Text.RawSize }
    $rx = [regex]::new('(?=' + (ConvertTo-Pattern $spec) + ')')
    $m = $rx.Match($img.Str, $from)
    while ($m.Success -and $m.Index -lt $to) { $m.Index; $m = $m.NextMatch() }
}

# offsets of instructions "<opcode> disp32" whose operand is the RVA $target
function Find-Refs($img, [string]$opcode, [int]$target, [int]$tail = 0) {
    $n = ($opcode.Trim() -split '\s+').Count
    foreach ($o in (Find-Code $img $opcode)) {
        if ((Get-Target $img ($o + $n) $tail) -eq $target) { $o }
    }
}

function Find-StringRef($img, [string]$text) {
    $needle = [string][char]0 + $text + [string][char]0
    $i = $img.Str.IndexOf($needle, [StringComparison]::Ordinal)
    $refs = @()
    while ($i -ge 0) {
        $rva = Get-Rva $img ($i + 1)
        $refs += @(Find-Refs $img '48 8D 15' $rva)
        $i = $img.Str.IndexOf($needle, $i + 1, [StringComparison]::Ordinal)
    }
    return , @($refs)
}

function Assert-One($list, [string]$what) {
    $a = @($list)
    if ($a.Count -ne 1) { throw "could not locate: $what (found $($a.Count))" }
    return [int]$a[0]
}

# ---- tiny assembler ---------------------------------------------------------
function New-Code([int]$rva) { [pscustomobject]@{ Rva = $rva; B = (New-Object System.Collections.Generic.List[byte]) } }
function Add-Hex($c, [string]$hex) { foreach ($t in ($hex.Trim() -split '\s+')) { $c.B.Add([Convert]::ToByte($t, 16)) } }
function Add-Rip($c, [string]$opcode, [int]$target, [string]$imm = '') {
    $opLen = ($opcode.Trim() -split '\s+').Count
    $immLen = 0; if ($imm) { $immLen = ($imm.Trim() -split '\s+').Count }
    $end = $c.Rva + $c.B.Count + $opLen + 4 + $immLen
    Add-Hex $c $opcode
    $c.B.AddRange([BitConverter]::GetBytes([int32]($target - $end)))
    if ($imm) { Add-Hex $c $imm }
}
function Add-Jmp($c, [int]$target) {
    $end = $c.Rva + $c.B.Count + 5
    Add-Hex $c 'E9'
    $c.B.AddRange([BitConverter]::GetBytes([int32]($target - $end)))
}

function Set-Bytes([byte[]]$data, [int]$off, $new) { for ($i = 0; $i -lt $new.Count; $i++) { $data[$off + $i] = $new[$i] } }

function New-Jump([int]$from, [int]$to, [int]$size) {
    $c = New-Code $from
    Add-Jmp $c $to
    while ($c.B.Count -lt $size) { $c.B.Add(0x90) }
    return , $c.B.ToArray()
}

# Returns @{ State = 'patchable' | 'patched' | 'unknown'; Bytes; Menu; Labels; Reason }
function Invoke-RowRopsPatch([byte[]]$original) {
    $result = @{ State = 'unknown'; Bytes = $null; Menu = $false; Labels = $false; Reason = '' }
    try {
        $img = Read-Image $original

        # the flag, from its dataref registration
        $reg = Assert-One (Find-StringRef $img 'AirbusFBW/HasROWROPS') 'HasROWROPS dataref'
        $lea = Assert-One (Find-Code $img '4C 8D 05' ($reg - 24) $reg) 'HasROWROPS variable'
        $hasRops = Get-Target $img ($lea + 3) 0

        # an original plugin never stores a constant 1 in the flag; our patch does
        foreach ($o in @(Find-Refs $img 'C7 05' $hasRops 4)) {
            if ([BitConverter]::ToInt32($img.Bytes, $o + 6) -eq 1) { $result.State = 'patched'; return $result }
        }
        $stores = @(Find-Refs $img '89 3D' $hasRops)
        $hook1 = Assert-One $stores 'ROW/ROPS disable store'
        $null = Assert-One (Find-Code $img '83 F9 04' $hook1 ($hook1 + 40)) 'context of the disable store'

        # ISCS selection variable and livery flag
        $menuRef = Assert-One (Find-StringRef $img 'PSROWROPS') 'ISCS ROW/ROPS box'
        $selLea = [int](@(Find-Code $img '48 8D 0D' $menuRef ($menuRef + 80))[0])
        if (-not $selLea) { throw 'could not locate: ISCS selection variable' }
        $sel = Get-Target $img ($selLea + 3) 0
        $livRef = Assert-One (Find-StringRef $img 'has_RwyOverrunProt') 'livery key'
        $livStore = [int](@(Find-Code $img '88 05' $livRef ($livRef + 48))[0])
        if (-not $livStore) { throw 'could not locate: livery flag' }
        $livery = Get-Target $img ($livStore + 2) 0

        # clear-before-parse hook
        $hook2 = Assert-One (Find-Code $img '89 7C 24 34 89 7C 24 38 0F 84 ?? ?? ?? ?? 83 FE 06') 'livery parse call'
        $gateCmp = Assert-One (Find-Code $img '48 39 3D' ($hook2 - 40) $hook2) 'parse condition'
        $gate = Get-Target $img ($gateCmp + 3) 0
        $null = Assert-One (Find-Code $img '41 0F B6 D6' $hook2 ($hook2 + 48)) 'livery-changed flag'

        # free space after the code
        $t = $img.Text
        $end = $t.VA + $t.VSize
        $cave1 = [int]((($end + 15) -band (-bnot 15)) + 16)
        $cave2 = [int](($cave1 + 53 + 15) -band (-bnot 15))
        $cave3 = $cave2 + 48
        if ($cave3 + 32 -gt $t.VA + $t.RawSize) { throw 'not enough free space in the code section' }
        $next = $img.Sections | Where-Object { $_.VA -gt $t.VA } | Sort-Object VA | Select-Object -First 1
        if ($next -and $t.VA + $t.RawSize -gt $next.VA) { throw 'code section cannot grow' }
        for ($i = $t.Raw + $t.VSize; $i -lt $t.Raw + $cave3 + 32 - $t.VA; $i++) {
            if ($original[$i] -ne 0) { throw 'free space is not empty' }
        }
        $toOff = { param($rva) $rva - $t.VA + $t.Raw }
        $data = [byte[]]$original.Clone()
        $ret1 = (Get-Rva $img $hook1) + 6
        $ret2 = (Get-Rva $img $hook2) + 8

        # cave 1: HasROPS = (menu == YES) or (menu == AUTO and livery flag)
        $c = New-Code $cave1
        Add-Rip $c '83 3D' $sel '02';    Add-Hex $c '74 12'
        Add-Rip $c '83 3D' $sel '01';    Add-Hex $c '75 18'
        Add-Rip $c '80 3D' $livery '00'; Add-Hex $c '74 0F'
        Add-Rip $c 'C7 05' $hasRops '01 00 00 00'; Add-Jmp $c $ret1
        Add-Rip $c '89 3D' $hasRops;     Add-Jmp $c $ret1
        if ($c.B.Count -ne 53) { throw 'internal: cave 1 size' }
        Set-Bytes $data (& $toOff $cave1) $c.B
        Set-Bytes $data $hook1 (New-Jump (Get-Rva $img $hook1) $cave1 6)

        # cave 2: forget the previous livery's flag only when the file will be re-read
        $d = New-Code $cave2
        Add-Hex $d '45 84 F6 74 07'
        Add-Rip $d 'C6 05' $livery '00'
        Add-Hex $d '89 7C 24 34 89 7C 24 38'
        Add-Rip $d '48 39 3D' $gate
        Add-Jmp $d $ret2
        Set-Bytes $data (& $toOff $cave2) $d.B
        Set-Bytes $data $hook2 (New-Jump (Get-Rva $img $hook2) $cave2 8)

        # optional: the ISCS "HAS ROW/ROPS" menu (only built for the A330 type)
        try {
            $starts = @(Find-Code $img 'B9 80 01 00 00 E8' ($menuRef - 128) $menuRef)
            if (-not $starts.Count) { throw 'box start' }
            $boxStart = [int]$starts[-1]
            $boxEnd = [int](@(Find-Code $img 'B9 80 01 00 00' $menuRef ($menuRef + 256))[0])
            if (-not $boxEnd) { throw 'box end' }
            $row = Assert-One (Find-Code $img '41 B9 45 01 00 00' $menuRef $boxEnd) 'box row'
            $jneAt = -1
            foreach ($o in @(Find-Code $img '83 3D ?? ?? ?? ?? 03 0F 85' ($boxStart - 512) $boxStart)) {
                $to = $o + 13 + [BitConverter]::ToInt32($img.Bytes, $o + 9)
                if ($to -gt $boxEnd) { $jneAt = $o + 7; $jneTo = $to }
            }
            if ($jneAt -lt 0) { throw 'type check' }
            $type = Get-Target $img ($jneAt - 5) 1
            $rejoin = $jneTo - 7
            if ($img.Bytes[$rejoin] -ne 0x83 -or $img.Bytes[$rejoin + 1] -ne 0x3D -or (Get-Target $img ($rejoin + 2) 1) -ne $type) { throw 'rejoin point' }

            $e = New-Code $cave3
            Add-Rip $e '83 3D' $type '02'
            Add-Hex $e '7D 07 33 DB'
            Add-Jmp $e (Get-Rva $img $boxStart)
            Add-Jmp $e (Get-Rva $img $rejoin)
            Set-Bytes $data (& $toOff $cave3) $e.B
            $jneRva = Get-Rva $img $jneAt
            Set-Bytes $data ($jneAt + 2) ([BitConverter]::GetBytes([int32]($cave3 - ($jneRva + 6))))
            Set-Bytes $data $boxEnd (New-Jump (Get-Rva $img $boxEnd) (Get-Rva $img $rejoin) 5)
            Set-Bytes $data ($row + 2) ([BitConverter]::GetBytes([int32]424))
            $result.Menu = $true
        } catch { $result.Menu = $false }

        # optional: ND labels WET-5 / DRY-6 -> WET / DRY
        $done = 0
        foreach ($pair in @(@('WET-5', 'WET'), @('DRY-6', 'DRY'))) {
            $i = $img.Str.IndexOf($pair[0] + [string][char]0, [StringComparison]::Ordinal)
            if ($i -ge 0) {
                Set-Bytes $data $i ($script:Latin1.GetBytes($pair[1] + [string][char]0 + [string][char]0 + [string][char]0))
                $done++
            }
        }
        $result.Labels = ($done -eq 2)

        Set-Bytes $data ($t.Header + 8) ([BitConverter]::GetBytes([int32]$t.RawSize))
        $result.Bytes = $data
        $result.State = 'patchable'
    } catch {
        $result.Reason = $_.Exception.Message
    }
    return $result
}
