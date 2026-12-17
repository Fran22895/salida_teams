$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el entorno virtual.' }
}
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'No se pudieron instalar las dependencias.' }
& $python make_icon.py
if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el icono.' }
& $python -m PyInstaller --noconfirm --clean --onedir --windowed --name NubeNinja `
    --distpath dist-v3 --workpath build-v3 `
    --icon icon.ico --add-data 'icon.ico;.' --add-data 'models;models' `
    --collect-binaries mediapipe --collect-data mediapipe app.py
if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el ejecutable.' }
Write-Host 'Ejecutable disponible en dist-v3\NubeNinja\NubeNinja.exe'
