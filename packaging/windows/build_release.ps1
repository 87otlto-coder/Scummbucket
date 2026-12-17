<#
.SYNOPSIS
    Builds the versioned ScummBucket Windows release ZIP from a clean checkout.
.DESCRIPTION
    1. Refuses a checkout with uncommitted changes (unless -AllowDirty, which marks the build).
    2. Reads the version from scummbucket/__init__.py, the only place it is written.
    3. Creates a fresh build environment and installs the hash-pinned toolchain
       (packaging/windows/requirements-build.txt).
    4. Runs the synthetic unit tests with that environment (unless -SkipTests).
    5. Freezes the Workbench and CLI with PyInstaller (packaging/windows/scummbucket.spec).
    6. package_release.py refuses any game data, runs the frozen CLI's --version and
       self-check, writes BUILD-INFO.json, the ZIP and its .sha256 file.
    Reads no game files. Nothing is uploaded or published. An existing ZIP is never overwritten.
.EXAMPLE
    pwsh -File packaging\windows\build_release.ps1
    pwsh -File packaging\windows\build_release.ps1 -OutputDir F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\releases
#>
[CmdletBinding()]
param(
    [string] $OutputDir,
    [string] $Python = 'python',
    [switch] $SkipTests,
    [switch] $AllowDirty,
    [switch] $CheckSyntax
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ($CheckSyntax) {
    Write-Output 'Release build script parsed successfully (nothing built).'
    return
}

function Invoke-Checked {
    param([string] $What, [scriptblock] $Command)
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$What failed (exit $LASTEXITCODE)." }
}

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if (-not $OutputDir) { $OutputDir = Join-Path $RepoRoot 'dist' }
$OutputDir = [IO.Path]::GetFullPath($OutputDir)

Push-Location $RepoRoot
try {
    $dirty = (& git status --porcelain --untracked-files=no)
    if ($LASTEXITCODE -ne 0) { throw 'git status failed: build from a git checkout.' }
    $commit = (& git rev-parse HEAD).Trim()
    if ($dirty) {
        if (-not $AllowDirty) { throw "The checkout has uncommitted changes; commit them or pass -AllowDirty.`n$($dirty -join "`n")" }
        $commit = "$commit-dirty"
    }
    $commitTime = [int64](& git show -s --format=%ct HEAD).Trim()

    # No embedded double quotes: Windows PowerShell 5.1 strips them when calling native programs.
    $version = (& $Python -B -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import scummbucket; print(scummbucket.__version__)' $RepoRoot).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $version) { throw 'Could not read scummbucket.__version__.' }
    if ($version -notmatch '^(\d+)\.(\d+)\.(\d+)((a|b|rc)\d+)?$') {
        throw "Version '$version' is not X.Y.Z or X.Y.Z(a|b|rc)N (docs/RELEASING.md)."
    }
    $numbers = "$($Matches[1]), $($Matches[2]), $($Matches[3]), 0"
    $zip = Join-Path $OutputDir "ScummBucket-$version-windows-x64.zip"
    if (Test-Path $zip) { throw "$zip already exists; nothing was overwritten." }

    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $work = Join-Path $OutputDir "build-$version-$stamp"
    New-Item -ItemType Directory -Force -Path $work | Out-Null
    Write-Output "ScummBucket $version from $commit; working folder $work"

    $venv = Join-Path $work 'venv'
    Invoke-Checked 'Creating the build environment' { & $Python -m venv $venv }
    $py = Join-Path $venv 'Scripts\python.exe'
    if (-not (Test-Path $py)) { $py = Join-Path $venv 'bin/python' }
    $requirements = Join-Path $PSScriptRoot 'requirements-build.txt'
    Invoke-Checked 'Installing the pinned toolchain' {
        & $py -m pip install --disable-pip-version-check --require-hashes -r $requirements
    }

    if (-not $SkipTests) {
        Invoke-Checked 'Unit tests' { & $py -B -m unittest discover -s tests }
    }

    $toolchain = Join-Path $work 'toolchain.json'
    $listed = (& $py -m pip list --disable-pip-version-check --format=json)
    if ($LASTEXITCODE -ne 0) { throw 'pip list failed.' }
    [IO.File]::WriteAllText($toolchain, ($listed -join "`n"), (New-Object Text.UTF8Encoding $false))

    $versionFile = Join-Path $work 'file_version_info.txt'
    $resource = @"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($numbers), prodvers=($numbers), mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'ScummBucket'),
      StringStruct('FileDescription', 'ScummBucket Workbench'),
      StringStruct('FileVersion', '$version'),
      StringStruct('ProductName', 'ScummBucket'),
      StringStruct('ProductVersion', '$version'),
      StringStruct('Comments', 'Source commit $commit')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"@
    [IO.File]::WriteAllText($versionFile, $resource, (New-Object Text.UTF8Encoding $false))

    $env:SCUMMBUCKET_VERSION_FILE = $versionFile
    $env:SOURCE_DATE_EPOCH = "$commitTime"
    $env:PYTHONHASHSEED = '0'
    $frozen = Join-Path $work 'frozen'
    Invoke-Checked 'PyInstaller' {
        & $py -m PyInstaller --noconfirm --clean --distpath $frozen --workpath (Join-Path $work 'pyinstaller') `
            (Join-Path $PSScriptRoot 'scummbucket.spec')
    }

    Invoke-Checked 'Checking and packaging the release' {
        & $py -B -I (Join-Path $PSScriptRoot 'package_release.py') `
            --folder (Join-Path $frozen 'ScummBucket') --version $version --commit $commit `
            --commit-time $commitTime --toolchain $toolchain --output-dir $OutputDir `
            --notes (Join-Path $RepoRoot 'CHANGELOG.md') (Join-Path $PSScriptRoot 'README-RELEASE.txt')
    }
    Write-Output "Release ready: $zip"
}
finally {
    Pop-Location
    Remove-Item Env:SCUMMBUCKET_VERSION_FILE, Env:SOURCE_DATE_EPOCH, Env:PYTHONHASHSEED -ErrorAction SilentlyContinue
}
