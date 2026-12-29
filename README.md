# Proton Bridge Adapter

An unofficial, local Windows command-line utility for using Proton Mail Bridge through standard IMAP and SMTP. It is designed for scoped personal-mail and assistant workflows without exposing the Bridge service to the network. No Python packages or remote server are required. Not affiliated with Proton.

## Install on Windows

[Download v0.1.0 (Windows x64 preview)](https://github.com/TinkerBlazed/proton-bridge-adapter/releases/tag/v0.1.0).
The per-user installer registers the `proton-bridge-adapter` command on PATH.
WinGet catalog submission is on hold; the commands below download the published
GitHub release instead of requesting a package from WinGet.

### Smart install command (recommended)

Paste this single PowerShell command into a regular Windows terminal. It downloads
the version-pinned bootstrap script, checks its SHA-256 before running it, and
then checks for Python 3.13, PowerShell 7, and Proton Mail Bridge. It offers to
install only missing dependencies from the official WinGet community source,
detects an existing adapter installation, and refuses to downgrade a newer
version. It asks before downloading and launching the interactive installer
and verifies the installer hash and installed CLI version.

```powershell
$p=Join-Path $env:TEMP ('ProtonBridgeAdapter-'+[guid]::NewGuid().ToString('N')+'.ps1'); Invoke-WebRequest -UseBasicParsing 'https://raw.githubusercontent.com/TinkerBlazed/proton-bridge-adapter/bebac6e3755946f4dbb8414e4329f7578f396cf4/Install-ProtonBridgeAdapter.ps1' -OutFile $p -ErrorAction Stop; if((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash -ne '489DDE4F3BB3EDCD8A4DE0124B5932AA11D9D6A333141CD0B1BD0CCF657F561F'){throw 'Bootstrap checksum mismatch'}; & $p
```

[Review the pinned script](https://github.com/TinkerBlazed/proton-bridge-adapter/blob/bebac6e3755946f4dbb8414e4329f7578f396cf4/Install-ProtonBridgeAdapter.ps1)
before running it. Change the last part to `& $p -CheckOnly` for a read-only
dependency check, or `& $p -Repair` to deliberately reinstall the same version.
This command does not change your execution policy, configure Bridge, read mail,
or overwrite existing enrollment. If WinGet is missing, or PowerShell policy
blocks the unsigned script, use the direct command below and install the
prerequisites manually. Do not disable security controls.

### Direct installer command

For systems that already have the three prerequisites, paste this command into
PowerShell. It downloads the versioned installer, verifies its exact SHA-256
checksum and opens the installer normally.

```powershell
$p=Join-Path $env:TEMP ('ProtonBridgeAdapter-'+[guid]::NewGuid().ToString('N')+'.exe'); Invoke-WebRequest -UseBasicParsing 'https://github.com/TinkerBlazed/proton-bridge-adapter/releases/download/v0.1.0/Proton-Bridge-Adapter-0.1.0-win-x64-setup.exe' -OutFile $p -ErrorAction Stop; if((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash -ne 'DBC2B370D63EFEF8209773FFF8CA67963CA2904F7FA4450678F6FC8BDCBA94B5'){throw 'Installer checksum mismatch'}; Start-Process -FilePath $p -Wait
```

The release is unsigned and remains a developer preview. The installer never
accesses your mailbox. On an already prepared system you can simply download
the installer from the release page instead.

### First-time configuration

Open a new terminal after installation:

    proton-bridge-adapter --version
    proton-bridge-adapter --help
    proton-bridge-adapter setup --imap-port 1143 --smtp-port 1025
    proton-bridge-adapter status
    proton-bridge-adapter search --help

The ports above are examples; use the actual ports from Bridge. Setup prompts
for the Bridge-generated credentials in the terminal and refuses to replace
an existing enrollment. The installer and uninstaller never connect to a
mailbox. Uninstall removes the adapter and its own PATH entry but preserves
local DPAPI-encrypted enrollment for future reinstall. The original source
installation instructions below remain supported.

## Requirements

- Windows with Proton Mail Bridge installed, signed in to an eligible account, and displaying its own mailbox details.
- Python 3.13 and PowerShell 7 (pwsh on PATH).
- Bridge IMAP and SMTP set to STARTTLS, with listener ports taken from the app. Do not use Proton Account credentials or expose the loopback service.

## Setup

1. Select the intended mailbox in Proton Mail Bridge and open Mailbox details. Confirm both use STARTTLS and host 127.0.0.1.
2. Clone this repository and run the setup script in PowerShell, using **the two ports shown by Bridge**. For example, if those are 1143 and 1025:

       .\Setup-Bridge.ps1 -ImapPort 1143 -SmtpPort 1025

3. Enter the displayed usernames and Bridge-generated passwords at the local prompts; password entry is masked. Setup checks the signed Bridge process and loopback listeners, captures the public TLS certificates without authenticating, then verifies exact certificate pins and authenticates both services with NOOP. It does not read or send any messages.
4. Run:

       py -3.13 bridge.py status

Private state (generated credentials, the connection configuration, and enrolled certificates) stays outside this repository in the current user's LocalAppData. DPAPI encrypts credentials for that Windows user. The adapter is local-only; it does not run a service or open a firewall port.

If setup detects existing state, stop and confirm the existing connection rather than overwriting it. If Bridge regenerates credentials/certificates, verify the actual Bridge settings first; preserve existing state in a private backup before deliberately reenrolling. Never turn off TLS checks or silently trust a changed certificate. Certificate enrollment relies on the signed local process and its exact loopback listeners; subsequent connections require the enrolled certificate and exact fingerprint.

## Commands

    py -3.13 bridge.py status
    py -3.13 bridge.py folders
    py -3.13 bridge.py search --mailbox INBOX --sender "sender@example.invalid" --limit 5
    py -3.13 bridge.py read --mailbox INBOX --uid 123

Search requires a sender, subject, or since-date filter and returns headers; read uses a specific UID and plain-text content. Both use read-only mailbox selection and BODY.PEEK. Large, HTML-only, or otherwise unsupported messages should be opened through the official mail client. These are intentional limits, not a complete IMAP client.

SMTP is available through send-approved. A reviewed draft JSON must contain exactly to (address array), subject, and body. Pass the reviewed file, exact recipient(s), exact subject, and SHA-256 digest via the flags shown by bridge.py send-approved --help. This is a confirmation guard for the artifact, not a substitute for human approval. Never submit an unapproved draft; an SMTP acceptance is not confirmation of delivery. Reconcile uncertainty rather than retrying.

An optional local Codex skill is in skills/proton-bridge-local. Copy the folder to your supported skills directory and adapt its clone path. It contains no account-specific information.

## Tests and limitations

    py -3.13 -m unittest test_bridge.py

Synthetic tests run without a real mailbox. The developer preview has verified authenticated IMAP and SMTP NOOP with TLS 1.3 and a separate read-only inbox/header check on a local signed-in Bridge. Actual email sending was not tested. No support is claimed for other operating systems, remote Bridge endpoints, split-address setup, attachments or automatic inbox management.
