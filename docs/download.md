# Download

**What you will achieve:** install StatFlow Studio on Windows. **Time needed:** 2 minutes.

| File | For whom |
|---|---|
| [**StatFlow-Studio-Setup-x64.exe**](https://github.com/azzazrachid/statflow-studio/releases/latest/download/StatFlow-Studio-Setup-x64.exe) | Most people. Installs for your user account only — **no administrator rights needed**. |
| Portable zip (`StatFlow-Studio_<version>_x64-portable.zip`) | University or company PCs where you cannot install software. Extract and double-click `StatFlow Studio.exe`. |
| MSI (`StatFlow-Studio_<version>_x64_en-US.msi`) | IT administrators (managed deployment). |

All files are on the [releases page](https://github.com/azzazrachid/statflow-studio/releases).

## System requirements
- Windows 10 or 11, 64-bit; 4 GB RAM (8 GB recommended); about 300 MB of disk space.
- Microsoft Edge WebView2 — already included in Windows 11 and up-to-date Windows 10. The installer adds it
  automatically if it is missing (internet connection needed only in that case).
- No Python, R or internet connection required to use StatFlow.

## "Windows protected your PC" (SmartScreen)
The installer is not yet code-signed: no certificate is available (an application to the free SignPath
Foundation programme for open-source projects is planned; see ADR 0022). Updates are signed separately. Until then Windows may show a blue SmartScreen window:

1. Click **More info**.
2. Check that the publisher line says *Unknown publisher* and the file name is the one you downloaded.
3. Click **Run anyway**.

## Updates
Open the command palette (**Ctrl+K**) and choose **Check for updates**, or turn on *Check when StatFlow
starts* in that window (off by default). StatFlow shows what is new and installs the update only after you
click **Install and restart**; every update is checked against StatFlow's signature first. Save your
project before installing. The portable zip and the MSI are not updated automatically: download the new
version from the releases page.

## Verify your download (optional)
Each release contains `SHA256SUMS.txt`. In PowerShell:
```powershell
Get-FileHash .\StatFlow-Studio-Setup-x64.exe -Algorithm SHA256
```
The value must match the line for the same file in `SHA256SUMS.txt`.

## Uninstall
*Settings → Apps → StatFlow Studio → Uninstall*. Your projects (`.sflow` files) are never deleted.

## macOS and Linux
Not packaged yet. You can run from source ([developer setup](developer/setup.md)).
