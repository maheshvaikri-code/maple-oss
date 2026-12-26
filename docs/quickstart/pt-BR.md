# MAPLE · Início rápido

Na raiz do repositório, crie um ambiente virtual com Python 3.12 e instale o MAPLE.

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

Procure por `"ready": true`. O diagnóstico local não testa serviços externos.

[English · MAPLE](../../README.md#installation) · [Python · Quick Start](../../README.md#quick-start)
