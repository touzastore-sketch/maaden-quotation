# Maaden Steel Works W.L.L. — Windows Build & Installation Guide

## Quick Build on Windows 10 / 11

1. Copy the entire `maaden-quotation` folder to your Windows PC.
2. Make sure **Python 3.10 or newer** is installed (check **"Add Python to PATH"** during Python installation).
3. Double-click **`windows\build_windows.bat`**.
4. Wait ~1–2 minutes. It will automatically:
   - Install `pywebview` & `pyinstaller`
   - Run all automated tests
   - Output the standalone Windows executable at:
     `dist\MaadenQuotation.exe`
5. *(Optional Installer)* If you also want a classic Windows Setup Wizard (`MaadenQuotation-Setup.exe` with Desktop shortcut + Add/Remove Programs uninstaller):
   - Install **Inno Setup 6** (free from `jrsoftware.org`), then run `windows\build_windows.bat` again — it will automatically output `windows\output\MaadenQuotation-Setup.exe`.

## Data Storage & Upgrades
- All quotations, clients, item catalog, and settings are stored safely in:
  `%LOCALAPPDATA%\MaadenQuotation\maaden_quotations.db`
- Updating or reinstalling `MaadenQuotation.exe` will **never** overwrite or lose existing quotations.
- PDF export uses Microsoft Edge (pre-installed on Windows 10/11) silently in the background for pixel-perfect A4 rendering on the official Maaden letterhead.
