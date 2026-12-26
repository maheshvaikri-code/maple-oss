# MAPLE · クイックスタート

リポジトリのルートで Python 3.12 の仮想環境を作成し、MAPLE をインストールします。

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

出力に `"ready": true` があることを確認します。この診断では外部サービスへの接続は確認しません。

[English · MAPLE](../../README.md#installation) · [Python · Quick Start](../../README.md#quick-start)
