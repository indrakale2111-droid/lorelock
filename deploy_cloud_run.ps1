<#
.SYNOPSIS
    Safe Google Cloud Run deployment helper for LoreLock (Single Container, Port 8080).

.NOTES
    - Does NOT silently create paid GCP projects or enable billing.
    - Enforces --max-instances=1 so InMemorySessionStore keeps session affinity on Cloud Run.
    - Reads GEMINI_API_KEY from environment without echoing it to terminal logs.
#>

param(
    [string]$ServiceName = "lorelock",
    [string]$Region = "us-central1",
    [string]$GeminiModel = "gemini-2.5-flash"
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command gcloud -ErrorAction SilentlyContinue)) {
    Write-Error "Google Cloud SDK ('gcloud') is not installed or not on PATH. Install from https://cloud.google.com/sdk/docs/install and run 'gcloud auth login'."
}

$ActiveProject = (gcloud config get-value project 2>$null).Trim()
if (-not $ActiveProject -or $ActiveProject -eq "(unset)") {
    Write-Error "No active GCP project configured. Run: gcloud config set project YOUR_PROJECT_ID"
}

if (-not $env:GEMINI_API_KEY -or $env:GEMINI_API_KEY -eq "your_gemini_api_key_here") {
    Write-Error "GEMINI_API_KEY environment variable is not set in this shell. Set `$env:GEMINI_API_KEY before deploying."
}

Write-Host "Deploying '$ServiceName' to Cloud Run in project '$ActiveProject' ($Region) with --max-instances=1..." -ForegroundColor Cyan

gcloud run deploy $ServiceName `
    --source . `
    --region $Region `
    --platform managed `
    --allow-unauthenticated `
    --port 8080 `
    --max-instances 1 `
    --memory 512Mi `
    --set-env-vars "APP_ENV=production,GEMINI_MODEL=$GeminiModel,MAX_REPAIR_ATTEMPTS=2,ALLOW_OFFLINE_LLM_FALLBACK=false,GEMINI_API_KEY=$($env:GEMINI_API_KEY)"
