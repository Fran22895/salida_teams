$ErrorActionPreference = 'Stop'
$exe = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'dist-v3\NubeNinja\NubeNinja.exe')).Path
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
$path = Join-Path $desktop 'Nube Ninja.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($path)
if (Test-Path -LiteralPath $path) {
    $previous = @($exe, (Join-Path $PSScriptRoot 'dist\NubeNinja\NubeNinja.exe'),
        (Join-Path $PSScriptRoot 'dist-v2\NubeNinja\NubeNinja.exe'))
    if ($shortcut.TargetPath -notin $previous) {
        throw "El acceso directo existente apunta a otro programa: $($shortcut.TargetPath)"
    }
}
$shortcut.TargetPath = $exe
$shortcut.WorkingDirectory = Split-Path -Parent $exe
$shortcut.IconLocation = "$exe,0"
$shortcut.Description = 'Nube Ninja — efectos de webcam'
$shortcut.Save()
Write-Host "Acceso directo creado en $path"
