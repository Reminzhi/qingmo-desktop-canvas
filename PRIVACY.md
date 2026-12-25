# Privacy

QingMo Desktop Canvas runs locally on Windows.

- It does not create network connections, send telemetry, upload ink, or collect personal information.
- Canvas ink exists only in process memory and is not written to disk.
- Preferences are stored in the current user's Windows registry under `HKCU\Software\HEGE\QingMoDesktopCanvas`.
- The optional startup setting writes a per-user value under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`.
- The application does not read documents, screen pixels, clipboard contents, passwords, or API keys.

If this changes in a future version, this document and the release notes will be updated before release.

