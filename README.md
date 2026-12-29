# Proton Bridge Adapter

An unofficial, local Windows command-line utility for using Proton Mail Bridge through standard IMAP and SMTP. It is designed for scoped personal-mail and assistant workflows without exposing the Bridge service to the network. No Python packages or remote server are required. Not affiliated with Proton.

## Windows installer preview (0.1.0)

Once the release is published, the installer will provide a per-user command named
`proton-bridge-adapter`. It installs only the adapter and its documentation,
not account settings. A WinGet manifest draft declares Python 3.13, PowerShell 7
and Proton Mail Bridge as dependencies; the direct installer requires them
separately. WinGet submission and catalog availability are not yet complete.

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
