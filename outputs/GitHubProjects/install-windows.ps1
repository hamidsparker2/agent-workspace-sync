$ErrorActionPreference = 'Stop'

$appRoot = Join-Path $env:LOCALAPPDATA 'Agent Workspace Sync'
$source = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw 'Python 3 is required. Install it from https://www.python.org/downloads/windows/ and enable the Python launcher.'
}

New-Item -ItemType Directory -Force -Path $appRoot | Out-Null
Copy-Item -Path (Join-Path $source '*') -Destination $appRoot -Recurse -Force
Remove-Item -Path (Join-Path $appRoot '__pycache__') -Recurse -Force -ErrorAction SilentlyContinue

py -3 -m pip install --upgrade customtkinter

$launcher = Join-Path $appRoot 'Open.pyw'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $env:APPDATA 'Microsoft/Windows/Start Menu/Programs/Agent Workspace Sync.lnk'))
$pythonw = Get-Command pyw -ErrorAction SilentlyContinue
if (-not $pythonw) { $pythonw = Get-Command pythonw -ErrorAction SilentlyContinue }
if (-not $pythonw) { throw 'pythonw was not found after installing Python.' }
$shortcut.TargetPath = $pythonw.Source
$shortcut.Arguments = ('"{0}"' -f $launcher)
$shortcut.WorkingDirectory = $appRoot
$shortcut.IconLocation = (Join-Path $appRoot 'assets/github-projects-icon.ico')
$shortcut.Save()

Write-Host ''
Write-Host 'Agent Workspace Sync is installed.' -ForegroundColor Green
Write-Host 'Open it from the Start Menu, then use Account access to sign in.'
