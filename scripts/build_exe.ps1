# Build a standalone Windows folder & NeuraXAi.exe using PyInstaller.
$ErrorActionPreference = "Stop"

$Python = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    throw "Virtual environment not found at .\.venv\. Create it and install requirements.txt first."
}

& $Python -m pip install pyinstaller
& $Python -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --name NeuraXAi `
    --add-data "web/templates;web/templates" `
    --add-data "web/static;web/static" `
    desktop.py

Write-Host "Build complete! Run: .\dist\NeuraXAi\NeuraXAi.exe"
