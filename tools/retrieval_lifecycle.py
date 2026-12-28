# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Offline retrieval lifecycle drill with closed-file copies and synthetic rows."""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable

from maple.autonomy._corpus import Corpus
from maple.autonomy._scoped_search import search

_SCOPES = (("t1", "w1"), ("t2", "w1"), ("t1", "w2"))


def _refused(operation: Callable[[], object]) -> None:
    try:
        operation()
    except ValueError:
        return
    raise RuntimeError("unexpected acceptance")


def _check(corpus: Corpus, actor: str, now: int, *expected: tuple[str, str]) -> None:
    hits = search(corpus, actor, "signal", now)
    actual = [(hit.chunk.document_id, hit.chunk.text) for hit in hits]
    if sorted(actual) != sorted(expected) or corpus.visible(actor, now) != sorted(
        expected
    ):
        raise RuntimeError("unexpected retrieval")


def _exercise(root: Path) -> dict[str, object]:
    for i, scope in enumerate(_SCOPES):
        store = Corpus(root / str(i), *scope, create=True)
        store.put("d1", f"signal {i}", ("r1",), 10, 1, 1)
    for i, scope in enumerate(_SCOPES):
        _check(Corpus(root / str(i), *scope), "r1", 1, ("d1", f"signal {i}"))

    path = root / "0"
    for tenant, workspace in _SCOPES[1:]:
        _refused(lambda: Corpus(path, tenant, workspace))
    store = Corpus(path, *_SCOPES[0])
    _check(store, "r2", 1)
    store.put("d1", "signal revised", ("r2",), 10, 2, 2)
    _check(store, "r1", 2)
    _check(store, "r2", 2, ("d1", "signal revised"))
    _refused(lambda: store.put("d1", "signal stale", ("r1",), 10, 1, 2))

    short = ("d2", "signal brief")
    live = ("d3", "signal retained")
    store.put(*short, ("r2",), 4, 1, 2)
    store.put(*live, ("r2",), 10, 1, 2)
    revised = ("d1", "signal revised")
    _check(store, "r2", 3, revised, short, live)

    # Only the drill owns these files. Each call closes its SQLite connection.
    old_pin = store.digest()
    stale = root / "stale"
    shutil.copy(path, stale)
    _check(store, "r2", 4, revised, live)
    store.delete("d1", 3, 5)
    _check(store, "r2", 5, live)

    current_pin = store.digest()
    _refused(lambda: Corpus(stale, *_SCOPES[0], expected=current_pin))
    # Prove the rejected copy was a valid, older snapshot.
    Corpus(stale, *_SCOPES[0], expected=old_pin)
    fresh = root / "fresh"
    shutil.copy(path, fresh)
    restored = Corpus(fresh, *_SCOPES[0], expected=current_pin)
    _refused(lambda: restored.visible("r2", 4))
    for key in ("d1", "d2"):
        _refused(lambda: restored.put(key, "signal replay", ("r2",), 10, 4, 5))
    _check(restored, "r1", 5)
    _check(restored, "r2", 5, live)
    if restored.digest() != current_pin:
        raise RuntimeError("restored state drift")
    return dict(
        passed=True,
        scopes=len(_SCOPES),
        restored_documents=len(restored.visible("r2", 5)),
    )


def main() -> int:
    try:
        if os.name != "posix" or len(sys.argv) != 1:
            raise ValueError("expected POSIX and no arguments")
        with TemporaryDirectory() as root:
            report = _exercise(Path(root))
    except (OSError, RuntimeError, ValueError):
        sys.stderr.buffer.write(b"Retrieval lifecycle failed\n")
        return 1
    sys.stdout.buffer.write(
        (json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n").encode()
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
