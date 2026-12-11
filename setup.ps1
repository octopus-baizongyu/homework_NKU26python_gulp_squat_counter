param([string]$IndexUrl='https://pypi.tuna.tsinghua.edu.cn/simple')
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
if (!(Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    $pythonCandidate = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'
    if (Test-Path -LiteralPath $pythonCandidate) { & $pythonCandidate -m venv .venv }
    elseif (Get-Command py -ErrorAction SilentlyContinue) { & py -3.12 -m venv .venv }
    else { throw 'Install 64-bit Python 3.11 or 3.12 with Tcl/Tk first.' }
    if ($LASTEXITCODE -ne 0) { throw 'Cannot create Python environment.' }
}
& '.\.venv\Scripts\python.exe' -m pip install --index-url $IndexUrl -r requirements-lock.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
if (!(Test-Path -LiteralPath 'models\pose_landmarker_lite.task')) {
    & '.\.venv\Scripts\python.exe' tools\fetch_assets.py
    if ($LASTEXITCODE -ne 0) { throw 'Asset preparation failed.' }
}
& '.\.venv\Scripts\python.exe' -c "import tkinter,cv2,mediapipe,numpy,PIL; print('Environment ready')"
if ($LASTEXITCODE -ne 0) { throw 'Environment validation failed.' }
