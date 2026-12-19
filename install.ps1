#Requires -Version 5.1
[CmdletBinding()]
param([string] $InstallDir)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

function Select-ElecareFolder {
    $defaultPath = Join-Path $env:LOCALAPPDATA 'Elecare'
    Write-Host "Thư mục mặc định là $defaultPath"
    $path = (Read-Host 'Nhập thư mục cài đặt, nhấn Enter để dùng mặc định hoặc gõ ? để chọn bằng chuột').Trim().Trim('"')
    if (!$path) { return $defaultPath }
    if ($path -ne '?') { return $path }

    Add-Type -AssemblyName System.Windows.Forms
    $picker = New-Object System.Windows.Forms.FolderBrowserDialog
    $picker.Description = 'Chọn nơi tạo thư mục Elecare'
    try {
        if ($picker.ShowDialog() -ne 'OK') { return }
        if ((Split-Path -Leaf $picker.SelectedPath) -eq 'Elecare') { return $picker.SelectedPath }
        return Join-Path $picker.SelectedPath 'Elecare'
    } finally {
        $picker.Dispose()
    }
}

function Install-Prerequisite($Name, $Url, $Sha256, $Arguments) {
    Write-Host "Đang tải và kiểm tra $Name..."
    $file = Join-Path $tempDir ($Name + '.exe')
    Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $file
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $Sha256) {
        throw "Sai mã SHA-256 của bộ cài $Name. Hãy thử tải lại."
    }
    Write-Host "Đang cài $Name..."
    $process = Start-Process -FilePath $file -ArgumentList $Arguments -Wait -PassThru
    if ($process.ExitCode -eq 3010) {
        Write-Warning 'Windows yêu cầu khởi động lại để hoàn tất cài đặt.'
    } elseif ($process.ExitCode -ne 0) {
        throw "Cài $Name thất bại (mã $($process.ExitCode))."
    }
}

function Find-Python312 {
    # JSON keeps non-ASCII Windows profile paths intact across the native command boundary.
    $probe = "import sys,struct,json,venv,ensurepip,ssl; assert sys.implementation.name=='cpython' and sys.version_info[:2]==(3,12) and struct.calcsize('P')==8; print(json.dumps(sys.executable))"
    $paths = @(
        "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
        "$env:ProgramFiles\Python312\python.exe"
        foreach ($root in 'HKCU:', 'HKLM:') {
            $key = Get-Item "$root\SOFTWARE\Python\PythonCore\3.12\InstallPath" -ErrorAction SilentlyContinue
            if ($key) { $key.GetValue('ExecutablePath') }
        }
        (Get-Command python.exe, python3.exe, py.exe -All -ErrorAction SilentlyContinue).Source
    )
    foreach ($path in $paths) {
        if (!$path -or !(Test-Path -LiteralPath $path -PathType Leaf)) { continue }
        $options = @()
        if ((Split-Path -Leaf $path) -eq 'py.exe') {
            $options = @('-3.12')
        } elseif ($path -like '*\Microsoft\WindowsApps\python*.exe') {
            continue # Avoid opening the Store stub on machines without Python.
        }
        try {
            $result = & $path @options -I -c $probe 2>$null
            if ($LASTEXITCODE -eq 0) { return ConvertFrom-Json -InputObject $result }
        } catch { continue }
    }
}

function Test-VisualRuntime {
    $system = [Environment]::SystemDirectory
    foreach ($dll in 'msvcp140.dll', 'msvcp140_1.dll', 'vcruntime140.dll', 'vcruntime140_1.dll') {
        if (!(Test-Path -LiteralPath (Join-Path $system $dll))) { return $false }
    }
    return $true
}

function Find-Tesseract {
    $paths = @(
        $env:ELECARE_TESSERACT
        "$env:ProgramFiles\Tesseract-OCR\tesseract.exe"
        "$env:LOCALAPPDATA\Tesseract-OCR\tesseract.exe"
        "$env:LOCALAPPDATA\Programs\Tesseract-OCR\tesseract.exe"
        foreach ($entry in $ocrRegistry) {
            if ($entry.InstallDir) { Join-Path $entry.InstallDir 'tesseract.exe' }
            if ($entry.Path) { Join-Path $entry.Path 'tesseract.exe' }
        }
        (Get-Command tesseract.exe -All -ErrorAction SilentlyContinue).Source
    )
    $compatible = $null
    foreach ($path in $paths) {
        if (!$path -or !(Test-Path -LiteralPath $path -PathType Leaf)) { continue }
        try {
            $version = & $path --version 2>$null
            if ($LASTEXITCODE -ne 0) { continue }
            $fullPath = (Get-Item -LiteralPath $path).FullName
            if ($version -match '^tesseract v?5\.') { return $fullPath }
            # tessdata_fast also supports the LSTM engine in Tesseract 4.1.
            if ($version -match '^tesseract v?4\.[1-9]') { $compatible = $fullPath }
        } catch { continue }
    }
    return $compatible
}

if (![Environment]::Is64BitProcess) { throw 'Hãy chạy trình cài bằng PowerShell 64 bit trên Windows x64.' }
if (!$InstallDir) { $InstallDir = Select-ElecareFolder }
if (!$InstallDir) { return }
$InstallDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($InstallDir)
if ($InstallDir -eq [IO.Path]::GetPathRoot($InstallDir)) {
    $InstallDir = Join-Path $InstallDir 'Elecare'
}
$InstallDir = $InstallDir.TrimEnd('\', '/')
if (Test-Path -LiteralPath $InstallDir -PathType Leaf) {
    throw "Đích đã chọn là một tệp. Hãy chọn thư mục cài Elecare."
}
Write-Host "Đang chuẩn bị Elecare tại $InstallDir"

$tempDir = Join-Path ([IO.Path]::GetTempPath()) ('Elecare-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($tempDir)
try {
    # SHA-256 values from the corresponding Microsoft winget-pkgs installer manifests.
    $python = Find-Python312
    if (!$python) {
        Install-Prerequisite 'Python-3.12.10' `
            'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' `
            '67B5635E80EA51072B87941312D00EC8927C4DB9BA18938F7AD2D27B328B95FB' `
            '/quiet InstallAllUsers=0 Include_launcher=0 Include_test=0 Include_pip=1 PrependPath=0'
        $python = Find-Python312
        if (!$python) { throw 'Cần Python 3.12 x64 có venv và pip để chạy Elecare.' }
    }
    Write-Host "Python 3.12 x64 — $python"
    if (!(Test-VisualRuntime)) {
        Install-Prerequisite 'VC-Redist-x64' `
            'https://download.visualstudio.microsoft.com/download/pr/78d061c5-9ef3-42ab-98ed-3309d1095dc4/9C02C9ED120F671B900E6B9471D890E3B2414117A7E53F4AE2E855466FA2B7C9/VC_redist.x64.exe' `
            '9C02C9ED120F671B900E6B9471D890E3B2414117A7E53F4AE2E855466FA2B7C9' `
            '/install /quiet /norestart'
        if (!(Test-VisualRuntime)) { throw 'Hãy khởi động lại Windows rồi chạy lại để kiểm tra Visual C++.' }
    }
    Write-Host 'Đã kiểm tra Visual C++ x64.'
    $ocrKeys = 'HKCU:\SOFTWARE\Tesseract-OCR', 'HKLM:\SOFTWARE\Tesseract-OCR'
    $ocrRegistry = Get-ItemProperty -Path $ocrKeys -ErrorAction SilentlyContinue
    $ocr = Find-Tesseract
    if (!$ocr) {
        # The vendor's /S switch can silently uninstall a registered older copy.
        if ($ocrRegistry.CurrentVersion) {
            throw 'Windows đã đăng ký Tesseract nhưng không chạy được bản 5. Hãy kiểm tra đường dẫn Tesseract 5 trong PATH rồi chạy lại.'
        }
        Install-Prerequisite 'Tesseract-5.5.3' `
            'https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe' `
            'BEE9E3434BD94FD65387D9BE28CD467A41F61B1275383B55B0F59A1331270AE4' `
            '/S /CurrentUser'
        $ocrRegistry = Get-ItemProperty -Path $ocrKeys -ErrorAction SilentlyContinue
        $ocr = Find-Tesseract
        if (!$ocr) { throw 'Hãy kiểm tra bộ cài Tesseract OCR 5 và chạy lại.' }
    }
    Write-Host "Tesseract OCR — $ocr"
    $env:ELECARE_TESSERACT = $ocr
    $env:PATH = (Split-Path -Parent $ocr) + ';' + $env:PATH
    $manager = Join-Path $tempDir 'manager.py'
    Invoke-WebRequest -UseBasicParsing -Uri 'https://raw.githubusercontent.com/phamthaiquang/elecare/main/manager.py' -OutFile $manager
    & $python -I $manager install $InstallDir
    if ($LASTEXITCODE -ne 0) { throw "Cài Elecare thất bại (mã $LASTEXITCODE)." }
    $launcher = Join-Path $InstallDir 'Elecare.cmd'
    if (!(Test-Path -LiteralPath $launcher -PathType Leaf)) { throw "Thiếu tệp $launcher." }
    try {
        $desktop = [Environment]::GetFolderPath('DesktopDirectory')
        $shell = New-Object -ComObject WScript.Shell
        $shortcut = $shell.CreateShortcut((Join-Path $desktop 'Elecare.lnk'))
        $shortcut.TargetPath = $launcher
        $shortcut.WorkingDirectory = $InstallDir
        $shortcut.Save()
    } catch {
        Write-Warning "Bạn có thể mở ứng dụng từ $launcher."
    }
    Write-Host "Đã cài Elecare. Lần sau hãy mở $launcher."
    Start-Process -FilePath $launcher -WorkingDirectory $InstallDir
} finally {
    Remove-Item -LiteralPath $tempDir -Recurse -Force -ErrorAction SilentlyContinue
}
