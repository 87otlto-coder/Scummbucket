<#
.SYNOPSIS
    Installs, starts and uninstalls a ScummBucket setup program on a clean machine (CI).
.DESCRIPTION
    1. Silent per-user install into a new temporary folder.
    2. Checks the programs, Start menu shortcut and the Windows uninstall entry (version).
    3. Runs the installed scummbucket-cli.exe --version and self-check.
    4. Starts the installed Workbench with a temporary settings file, checks it is still running
       after 20 seconds with no error log, then closes it.
    5. Silent uninstall; checks the files, shortcut and uninstall entry are gone and that
       the uninstaller leaves %LOCALAPPDATA%\ScummBucket (user settings) exactly as it was.
    Refuses to run where ScummBucket is already installed, because the test install would replace
    that installation. Reads no game files.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)] [string] $Setup,
    [Parameter(Mandatory = $true)] [string] $Version,
    [switch] $CheckSyntax
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ($CheckSyntax) { Write-Output 'Installer test script parsed successfully (nothing installed).'; return }

$appId = '{2C9E5525-A625-4256-B4B3-705A2B9E586A}_is1'
$uninstallKeys = @("HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$appId",
                   "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$appId",
                   "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\$appId")
if ($uninstallKeys | Where-Object { Test-Path $_ }) {
    throw 'ScummBucket is already installed on this machine; this test would replace it. Run it on a clean machine (CI).'
}

$Setup = (Resolve-Path $Setup).Path
$root = Join-Path ([IO.Path]::GetTempPath()) ("ScummBucket-install-test-" + [guid]::NewGuid().ToString('N'))
$dir = Join-Path $root 'app'
$settings = Join-Path $root 'settings\workbench.json'
$userData = Join-Path $env:LOCALAPPDATA 'ScummBucket'
$shortcut = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\ScummBucket.lnk'
New-Item -ItemType Directory -Force -Path $root | Out-Null

function Assert-That([bool] $Condition, [string] $Message) {
    if (-not $Condition) { throw "FAILED: $Message" }
    Write-Output "ok   $Message"
}

$install = Start-Process -FilePath $Setup -Wait -PassThru -ArgumentList @(
    '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CURRENTUSER', "/DIR=`"$dir`"", "/LOG=`"$root\install.log`"")
Assert-That ($install.ExitCode -eq 0) "setup exited with 0 (got $($install.ExitCode))"
foreach ($file in 'ScummBucket.exe', 'scummbucket-cli.exe', 'unins000.exe', 'BUILD-INFO.json', 'CHANGELOG.md', '_internal') {
    Assert-That (Test-Path (Join-Path $dir $file)) "installed $file"
}
Assert-That (Test-Path $shortcut) 'Start menu shortcut created'
$entry = Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$appId"
Assert-That ($entry.DisplayVersion -eq $Version) "uninstall entry shows version $Version (got $($entry.DisplayVersion))"

$shown = (& (Join-Path $dir 'scummbucket-cli.exe') --version).Trim()
Assert-That ($shown -eq "ScummBucket $Version") "installed CLI reports '$shown'"
& (Join-Path $dir 'scummbucket-cli.exe') self-check
Assert-That ($LASTEXITCODE -eq 0) 'installed self-check passed'

$workbench = Start-Process -FilePath (Join-Path $dir 'ScummBucket.exe') -PassThru -ArgumentList @('--settings', "`"$settings`"")
Start-Sleep -Seconds 20
$errors = [IO.Path]::ChangeExtension($settings, '.errors.log')
$running = -not $workbench.HasExited
if (Test-Path $errors) { Get-Content $errors | Write-Output }
if ($running) { Stop-Process -Id $workbench.Id -Force; $workbench.WaitForExit() }
Assert-That $running "Workbench still running after 20 seconds (exit code $(if (-not $running) { $workbench.ExitCode }))"
Assert-That (-not (Test-Path $errors)) 'Workbench wrote no error log'

$userDataBefore = if (Test-Path $userData) { @(Get-ChildItem $userData -Recurse -Force | ForEach-Object FullName) } else { $null }
$uninstaller = Start-Process -FilePath (Join-Path $dir 'unins000.exe') -Wait -PassThru -ArgumentList @(
    '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/LOG=`"$root\uninstall.log`"")
Assert-That ($uninstaller.ExitCode -eq 0) "uninstaller exited with 0 (got $($uninstaller.ExitCode))"
# The uninstaller hands over to a copy of itself in %TEMP%; wait for it to finish.
for ($i = 0; $i -lt 60 -and (Test-Path (Join-Path $dir 'ScummBucket.exe')); $i++) { Start-Sleep -Seconds 1 }
Start-Sleep -Seconds 2
Assert-That (-not (Test-Path (Join-Path $dir 'ScummBucket.exe'))) 'programs removed'
Assert-That (-not (Test-Path (Join-Path $dir '_internal'))) 'bundled libraries removed'
Assert-That (-not (Test-Path $shortcut)) 'Start menu shortcut removed'
Assert-That (-not (Test-Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$appId")) 'uninstall entry removed'
$userDataAfter = if (Test-Path $userData) { @(Get-ChildItem $userData -Recurse -Force | ForEach-Object FullName) } else { $null }
Assert-That ((($userDataBefore -join '|') -eq ($userDataAfter -join '|'))) "user settings folder $userData unchanged"
Write-Output "Installer test passed for ScummBucket $Version."
