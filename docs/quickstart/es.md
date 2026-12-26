# MAPLE · Inicio rápido

Desde la raíz del repositorio, crea un entorno virtual con Python 3.12 e instala MAPLE.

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

Busca `"ready": true`. El diagnóstico local no comprueba servicios externos.

[English · MAPLE](../../README.md#installation) · [Python · Quick Start](../../README.md#quick-start)
