# MAPLE · 빠른 시작

저장소 최상위 디렉터리에서 Python 3.12로 가상 환경을 만들고 MAPLE을 설치하세요.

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

출력에 `"ready": true`가 있는지 확인하세요. 이 로컬 진단은 외부 서비스를 검사하지 않습니다.

[English · MAPLE](../../README.md#installation) · [Python · Quick Start](../../README.md#quick-start)
