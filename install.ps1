$ErrorActionPreference = 'Stop'
$dir = Join-Path $HOME 'tg'
New-Item -ItemType Directory -Force $dir | Out-Null
$script = Join-Path $dir 'windows.py'
Invoke-WebRequest 'https://raw.githubusercontent.com/milord-x/telegram-screenshot/main/windows.py' -OutFile $script
$python = Join-Path $dir 'v\Scripts\python.exe'
$pythonw = Join-Path $dir 'v\Scripts\pythonw.exe'
if (-not (Test-Path $python)) {
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if ($launcher) {
        & $launcher.Source -m venv (Join-Path $dir 'v')
    } else {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw 'Python and Windows Package Manager are not available.' }
        Write-Host 'Installing Python...'
        & winget install --id Python.Python.3.14 --exact --source winget --scope user --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
        if ($LASTEXITCODE -ne 0) { throw 'Python installation failed.' }
        $root = Join-Path $env:LOCALAPPDATA 'Programs\Python'
        $runtime = Get-ChildItem $root -Directory -Filter 'Python314*' | ForEach-Object { Join-Path $_.FullName 'python.exe' } | Where-Object { Test-Path $_ } | Select-Object -First 1
        if (-not $runtime) { throw 'Installed Python was not found.' }
        & $runtime -m venv (Join-Path $dir 'v')
    }
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $python)) { throw 'Python venv failed.' }
}
& $python -m pip install --quiet Pillow
if ($LASTEXITCODE -ne 0) { throw 'Pillow installation failed' }
$config = Join-Path $env:APPDATA 'telegram-screenshot\config.json'
if (-not (Test-Path $config)) {
    & $python $script setup
    if ($LASTEXITCODE -ne 0) { throw 'Bot setup failed' }
}
try { $settings = Get-Content $config -Raw -Encoding UTF8 | ConvertFrom-Json } catch { throw 'Cannot read existing config.json' }
if (-not $settings.token) { throw 'Bot token missing from config.json' }
if (-not $settings.groups -or $settings.groups.Count -eq 0) {
    $group = Read-Host 'Group ID'
    & $python $script add $group
    if ($LASTEXITCODE -ne 0) { throw 'Group setup failed' }
}
$startup = [Environment]::GetFolderPath('Startup')
$link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $startup 'Screenshot.lnk'))
$link.TargetPath = $pythonw
$link.Arguments = '"' + $script + '" listen'
$link.WorkingDirectory = $dir
$link.Save()
$matching = Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^pythonw?\.exe$' -and $_.CommandLine -and $_.CommandLine.Contains($script) }
foreach ($process in $matching) { Stop-Process -Id $process.ProcessId -ErrorAction Stop }
$status = Join-Path $env:APPDATA 'telegram-screenshot\startup-status.txt'
if (Test-Path $status) { Remove-Item $status }
$running = Start-Process $pythonw -ArgumentList ('"' + $script + '" listen') -WorkingDirectory $dir -PassThru
$deadline = (Get-Date).AddSeconds(10)
while (-not (Test-Path $status) -and (Get-Date) -lt $deadline) {
    Start-Sleep -Milliseconds 200
    $running.Refresh()
    if ($running.HasExited) { throw 'Program exited before registering the hotkey.' }
}
if (-not (Test-Path $status)) { throw 'Program did not register the hotkey in time.' }
$result = (Get-Content $status -Raw).Trim()
if ($result -ne 'READY') { throw $result }
Write-Host 'Started. Hotkey: Ctrl + Alt + F8'
