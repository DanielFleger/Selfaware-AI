# Spielfenster einer Instanz EINMAL auf den rechten Bildschirm legen (Daniel 12.11.2026 20:26: "Ausserdem waere es wohl passender,
# wenn du das Spiel am rechten Bildschirm startest").
# Warum ein eigenes Skript: window.pos des graphicsApiReplacer (ucp-config.yml) kennt nur die Ecken des HAUPTbildschirms - gemessen
# 12.11. 20:30 mit borderlessWindow 1920x1080 und pos topRight: das Fenster lag bei x=640..2560, also links. Das Spiel laeuft mit
# hoher Rechtestufe, SetWindowPos von aussen ist gesperrt (Fehler 5); deshalb ein erhoehter Helfer wie in
# src/selfaware/tools/setup/spiel.py (Windows erhoeht auf diesem Rechner ohne Nachfrage).
# Nur Lage und Groesse: SWP_NOZORDER (die Reihenfolge der Fenster bleibt), SWP_NOACTIVATE (kein Fokus) - es schiebt nichts nach
# vorn oder hinten. Danach wird nachgemessen (GetWindowRect), nicht angenommen.
# Aufruf: powershell -ExecutionPolicy Bypass -File tools\windows\fenster_rechts.ps1 -Instanz 2
param([int]$Instanz = 2)
. "$PSScriptRoot\workspace.ps1"
. (Join-Path $SelfawareVillageStudio "werkzeug\instanz.ps1")
Add-Type -AssemblyName System.Windows.Forms
$rechts = [System.Windows.Forms.Screen]::AllScreens | Sort-Object { $_.Bounds.X } | Select-Object -Last 1
if ($rechts.Primary) { Write-Output "Kein Bildschirm rechts vom Hauptbildschirm - nichts verschoben"; exit 1 }
$b = $rechts.Bounds
$h = Get-InstanzFenster $Instanz
if ([Int64]$h -eq 0) { Write-Output "Instanz $Instanz hat kein Fenster - nichts verschoben"; exit 1 }
$hv = [Int64]$h
$helfer = @"
Add-Type @'
using System; using System.Runtime.InteropServices;
public class FensterLage { [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr nach, int x, int y, int b, int hh, uint f); }
'@
[FensterLage]::SetWindowPos([IntPtr]$hv, [IntPtr]::Zero, $($b.X), $($b.Y), $($b.Width), $($b.Height), 0x14) | Out-Null
"@
$kodiert = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($helfer))
$p = Start-Process powershell -Verb RunAs -WindowStyle Hidden -PassThru -ArgumentList '-NoProfile', '-EncodedCommand', $kodiert
[void]$p.WaitForExit(20000)
Add-Type @"
using System; using System.Runtime.InteropServices;
public struct FensterRechteck { public int L, T, R, B; }
public class FensterMessen { [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out FensterRechteck r); }
"@
$r = New-Object FensterRechteck
[void][FensterMessen]::GetWindowRect([IntPtr]$hv, [ref]$r)
$auf = ($r.L -ge $b.X) -and ($r.R -le ($b.X + $b.Width))
Write-Output ("Instanz {0}: Fenster bei x={1}..{2}, y={3}..{4} - {5}" -f $Instanz, $r.L, $r.R, $r.T, $r.B, $(if ($auf) { "rechter Bildschirm" } else { "NICHT auf dem rechten Bildschirm" }))
if (-not $auf) { exit 2 }
exit 0
