# Packaging and WinGet readiness

Run on a trusted Windows x64 build machine with .NET Framework and Inno Setup 6.
The C# console launcher forwards commands directly to Python 3.13 without
shell interpolation. Its help and version work without Python. The setup
command uses the existing local TLS enrollment and DPAPI protections.

    pwsh -NoProfile -File packaging/Build-Installer.ps1 -OutputDirectory dist/v0.1.0-release-candidate

The script uses an explicit payload allowlist, refuses existing output folders,
builds the installer, generates the three WinGet manifests with its exact hash,
and runs winget validate. The path in the generated manifest is the intended
release URL, not a published download yet.

## Before submitting

- Verify the exact installer in Windows Sandbox, including dependency resolution
  with a fresh online guest, command invocation, reinstall and uninstall.
- Verify release contents and checksum; only upload the exact tested installer
  as a GitHub release with tag v0.1.0 (do not replace release bytes afterward).
- Check anonymous access and download SHA-256; validate the manifest again.
- Create a new WinGet package PR only with the publisher's authorization.
- No real mailbox enrollment, email access, or SMTP send is needed for tests.

The installer is unsigned. No security settings need changing. The installer
does not execute application code, transfer credentials, configure Bridge,
or access mail. Uninstall preserves the current user's enrollment directory.
The repository has no declared redistribution license; the manifest truthfully
states All rights reserved until the owner chooses a license.
