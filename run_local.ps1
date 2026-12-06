# Native Windows PowerShell Runner (No Docker Required)
$ErrorActionPreference = "Stop"

Write-Host "=== Enterprise E-Commerce Data Intelligence Platform (Native Local Mode) ===" -ForegroundColor Cyan

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    Write-Host "Creating Python virtual environment..." -ForegroundColor Yellow
    python -m venv .venv
    .\.venv\Scripts\pip.exe install --upgrade pip
    .\.venv\Scripts\pip.exe install -r requirements.txt
}

Write-Host "1. Running 8-stage local orchestrated pipeline..." -ForegroundColor Green
.\.venv\Scripts\python.exe orchestrate_local.py

Write-Host "2. Running automated test suite..." -ForegroundColor Green
.\.venv\Scripts\python.exe -m pytest -v tests/

Write-Host "3. Launching Streamlit BI Dashboard on http://localhost:8501 ..." -ForegroundColor Green
.\.venv\Scripts\streamlit.exe run app.py
