# MAPLE · Démarrage rapide

À la racine du dépôt, créez un environnement virtuel avec Python 3.12 et installez MAPLE.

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

Vérifiez que le résultat contient `"ready": true`. Ce diagnostic local ne teste aucun service externe.

[English · MAPLE](../../README.md#installation) · [Python · Quick Start](../../README.md#quick-start)
