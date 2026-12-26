# MAPLE · தொடங்குவது எப்படி

திட்டத்தின் முதன்மைக் கோப்பகத்தில் Python 3.12 மூலம் மெய்நிகர் சூழலை உருவாக்கி MAPLE ஐ நிறுவவும்.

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

வெளியீட்டில் `"ready": true` உள்ளதா என்று பாருங்கள். இந்தச் சோதனை வெளிப்புறச் சேவைகளைச் சரிபார்க்காது.

[English · MAPLE](../../README.md#installation) · [Python · Quick Start](../../README.md#quick-start)
