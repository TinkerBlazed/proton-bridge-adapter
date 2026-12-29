# Install the released Proton Bridge Adapter, not a WinGet catalog package.
[CmdletBinding()]
param([switch]$CheckOnly,[switch]$Repair)
$ErrorActionPreference='Stop'
$release='0.1.0'
$asset='Proton-Bridge-Adapter-0.1.0-win-x64-setup.exe'
$download="https://github.com/TinkerBlazed/proton-bridge-adapter/releases/download/v$release/$asset"
$expected='DBC2B370D63EFEF8209773FFF8CA67963CA2904F7FA4450678F6FC8BDCBA94B5'
$dependencies=@(
    [pscustomobject]@{Name='Python 3.13'; Id='Python.Python.3.13'; Web='https://www.python.org/downloads/'}
    [pscustomobject]@{Name='PowerShell 7'; Id='Microsoft.PowerShell'; Web='https://learn.microsoft.com/powershell/scripting/install/installing-powershell-on-windows'}
    [pscustomobject]@{Name='Proton Mail Bridge'; Id='Proton.ProtonMailBridge'; Web='https://proton.me/mail/bridge'}
)
function Get-AdapterRegistration {
    $key='HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{3B1F9B04-580C-4C7F-B78B-E9C7F716405B}_is1'
    Get-ItemProperty -LiteralPath $key -ErrorAction SilentlyContinue
}
function Get-DependencyState([string]$Id,[string]$WinGet) {
    # Exact package identity; a broken source is not the same as a missing app.
    $ErrorActionPreference='Continue'
    $PSNativeCommandUseErrorActionPreference=$false
    $output=& $WinGet list --id $Id --exact --source winget --disable-interactivity 2>&1
    $code=$LASTEXITCODE
    if($code -eq 0){return 'Installed'}
    if($code -eq -1978335212){return 'Missing'} # APPINSTALLER_CLI_ERROR_NO_APPLICATIONS_FOUND
    return 'Unknown'
}
function Confirm-Step([string]$Prompt) {
    $answer=Read-Host "$Prompt [y/N]"
    return $answer -match '^(y|yes)$'
}
if($env:OS -ne 'Windows_NT' -or -not [Environment]::Is64BitOperatingSystem){throw 'This installer requires 64-bit Windows 10 or 11.'}
$architecture=if($env:PROCESSOR_ARCHITEW6432){$env:PROCESSOR_ARCHITEW6432}else{$env:PROCESSOR_ARCHITECTURE}
if($architecture -ne 'AMD64'){throw 'This preview is validated on x64 Windows only.'}
Write-Host ""
Write-Host "Proton Bridge Adapter $release | GitHub installer" -ForegroundColor Cyan
Write-Host 'No account credentials or mail will be accessed.'
$installed=Get-AdapterRegistration
if($installed){
    Write-Host ("Adapter already registered: "+$installed.DisplayVersion) -ForegroundColor Green
    if([version]$installed.DisplayVersion -gt [version]$release){
        Write-Host 'A newer version is registered; this command will not downgrade it.' -ForegroundColor Yellow
        return
    }
} else {Write-Host "Adapter not registered."}
$wg=Get-Command winget.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if(-not $wg){
    Write-Host 'WinGet is unavailable. Install the following prerequisites manually if needed:' -ForegroundColor Yellow
    foreach($d in $dependencies){Write-Host ("  "+$d.Name+" - "+$d.Web)}
    Write-Host 'Use the direct installer from the GitHub release after prerequisites are installed.'
    return
}
Write-Host ""
Write-Host '[1/3] Checking prerequisites'
$missing=@()
$unknown=@()
foreach($d in $dependencies){
    $state=Get-DependencyState $d.Id $wg.Source
    if($state -eq 'Missing'){$missing+=$d}
    elseif($state -eq 'Unknown'){$unknown+=$d}
    $color=switch($state){Installed{'Green'};Missing{'Yellow'};default{'DarkYellow'}}
    Write-Host ("  {0,-22} {1}" -f $d.Name,$state) -ForegroundColor $color
}
if($CheckOnly){Write-Host 'Check complete. Nothing was installed.';return}
if($unknown.Count){
    throw 'WinGet could not determine every dependency status. Check the community source and retry. No installer was launched.'
}
if($missing.Count){
    Write-Host 'Missing prerequisites will be installed from the official WinGet community source.' -ForegroundColor Yellow
    if(-not(Confirm-Step 'Install the missing prerequisites?')){Write-Host 'Canceled. Nothing else was installed.';return}
    foreach($d in $missing){
        Write-Host ("Installing "+$d.Name+' ...') -ForegroundColor Cyan
        & $wg.Source install --id $d.Id --exact --source winget
        if($LASTEXITCODE -ne 0){throw ("WinGet did not complete "+$d.Name+". Stop and review its message.")}
        if((Get-DependencyState $d.Id $wg.Source) -ne 'Installed'){throw ("Could not verify "+$d.Name+" after installation.")}
    }
}
if($installed -and ([version]$installed.DisplayVersion -eq [version]$release) -and -not $Repair){
    Write-Host 'Adapter is already at the target version. Skipping reinstall. Use -Repair for a deliberate reinstall.' -ForegroundColor Green
    return
}
Write-Host ''
Write-Host '[2/3] Downloading and verifying the GitHub installer'
if(-not(Confirm-Step "Download and launch the unsigned $release installer?")){Write-Host 'Canceled.';return}
$p=Join-Path $env:TEMP ('ProtonBridgeAdapter-'+[guid]::NewGuid().ToString('N')+'.exe')
try {
    Invoke-WebRequest -UseBasicParsing -Uri $download -OutFile $p -ErrorAction Stop
    if((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash -ne $expected){throw 'Installer SHA-256 did not match. Refusing to launch.'}
    Write-Host 'SHA-256 verified.' -ForegroundColor Green
    Write-Host '[3/3] Launching interactive installer'
    $process=Start-Process -FilePath $p -Wait -PassThru
    if($process.ExitCode -ne 0){throw ("Installer stopped with exit code "+$process.ExitCode+".")}
    $result=Get-AdapterRegistration
    if(-not $result -or [version]$result.DisplayVersion -ne [version]$release){throw 'Installer returned success, but the expected application registration was not found.'}
    $dir=if($result.InstallLocation){$result.InstallLocation}else{Join-Path $env:LOCALAPPDATA 'Programs\Proton Bridge Adapter'}
    $cli=Join-Path $dir 'proton-bridge-adapter.exe'
    if(-not(Test-Path -LiteralPath $cli)){throw 'The registered application executable is missing.'}
    $reported=& $cli --version
    if($LASTEXITCODE -ne 0 -or ($reported -join '').Trim() -ne $release){throw 'CLI version verification failed.'}
    Write-Host "Installed and verified Proton Bridge Adapter $release." -ForegroundColor Green
    Write-Host 'Open a new terminal and run proton-bridge-adapter --help.'
    Write-Host 'Sign into Bridge and run setup only when ready; use the ports shown in mailbox details.'
} finally {
    if(Test-Path -LiteralPath $p){Remove-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue}
}
