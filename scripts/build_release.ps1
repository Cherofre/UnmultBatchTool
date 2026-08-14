[CmdletBinding()]
param(
    [switch]$AllowDirty,
    [switch]$SkipTests,
    [switch]$SkipVenv,
    [switch]$GuiSmoke
)

$ErrorActionPreference = "Stop"
$utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location -LiteralPath $RepoRoot

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)][string]$Executable,
        [Parameter(Mandatory = $false)][string[]]$Arguments = @()
    )

    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "命令失败（$LASTEXITCODE）：$Executable $($Arguments -join ' ')"
    }
}

function Assert-InRepository {
    param([Parameter(Mandatory = $true)][string]$Path)

    $root = [System.IO.Path]::GetFullPath($RepoRoot).TrimEnd("\") + "\"
    $full = [System.IO.Path]::GetFullPath($Path)
    if (-not $full.StartsWith($root, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "拒绝操作仓库目录之外的路径：$full"
    }
}

function Remove-SafeDirectory {
    param([Parameter(Mandatory = $true)][string]$Path)

    Assert-InRepository $Path
    if (Test-Path -LiteralPath $Path) {
        Remove-Item -LiteralPath $Path -Recurse -Force
    }
}

$versionMatch = Select-String -LiteralPath (Join-Path $RepoRoot "unmult_tool.py") `
    -Pattern '^APP_VERSION\s*=\s*["'']([^"'']+)["'']' | Select-Object -First 1
if ($null -eq $versionMatch) {
    throw "无法从 unmult_tool.py 读取 APP_VERSION。"
}
$Version = $versionMatch.Matches.Groups[1].Value
if ($Version -notmatch '^\d+\.\d+\.\d+$') {
    throw "APP_VERSION 不是稳定的三段式版本号：$Version"
}
$Tag = "v$Version"

$gitStatus = @(git status --porcelain)
if ($gitStatus.Count -gt 0 -and -not $AllowDirty) {
    throw "工作树不是干净状态。提交/清理后再发布，或显式使用 -AllowDirty 做本地候选包。"
}
$Commit = (git rev-parse HEAD).Trim()
$DirtyMarker = if ($gitStatus.Count -gt 0) { "dirty" } else { "clean" }

$basePythonCommand = Get-Command python -ErrorAction Stop
$BasePython = $basePythonCommand.Source
$VenvRoot = Join-Path $RepoRoot "build\release-venv"
$VenvPython = Join-Path $VenvRoot "Scripts\python.exe"
$ReleaseParent = Join-Path $RepoRoot "dist\release"
$ReleaseRoot = Join-Path $ReleaseParent $Tag
$WorkRoot = Join-Path $RepoRoot "build\release\$Tag"
$SpecRoot = Join-Path $WorkRoot "spec"
$VersionInfoPath = Join-Path $WorkRoot "version_info.txt"
$SmokeRoot = Join-Path $WorkRoot "smoke"
$ExePath = Join-Path $ReleaseRoot "UnmultBatchTool.exe"
$ExeAssetPath = Join-Path $ReleaseParent "UnmultBatchTool-$Tag-win-x64.exe"
$ZipPath = Join-Path $ReleaseParent "UnmultBatchTool-$Tag-win-x64.zip"
$ParentChecksumsPath = Join-Path $ReleaseParent "SHA256SUMS-$Tag.txt"

foreach ($path in @($VenvRoot, $ReleaseRoot, $WorkRoot)) {
    Assert-InRepository $path
}

if (-not (Test-Path -LiteralPath $VenvPython)) {
    Write-Host "创建隔离发布环境：$VenvRoot"
    Invoke-Checked $BasePython @("-m", "venv", $VenvRoot)
}

if (-not $SkipVenv) {
    Invoke-Checked $VenvPython @(
        "-m", "pip", "install", "--disable-pip-version-check", "--upgrade",
        "-r", (Join-Path $RepoRoot "requirements-build.txt")
    )
}

Invoke-Checked $VenvPython @("-m", "pip", "check")
if (-not $SkipTests) {
    Invoke-Checked $VenvPython @("-B", "-m", "unittest", "-v", "tests.test_unmult_tool")
}
Invoke-Checked $VenvPython @("-m", "py_compile", "unmult_tool.py")

Remove-SafeDirectory $ReleaseRoot
Remove-SafeDirectory $WorkRoot
New-Item -ItemType Directory -Force -Path $ReleaseRoot, $WorkRoot, $SpecRoot | Out-Null

$versionParts = $Version.Split('.') | ForEach-Object { [int]$_ }
$versionInfo = @"
# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=($($versionParts[0]), $($versionParts[1]), $($versionParts[2]), 0),
    prodvers=($($versionParts[0]), $($versionParts[1]), $($versionParts[2]), 0),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '080404B0',
        [
          StringStruct('CompanyName', 'Cherofre'),
          StringStruct('FileDescription', '透明批处理工具'),
          StringStruct('FileVersion', '$Version'),
          StringStruct('InternalName', 'UnmultBatchTool'),
          StringStruct('OriginalFilename', 'UnmultBatchTool.exe'),
          StringStruct('ProductName', '透明批处理工具'),
          StringStruct('ProductVersion', '$Version')
        ]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])
  ]
)
"@
[System.IO.File]::WriteAllText($VersionInfoPath, $versionInfo, $utf8)

$logoPath = Join-Path $RepoRoot "assets\app-logo.png"
$dataSpec = "$logoPath;assets"
$pyinstallerArgs = @(
    "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
    "--name", "UnmultBatchTool",
    "--icon", $logoPath,
    "--add-data", $dataSpec,
    "--hidden-import", "tkinterdnd2",
    "--noupx",
    "--version-file", $VersionInfoPath,
    "--distpath", $ReleaseRoot,
    "--workpath", $WorkRoot,
    "--specpath", $SpecRoot,
    (Join-Path $RepoRoot "unmult_tool.py")
)
Invoke-Checked $VenvPython $pyinstallerArgs

if (-not (Test-Path -LiteralPath $ExePath)) {
    throw "PyInstaller 没有生成预期文件：$ExePath"
}

$archiveListing = (& $VenvPython -m PyInstaller.utils.cliutils.archive_viewer -l $ExePath 2>&1) -join "`n"
if ($archiveListing -notmatch '(?i)assets[\\/]+app-logo\.png') {
    throw "发布 exe 没有包含 assets/app-logo.png。"
}
if ($archiveListing -notmatch '(?i)tkinterdnd2[\\/]+tkdnd[\\/]+win-x64[\\/]+libtkdnd') {
    throw "发布 exe 没有包含当前 Windows x64 的 tkdnd 二进制。"
}
if ($archiveListing -match '(?i)tkinterdnd2[\\/]+tkdnd[\\/]+(linux|osx|win-x86|win-arm64)[\\/]') {
    throw "发布 exe 意外包含其它平台的 tkdnd 文件，请检查 PyInstaller 参数。"
}

$releaseNotesPath = Join-Path $RepoRoot "docs\releases\$Tag.md"
if (-not (Test-Path -LiteralPath $releaseNotesPath)) {
    throw "缺少发布说明：$releaseNotesPath"
}
Copy-Item -LiteralPath (Join-Path $RepoRoot "README.md") -Destination (Join-Path $ReleaseRoot "README.md") -Force
Copy-Item -LiteralPath $releaseNotesPath -Destination (Join-Path $ReleaseRoot "RELEASE_NOTES.md") -Force

$projectLicensePath = Join-Path $RepoRoot "LICENSE"
if (-not (Test-Path -LiteralPath $projectLicensePath)) {
    throw "缺少项目许可证文件：LICENSE"
}
Copy-Item -LiteralPath $projectLicensePath -Destination (Join-Path $ReleaseRoot "LICENSE") -Force

$licenseRoot = Join-Path $ReleaseRoot "licenses"
$licenseScriptPath = Join-Path $WorkRoot "collect_licenses.py"
$licenseScript = @'
from importlib.metadata import distribution
from pathlib import Path
import shutil
import sys

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
summary = []
for package_name in ("Pillow", "tkinterdnd2", "PyInstaller"):
    dist = distribution(package_name)
    package_dir = out / f"{package_name}-{dist.version}"
    package_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    for entry in dist.files or ():
        lowered = str(entry).lower()
        if not any(token in lowered for token in ("license", "copying", "notice")):
            continue
        source = dist.locate_file(entry)
        if not source.is_file():
            continue
        target = package_dir / Path(entry).name
        if target.exists():
            target = package_dir / f"{copied}_{Path(entry).name}"
        shutil.copy2(source, target)
        copied += 1
    summary.append(f"- {package_name} {dist.version}: {copied} license/notice file(s)")

(out.parent / "THIRD_PARTY_NOTICES.txt").write_text(
    "UnmultBatchTool third-party notices\n\n"
    "The following runtime/build components are included or used to produce the Windows package.\n"
    + "\n".join(summary)
    + "\n\nFull texts are under the licenses/ directory.\n",
    encoding="utf-8",
)
'@
[System.IO.File]::WriteAllText($licenseScriptPath, $licenseScript, $utf8)
Invoke-Checked $VenvPython @($licenseScriptPath, $licenseRoot)

$exeHash = (Get-FileHash -LiteralPath $ExePath -Algorithm SHA256).Hash.ToLowerInvariant()
$packageChecksumsPath = Join-Path $ReleaseRoot "SHA256SUMS.txt"
[System.IO.File]::WriteAllText(
    $packageChecksumsPath,
    "$exeHash  UnmultBatchTool.exe`n",
    $utf8
)

$pythonVersion = (& $VenvPython --version 2>&1).Trim()
$pyinstallerVersion = (& $VenvPython -c "import PyInstaller; print(PyInstaller.__version__)").Trim()
$pillowVersion = (& $VenvPython -c "from PIL import __version__; print(__version__)").Trim()
$dndVersion = (& $VenvPython -c "from importlib.metadata import version; print(version('tkinterdnd2'))").Trim()
$signatureStatus = (Get-AuthenticodeSignature -LiteralPath $ExePath).Status
$buildInfo = @"
UnmultBatchTool release candidate
Version: $Version
Target tag: $Tag
Git commit: $Commit
Git tree: $DirtyMarker
Built UTC: $([DateTime]::UtcNow.ToString('o'))
Platform: $([System.Runtime.InteropServices.RuntimeInformation]::OSDescription)
Architecture: $([System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture)
Python: $pythonVersion
Pillow: $pillowVersion
tkinterdnd2: $dndVersion
PyInstaller: $pyinstallerVersion
Authenticode: $signatureStatus
SHA-256: $exeHash
"@
[System.IO.File]::WriteAllText((Join-Path $ReleaseRoot "BUILD-INFO.txt"), $buildInfo, $utf8)

New-Item -ItemType Directory -Force -Path $SmokeRoot | Out-Null
$smokeInput = Join-Path $SmokeRoot "logo.png"
$smokeOutput = Join-Path $SmokeRoot "output"
Copy-Item -LiteralPath $logoPath -Destination $smokeInput -Force
$cliProcess = Start-Process -FilePath $ExePath `
    -ArgumentList @("`"$smokeInput`"", "-o", "`"$smokeOutput`"") `
    -Wait -PassThru -WindowStyle Hidden
if ($cliProcess.ExitCode -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $smokeOutput "logo_unmult.png"))) {
    throw "打包 exe CLI 冒烟失败。"
}

if ($GuiSmoke) {
    $guiProcess = Start-Process -FilePath $ExePath -ArgumentList "--gui" -PassThru
    Start-Sleep -Seconds 3
    $guiProcess.Refresh()
    if ($guiProcess.HasExited) {
        throw "打包 exe GUI 启动后提前退出，退出码：$($guiProcess.ExitCode)"
    }
    Stop-Process -Id $guiProcess.Id -Force -ErrorAction SilentlyContinue
    Get-Process -Name "UnmultBatchTool" -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $ExePath } |
        Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 500
}

if (Test-Path -LiteralPath $ExeAssetPath) {
    Remove-Item -LiteralPath $ExeAssetPath -Force
}
Copy-Item -LiteralPath $ExePath -Destination $ExeAssetPath -Force

if (Test-Path -LiteralPath $ZipPath) {
    Remove-Item -LiteralPath $ZipPath -Force
}
Compress-Archive -Path (Join-Path $ReleaseRoot "*") -DestinationPath $ZipPath -CompressionLevel Optimal

$assetHash = (Get-FileHash -LiteralPath $ExeAssetPath -Algorithm SHA256).Hash.ToLowerInvariant()
$zipHash = (Get-FileHash -LiteralPath $ZipPath -Algorithm SHA256).Hash.ToLowerInvariant()
$parentChecksums = @(
    "$assetHash  $(Split-Path -Leaf $ExeAssetPath)",
    "$zipHash  $(Split-Path -Leaf $ZipPath)"
) -join "`n"
[System.IO.File]::WriteAllText($ParentChecksumsPath, "$parentChecksums`n", $utf8)

Write-Host ""
Write-Host "发布候选包已生成：" -ForegroundColor Green
Write-Host "  exe:      $ExeAssetPath"
Write-Host "  zip:      $ZipPath"
Write-Host "  checksums:$ParentChecksumsPath"
Write-Host "  sha256:   $assetHash"
Write-Host ""
Write-Host "未签名发布方案已确认，项目许可证已确认为 MIT（已随包附带 LICENSE）。上传前仍需：在获得远端操作授权后合并分支、创建 $Tag、上传 exe、zip、SHA256SUMS-$Tag.txt。" -ForegroundColor Yellow
