# MAPLE · Schnellstart

Erstellen Sie im Stammverzeichnis des Projekts eine virtuelle Umgebung mit Python 3.12 und installieren Sie MAPLE.

### Linux / macOS

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m maple.cli doctor --json
```

### Windows PowerShell

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m maple.cli doctor --json
```

Achten Sie auf `"ready": true`. Die lokale Diagnose prüft keine externen Dienste.

[English · MAPLE](../../README.md#installation) · [Python · Quick Start](../../README.md#quick-start)
