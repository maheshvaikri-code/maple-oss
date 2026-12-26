# MAPLE · शुरुआत करें

रिपॉज़िटरी की मुख्य डायरेक्टरी में Python 3.12 से वर्चुअल एनवायरनमेंट बनाएँ और MAPLE इंस्टॉल करें।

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

आउटपुट में `"ready": true` देखें। यह स्थानीय जाँच बाहरी सेवाओं का परीक्षण नहीं करती।

[English · MAPLE](../../README.md#installation) · [Python · Quick Start](../../README.md#quick-start)
