<#
.SYNOPSIS
    Shows, and on request changes, Violet Passage's three story values in a running Paper Mario: Color Splash.

.DESCRIPTION
    A test tool for the "painted sea, broken bridge" problem in Violet Passage (see the README next to this file).
    It reads the game's memory through Cemu and does nothing else: no files are changed, nothing is installed, and
    it does not need Archipelago. It works with the US and the EU version.

    Violet Passage keeps three values in the game's story data (one byte each, at the flag manager + offset):
      1128  GS_V2_PirateShipState_FLG   the pirate ship
      1130  GS_V2_VioletPortWhite_FLG   the sea: 4 or more = painted, less = colorless
      1131  GS_V2_VioletPort_FLG        the port: 2 or more = the bridge to the ship is fixed

    How it finds them:
      1. Cemu writes where it put the game's memory into its log.txt ("Init Wii U memory space (base: ...)").
      2. The game keeps a pointer to its flag manager at address 0x100B5F58 (the same in the US and EU version).
      3. The three values are bytes at that manager + 1128, 1130 and 1131.

    Started without options (for example with right-click > Run with PowerShell), it shows the values and then asks
    for each one whether to change it. With -Sea, -Port or -Ship it changes those. Either way it shows what it will
    change and asks you to type yes first, and nothing is changed before that. Change values only while Mario is NOT in Violet Passage (stand on the
    world map or in another level), then save in the game if you want to keep the change.

.PARAMETER NoPause
    Don't wait for Enter at the end (the window stays open otherwise, so the values can be read).

.PARAMETER CemuLog
    Path of Cemu's log.txt, when it is not found by itself (next to Cemu.exe, in its portable folder, or in
    %APPDATA%\Cemu).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\VioletPassageState.ps1
    Shows the three values.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\VioletPassageState.ps1 -Sea 3
    Sets the sea value to 3 (asks first).
#>
param(
    [int]$Sea = -1,
    [int]$Port = -1,
    [int]$Ship = -1,
    [string]$CemuLog = "",
    [switch]$NoPause
)
$ErrorActionPreference = "Stop"


$FLAG_MANAGER = 0x100B5F58
$VALUES = [ordered]@{ Ship = 1128; Sea = 1130; Port = 1131 }
$NAMES = @{ Ship = "GS_V2_PirateShipState_FLG"; Sea = "GS_V2_VioletPortWhite_FLG"; Port = "GS_V2_VioletPort_FLG" }

function Invoke-Main {
foreach ($v in @($Sea, $Port, $Ship)) { if ($v -lt -1 -or $v -gt 255) { throw "Values go from 0 to 255." } }
if (-not ("CsMem" -as [type])) {
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class CsMem {
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool ReadProcessMemory(IntPtr h, IntPtr addr, byte[] buf, int size, out IntPtr done);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool WriteProcessMemory(IntPtr h, IntPtr addr, byte[] buf, int size, out IntPtr done);
    [DllImport("kernel32.dll")]
    public static extern bool CloseHandle(IntPtr h);
}
"@
}
# --- Cemu and its log ---
$cemu = @(Get-Process -Name Cemu -ErrorAction SilentlyContinue)
if ($cemu.Count -ne 1) { throw "Start Cemu with Paper Mario: Color Splash first (found $($cemu.Count) Cemu windows)." }
$cemu = $cemu[0]
if (-not $CemuLog) {
    $dir = Split-Path $cemu.Path
    $CemuLog = @("$dir\log.txt", "$dir\portable\log.txt", "$env:APPDATA\Cemu\log.txt") |
        Where-Object { Test-Path $_ } | Sort-Object { (Get-Item $_).LastWriteTime } -Descending | Select-Object -First 1
    if (-not $CemuLog) { throw "Could not find Cemu's log.txt. Give its path with -CemuLog." }
}
if ((Get-Item $CemuLog).LastWriteTime -lt $cemu.StartTime) { throw "$CemuLog is older than this Cemu session. Give the right one with -CemuLog." }
$log = Get-Content $CemuLog -Raw
if ($log -notmatch "Init Wii U memory space \(base: 0x([0-9a-fA-F]+)\)") { throw "$CemuLog does not say where the game's memory is." }
$base = [Convert]::ToInt64($Matches[1], 16)
if ($log -notmatch "1f600a00|1f600b00|1F600A00|1F600B00") { throw "Cemu's log does not show Paper Mario: Color Splash running." }

# --- read and write the game's memory ---
$h = [CsMem]::OpenProcess(0x0438, $false, $cemu.Id)   # query, read, write, operation
if ($h -eq [IntPtr]::Zero) { throw "Windows did not allow access to Cemu's memory." }
function Read-Bytes([long]$guest, [int]$n) {
    $buf = New-Object byte[] $n; $done = [IntPtr]::Zero
    if (-not [CsMem]::ReadProcessMemory($h, [IntPtr]($base + $guest), $buf, $n, [ref]$done)) { throw ("Could not read 0x{0:X8}." -f $guest) }
    return ,$buf
}
try {
    $p = Read-Bytes $FLAG_MANAGER 4
    $manager = ([long]$p[0] -shl 24) -bor ([long]$p[1] -shl 16) -bor ([long]$p[2] -shl 8) -bor [long]$p[3]
    if ($manager -lt 0x10000000 -or $manager -ge 0x50000000) { throw "The game is not far enough yet (no flag manager). Load your save first." }

    Write-Host ("Flag manager at 0x{0:X8}" -f $manager)
    $now = @{}
    foreach ($k in $VALUES.Keys) {
        $now[$k] = (Read-Bytes ($manager + $VALUES[$k]) 1)[0]
        Write-Host ("  {0,-5} {1,4}  {2,-27} = {3}" -f $k, $VALUES[$k], $NAMES[$k], $now[$k])
    }
    Write-Host ("  Sea is {0}, bridge is {1}." -f ($(if ($now.Sea -ge 4) { "painted" } else { "colorless" })), ($(if ($now.Port -ge 2) { "fixed" } else { "broken" })))
    foreach ($k in $now.Keys) { if ($now[$k] -gt 20) { Write-Warning "$k looks wrong ($($now[$k])). Stop and report it instead of changing anything." } }

    $want = @{}
    if ($Sea -ge 0) { $want.Sea = $Sea }
    if ($Port -ge 0) { $want.Port = $Port }
    if ($Ship -ge 0) { $want.Ship = $Ship }
    if ($want.Count -eq 0) {
        # started without options (for example with right-click > Run with PowerShell): ask instead
        Write-Host ""
        Write-Host "To change a value, type the new number. To keep it, just press Enter."
        foreach ($k in @("Sea", "Port", "Ship")) {
            $answer = (Read-Host ("  New {0} (now {1})" -f $k, $now[$k])).Trim()
            if ($answer -eq "") { continue }
            $n = 0
            if (-not [int]::TryParse($answer, [ref]$n) -or $n -lt 0 -or $n -gt 255) { throw "'$answer' is not a number from 0 to 255." }
            $want[$k] = $n
        }
        if ($want.Count -eq 0) { Write-Host "Nothing changed."; return }
    }

    Write-Host ""
    Write-Host "Write these down first, to undo the change later:" -ForegroundColor Yellow
    foreach ($k in $want.Keys) { Write-Host ("  {0}: {1} -> {2}   (undo: -{0} {1})" -f $k, $now[$k], $want[$k]) }
    Write-Host "Mario must not be in Violet Passage right now. Save in the game afterwards to keep the change."
    if ((Read-Host "Type yes to change them") -ne "yes") { Write-Host "Nothing changed."; return }
    foreach ($k in $want.Keys) {
        $done = [IntPtr]::Zero
        if (-not [CsMem]::WriteProcessMemory($h, [IntPtr]($base + $manager + $VALUES[$k]), [byte[]]@([byte]$want[$k]), 1, [ref]$done)) { throw "Could not write $k." }
        Write-Host ("  {0} is now {1}" -f $k, (Read-Bytes ($manager + $VALUES[$k]) 1)[0])
    }
}
finally { [void][CsMem]::CloseHandle($h) }
}

try { Invoke-Main }
catch { Write-Host ("Stopped: " + $_.Exception.Message) -ForegroundColor Red }
if (-not $NoPause) { Write-Host ""; [void](Read-Host "Press Enter to close") }
