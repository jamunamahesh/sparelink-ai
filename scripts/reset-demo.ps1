# SpareLink AI — Windows Demo Reset Script
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $Root "backend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

Set-Location $BackendDir
& $VenvPython -c "from app.database import Base, engine, SessionLocal; from app.seed import seed_database; Base.metadata.create_all(bind=engine); db = SessionLocal(); print(seed_database(db, force_reset=True)); db.close()"
Write-Host "SpareLink AI demo dataset (SL-001 + 100+ inventory items) reset successfully." -ForegroundColor Green
