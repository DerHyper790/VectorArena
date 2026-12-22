param(
    [string]$Repository = "",
    [string]$GameUrl = ""
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$ConfigDir = Join-Path $PSScriptRoot "build-config"
New-Item -ItemType Directory -Force -Path $ConfigDir | Out-Null
@{ github_repo = $Repository; game_url = $GameUrl; auto_update = $true } |
    ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $ConfigDir "launcher-config.json")
$ArgsList = @("--noconfirm", "--onefile", "--windowed", "--name", "VectorArena",
    "--add-data", "${PSScriptRoot}\assets;assets",
    "--add-data", "${ConfigDir}\launcher-config.json;.")
foreach ($Name in @("index.html","style.css","app.js","game.js","preview.js","operator.svg",
                    "weapons.json","ammo.json","cosmetics.json","version.txt")) {
    $ArgsList += @("--add-data", "${PSScriptRoot}\${Name};.")
}
$ArgsList += "launcher.py"
& python -m PyInstaller @ArgsList
if ($LASTEXITCODE -ne 0) { throw "PyInstaller konnte die EXE nicht erstellen." }
$Exe = Join-Path $PSScriptRoot "dist\VectorArena.exe"
$Hash = (Get-FileHash -Algorithm SHA256 $Exe).Hash.ToLowerInvariant()
"$Hash  VectorArena.exe" | Set-Content -Encoding ascii (Join-Path $PSScriptRoot "dist\SHA256SUMS")
Write-Output "Erstellt: $Exe"
