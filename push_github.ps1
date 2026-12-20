Write-Host ""
Write-Host "=== LORELOCK 1-STEP GITHUB PUSH ===" -ForegroundColor Cyan
Write-Host "1. Open https://github.com/new in your browser" -ForegroundColor Yellow
Write-Host "2. Name the repository: lorelock  -> click 'Create repository'" -ForegroundColor Yellow
Write-Host "3. Copy the https://github.com/.../lorelock.git URL from GitHub and paste it below:" -ForegroundColor Yellow
Write-Host ""

$RepoUrl = (Read-Host "Paste your GitHub repo URL here").Trim()

if (-not $RepoUrl -or $RepoUrl -match "YOUR_USERNAME|PASTE_YOUR") {
    Write-Host "Please paste your actual GitHub URL from https://github.com/new (not the example text)." -ForegroundColor Red
    exit 1
}

git remote remove origin 2>$null
git remote add origin $RepoUrl
git branch -M main
git push -u origin main
