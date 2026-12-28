# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Simulate abrupt process loss between content and checkpoint writes."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from maple.autonomy._corpus import Corpus

_CRASH = """
import os
import sqlite3
import sys
from pathlib import Path
from maple.autonomy._corpus import Corpus

store = Corpus(Path(sys.argv[1]), "tenant", "workspace")
connect = sqlite3.connect

def stop(sql):
    if sql.startswith("UPDATE metadata SET"):
        os._exit(23)

def instrument(*args, **kwargs):
    db = connect(*args, **kwargs)
    db.set_trace_callback(stop)
    return db

sqlite3.connect = instrument
store.delete("key", 2, 100)
"""


@pytest.mark.skipif(os.name != "posix", reason="POSIX storage")
def test_interrupted_delete_rolls_back_grants_and_watermark(tmp_path: Path) -> None:
    tmp_path.chmod(0o700)
    path = tmp_path / "data"
    store = Corpus(path, "tenant", "workspace", create=True)
    store.put("key", "content", ("reader",), 101, 1, 10)
    pin = store.digest()
    child = subprocess.run(
        [sys.executable, "-c", _CRASH, str(path)],
        cwd=Path(__file__).resolve().parents[2],
        timeout=30,
    )
    assert child.returncode == 23
    recovered = Corpus(path, "tenant", "workspace", expected=pin)
    assert recovered.visible("reader", 10) == [("key", "content")]
    assert recovered.visible("other", 10) == []
    recovered.delete("key", 2, 100)
    assert Corpus(path, "tenant", "workspace").visible("reader", 100) == []
    with pytest.raises(ValueError):
        Corpus(path, "tenant", "workspace", expected=pin)
