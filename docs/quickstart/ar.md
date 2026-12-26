# MAPLE · البدء السريع

<p dir="rtl" lang="ar">من المجلد الرئيسي للمشروع، أنشئ بيئة افتراضية باستخدام Python 3.12 وثبّت MAPLE.</p>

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

<p dir="rtl" lang="ar">تحقّق من ظهور «ready» بالقيمة «true». لا يفحص هذا التشخيص المحلي الخدمات الخارجية.</p>

[English · MAPLE](../../README.md#installation) · [Python · Quick Start](../../README.md#quick-start)
