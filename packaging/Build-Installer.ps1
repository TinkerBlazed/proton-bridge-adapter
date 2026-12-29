[CmdletBinding()]
param([string]$OutputDirectory)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if(-not $OutputDirectory){$OutputDirectory=Join-Path $root 'dist\v0.1.0'}
if(Test-Path -LiteralPath $OutputDirectory){throw 'Choose a fresh output directory. Never overwrite an existing release artifact.'}
$dest=[IO.Path]::GetFullPath($OutputDirectory)
[void][IO.Directory]::CreateDirectory($dest)
$stage=Join-Path $dest 'stage'
[void][IO.Directory]::CreateDirectory($stage)
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$iscc=Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe'
if(-not(Test-Path $csc) -or -not(Test-Path $iscc)){throw 'Requires Windows .NET Framework C# compiler and Inno Setup 6.'}
$exe=Join-Path $stage 'proton-bridge-adapter.exe'
& $csc /nologo /target:exe /platform:x64 /optimize+ "/out:$exe" (Join-Path $PSScriptRoot 'Launcher.cs')
if($LASTEXITCODE -ne 0){throw 'Launcher compilation failed'}
foreach($name in 'bridge.py','Setup-Bridge.ps1','README.md'){Copy-Item -LiteralPath (Join-Path $root $name) -Destination $stage}
Copy-Item -LiteralPath (Join-Path $root 'skills\proton-bridge-local\SKILL.md') -Destination $stage
& $exe --version
if($LASTEXITCODE -ne 0){throw 'Launcher preflight failed'}
& $iscc "/DStageDir=$stage" "/DOutputDir=$dest" (Join-Path $PSScriptRoot 'ProtonBridgeAdapter.iss')
if($LASTEXITCODE -ne 0){throw 'Installer build failed'}
$installer=Join-Path $dest 'Proton-Bridge-Adapter-0.1.0-win-x64-setup.exe'
$hash=(Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash
$manifest=Join-Path $dest 'winget-manifest'
[void][IO.Directory]::CreateDirectory($manifest)
$prefix='TinkerBlazed.ProtonBridgeAdapter'
$encoding=[Text.UTF8Encoding]::new($false)
$version=@"
# yaml-language-server: `$schema=https://aka.ms/winget-manifest.version.1.28.0.schema.json

PackageIdentifier: $prefix
PackageVersion: 0.1.0
DefaultLocale: en-US
ManifestType: version
ManifestVersion: 1.28.0
"@
$locale=@"
# yaml-language-server: `$schema=https://aka.ms/winget-manifest.defaultLocale.1.28.0.schema.json

PackageIdentifier: $prefix
PackageVersion: 0.1.0
PackageLocale: en-US
Publisher: TinkerBlazed
PublisherUrl: https://github.com/TinkerBlazed
PublisherSupportUrl: https://github.com/TinkerBlazed/proton-bridge-adapter/issues
PackageName: Proton Bridge Adapter
PackageUrl: https://github.com/TinkerBlazed/proton-bridge-adapter
License: All rights reserved
ShortDescription: Local Windows command-line utility for Proton Mail Bridge.
Description: Unofficial Windows command-line utility for connecting to Proton Mail Bridge using local IMAP and SMTP. Supports read-only mailbox queries and explicitly reviewed outgoing messages. Credentials remain encrypted under the current Windows user and connections use enrolled TLS certificates. The package does not access mail during installation.
Moniker: proton-bridge-adapter
Tags:
- email
- imap
- smtp
- command-line
- proton
ReleaseNotesUrl: https://github.com/TinkerBlazed/proton-bridge-adapter/releases/tag/v0.1.0
ManifestType: defaultLocale
ManifestVersion: 1.28.0
"@
$install=@"
# yaml-language-server: `$schema=https://aka.ms/winget-manifest.installer.1.28.0.schema.json

PackageIdentifier: $prefix
PackageVersion: 0.1.0
MinimumOSVersion: 10.0.0.0
InstallerType: inno
Scope: user
InstallModes:
- interactive
- silent
- silentWithProgress
InstallerSwitches:
  Silent: /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP-
  SilentWithProgress: /SILENT /SUPPRESSMSGBOXES /NORESTART /SP-
UpgradeBehavior: install
Commands:
- proton-bridge-adapter
Dependencies:
  PackageDependencies:
  - PackageIdentifier: Python.Python.3.13
    MinimumVersion: 3.13.0
  - PackageIdentifier: Microsoft.PowerShell
    MinimumVersion: 7.0.0.0
  - PackageIdentifier: Proton.ProtonMailBridge
Installers:
- Architecture: x64
  InstallerUrl: https://github.com/TinkerBlazed/proton-bridge-adapter/releases/download/v0.1.0/Proton-Bridge-Adapter-0.1.0-win-x64-setup.exe
  InstallerSha256: $hash
  ProductCode: '{3B1F9B04-580C-4C7F-B78B-E9C7F716405B}_is1'
  AppsAndFeaturesEntries:
  - DisplayName: Proton Bridge Adapter 0.1.0
    Publisher: TinkerBlazed
    DisplayVersion: 0.1.0
    ProductCode: '{3B1F9B04-580C-4C7F-B78B-E9C7F716405B}_is1'
    InstallerType: inno
ManifestType: installer
ManifestVersion: 1.28.0
"@
# Use literal schema annotation, not PowerShell substitution.
foreach($item in @(@("$prefix.yaml",$version),@("$prefix.locale.en-US.yaml",$locale),@("$prefix.installer.yaml",$install))){
  [IO.File]::WriteAllText((Join-Path $manifest $item[0]),$item[1]+[Environment]::NewLine,$encoding)
}
[IO.File]::WriteAllText((Join-Path $dest 'SHA256SUMS.txt'),"$hash  $([IO.Path]::GetFileName($installer))"+[Environment]::NewLine,$encoding)
winget validate --manifest $manifest
if($LASTEXITCODE -ne 0){throw 'Manifest validation failed'}
Write-Output "Installer: $installer"
Write-Output "SHA256: $hash"
Write-Output "Manifest: $manifest"
