param([string]$Message = "Spiel-Patch")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$Unstaged = git status --porcelain
if ($Unstaged | Where-Object { $_ -match '^\?\?|^.[MADR]' }) {
    throw "Bitte alle gewünschten Änderungen zuerst mit git add vormerken."
}
$Version = (Get-Content version.txt -Raw).Trim()
if ($Version -notmatch '^(\d+)\.(\d+)\.(\d+)$') { throw "Ungültige Version." }
$Next = "$($Matches[1]).$($Matches[2]).$([int]$Matches[3]+1)"
Set-Content -Encoding ascii version.txt $Next
git add version.txt
if ($LASTEXITCODE -ne 0) { throw "git add fehlgeschlagen." }
git commit -m "$Message ($Next)"
if ($LASTEXITCODE -ne 0) { throw "Commit fehlgeschlagen." }
git push origin main
if ($LASTEXITCODE -ne 0) { throw "Push fehlgeschlagen." }
