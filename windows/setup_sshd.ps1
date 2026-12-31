<#
.SYNOPSIS
    One-time administrator setup for Windows 10/11 built-in OpenSSH Server (sshd).
.DESCRIPTION
    Configures OpenSSH Server to start automatically at boot (before user login),
    opens TCP port 22 in Windows Firewall, installs the Linux Admin PC's Ed25519
    public key into C:\ProgramData\ssh\administrators_authorized_keys, and locks
    file permissions with icacls so key-based authentication works securely.
.PARAMETER PublicKey
    The Admin PC's Ed25519 public key string (e.g., "ssh-ed25519 AAAA...").
.PARAMETER PublicKeyPath
    Path to the Admin PC's .pub file (e.g., "E:\lab_admin_ed25519.pub" on USB).
.PARAMETER OfflineZipPath
    Optional path to OpenSSH-Win64.zip for completely offline Windows PCs where
    OpenSSH Server is not yet installed.
.EXAMPLE
    .\setup_sshd.ps1 -PublicKeyPath "E:\lab_admin_ed25519.pub"
.EXAMPLE
    .\setup_sshd.ps1 -PublicKeyPath "E:\lab_admin_ed25519.pub" -OfflineZipPath "E:\OpenSSH-Win64.zip"
#>

#Requires -RunAsAdministrator

[CmdletBinding()]
param(
    [string]$PublicKey = "",
    [string]$PublicKeyPath = "",
    [string]$OfflineZipPath = ""
)

$ErrorActionPreference = "Stop"

# --- 1. Resolve the Admin PC's Ed25519 public key ---
if (-not [string]::IsNullOrWhiteSpace($PublicKeyPath)) {
    if (-not (Test-Path -Path $PublicKeyPath -PathType Leaf)) {
        Write-Error "Public key file not found: $PublicKeyPath"
        exit 1
    }
    $resolvedKey = (Get-Content -Path $PublicKeyPath -Raw).Trim()
} elseif (-not [string]::IsNullOrWhiteSpace($PublicKey)) {
    $resolvedKey = $PublicKey.Trim()
} else {
    Write-Error "Provide either -PublicKeyPath <path-to-.pub> or -PublicKey '<ssh-ed25519 ...>'."
    exit 1
}

if ([string]::IsNullOrWhiteSpace($resolvedKey)) {
    Write-Error "The provided public key is empty."
    exit 1
}

Write-Host "[1/6] Checking OpenSSH Server installation..." -ForegroundColor Cyan

# Check if sshd service already exists (covers both Windows Capability and Win32-OpenSSH)
$sshdService = Get-Service -Name "sshd" -ErrorAction SilentlyContinue

if (-not $sshdService) {
    if (-not [string]::IsNullOrWhiteSpace($OfflineZipPath)) {
        # Offline install path using Microsoft's Win32-OpenSSH release zip
        if (-not (Test-Path -Path $OfflineZipPath -PathType Leaf)) {
            Write-Error "Offline OpenSSH zip not found: $OfflineZipPath"
            exit 1
        }
        $installDir = "C:\Program Files\OpenSSH"
        Write-Host "Installing OpenSSH offline from $OfflineZipPath into $installDir..."
        Expand-Archive -Path $OfflineZipPath -DestinationPath "C:\Program Files" -Force

        # Handle zip extracting into OpenSSH-Win64 subfolder
        $extractedSubfolder = "C:\Program Files\OpenSSH-Win64"
        if ((Test-Path $extractedSubfolder) -and -not (Test-Path "$installDir\sshd.exe")) {
            if (Test-Path $installDir) { Remove-Item -Path $installDir -Recurse -Force }
            Rename-Item -Path $extractedSubfolder -NewName "OpenSSH"
        }

        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$installDir\install-sshd.ps1"
    } else {
        # Try built-in Windows Capability (requires Windows Update or local FOD source)
        $cap = Get-WindowsCapability -Online | Where-Object { $_.Name -like "OpenSSH.Server*" }
        if ($cap.State -ne "Installed") {
            Write-Host "OpenSSH.Server is not installed. Attempting Add-WindowsCapability..."
            try {
                Add-WindowsCapability -Online -Name $cap.Name | Out-Null
            } catch {
                Write-Host ""
                Write-Host "ERROR: Could not install OpenSSH.Server online (no internet/WSUS)." -ForegroundColor Red
                Write-Host "Offline options:" -ForegroundColor Yellow
                Write-Host "  Option A: Re-run with -OfflineZipPath <path\to\OpenSSH-Win64.zip>"
                Write-Host "  Option B: Mount Windows FOD ISO (e.g. D:) and run:"
                Write-Host "    DISM /Online /Add-Capability /CapabilityName:OpenSSH.Server~~~~0.0.1.0 /Source:D:\LanguagesAndOptionalFeatures /LimitAccess"
                exit 1
            }
        }
    }
} else {
    Write-Host "OpenSSH Server (sshd) is already installed." -ForegroundColor Green
}

# --- 2. Configure sshd to start automatically at boot (before user login) ---
Write-Host "[2/6] Configuring sshd service to start automatically at boot..." -ForegroundColor Cyan
Set-Service -Name "sshd" -StartupType Automatic
Start-Service -Name "sshd"

# --- 3. Open TCP Port 22 in Windows Firewall ---
Write-Host "[3/6] Ensuring Windows Firewall allows TCP Port 22..." -ForegroundColor Cyan
$fwRule = Get-NetFirewallRule -Name "OpenSSH-Server-In-TCP" -ErrorAction SilentlyContinue
if (-not $fwRule) {
    New-NetFirewallRule -Name "OpenSSH-Server-In-TCP" `
        -DisplayName "OpenSSH Server (sshd)" `
        -Enabled True `
        -Direction Inbound `
        -Protocol TCP `
        -Action Allow `
        -LocalPort 22 | Out-Null
} elseif ($fwRule.Enabled -ne "True") {
    Enable-NetFirewallRule -Name "OpenSSH-Server-In-TCP"
}

# --- 4. Install Admin's Ed25519 key into administrators_authorized_keys ---
# Windows OpenSSH requires Administrator keys in C:\ProgramData\ssh\administrators_authorized_keys
# (not C:\Users\<user>\.ssh\authorized_keys) because of the default sshd_config Match Group rule.
Write-Host "[4/6] Installing Admin public key into C:\ProgramData\ssh\administrators_authorized_keys..." -ForegroundColor Cyan
$sshDataDir = "C:\ProgramData\ssh"
$authKeysFile = Join-Path $sshDataDir "administrators_authorized_keys"

if (-not (Test-Path -Path $sshDataDir)) {
    New-Item -ItemType Directory -Path $sshDataDir -Force | Out-Null
}

$existingLines = @()
if (Test-Path -Path $authKeysFile) {
    $existingLines = Get-Content -Path $authKeysFile | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }
}

if ($existingLines -notcontains $resolvedKey) {
    $existingLines += $resolvedKey
    # Write UTF-8 WITHOUT BOM; PowerShell 5.1's Out-File -Encoding utf8 adds a BOM that breaks sshd
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllLines($authKeysFile, [string[]]$existingLines, $utf8NoBom)
    Write-Host "Public key added." -ForegroundColor Green
} else {
    Write-Host "Public key is already present (no duplicate added)." -ForegroundColor Green
}

# --- 5. Lock file permissions with icacls (SYSTEM and Administrators only) ---
Write-Host "[5/6] Locking permissions on administrators_authorized_keys with icacls..." -ForegroundColor Cyan
& icacls.exe $authKeysFile /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"
if ($LASTEXITCODE -ne 0) {
    Write-Error "icacls failed with exit code $LASTEXITCODE."
    exit $LASTEXITCODE
}

# --- 6. Restart sshd and print verification summary ---
Write-Host "[6/6] Restarting sshd and verifying setup..." -ForegroundColor Cyan
Restart-Service -Name "sshd"

$svc = Get-Service -Name "sshd"
Write-Host ""
Write-Host "=== Windows OpenSSH Setup Complete ===" -ForegroundColor Green
Write-Host "Service Status : $($svc.Status) (StartupType: $($svc.StartType))"
Write-Host "Firewall Rule  : OpenSSH-Server-In-TCP (TCP Port 22 Allow)"
Write-Host "Key File       : $authKeysFile"
Write-Host "Permissions    :"
& icacls.exe $authKeysFile
