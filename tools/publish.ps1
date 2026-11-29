# Build the site and push it to GitHub Pages.
#   .\tools\publish.ps1               site only
#   .\tools\publish.ps1 -Patchnotes   site + patch notes
param([switch]$Patchnotes)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath ([System.IO.Path]::GetDirectoryName($PSScriptRoot))
if ($Patchnotes) { python tools\build.py } else { python tools\build.py --no-patchnotes }
if ($LASTEXITCODE -ne 0) { throw 'build failed' }
git add -A
git diff --cached --quiet
if ($LASTEXITCODE -eq 0) { Write-Host 'Nothing changed.'; exit 0 }
git commit -m ("Update site " + (Get-Date -Format 'yyyy-MM-dd HH:mm'))
git push
Write-Host 'Pushed. The site updates in about a minute: https://cultccc.github.io/skyrim-dragons-souls/'
