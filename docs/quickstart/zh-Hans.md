# MAPLE · 快速入门

在仓库根目录中使用 Python 3.12 创建虚拟环境并安装 MAPLE。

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

确认输出包含 `"ready": true`。此本地检查不会测试外部服务。

[English · MAPLE](../../README.md#installation) · [Python · Quick Start](../../README.md#quick-start)
