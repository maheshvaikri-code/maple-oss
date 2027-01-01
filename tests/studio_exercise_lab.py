"""Keep unrelated Studio tests independent of POSIX exercise storage."""

from __future__ import annotations

import os
import stat
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tools._studio_ecosystem import Lab
from tools._studio_exercises import Exercises


def exercise_logic(root: Path) -> Exercises:
    if os.name == "posix":
        return Exercises(root)
    # A directory double with no filesystem path supports only in-memory operations.
    directory = Mock(spec=Path)
    directory.lstat.return_value = SimpleNamespace(
        st_mode=stat.S_IFDIR | 0o700, st_uid=1000
    )
    with patch("tools._studio_exercises.os") as platform:
        platform.name = "posix"
        platform.getuid.return_value = 1000
        return Exercises(directory)


def studio_lab(root: Path) -> Lab:
    if os.name == "posix":
        return Lab(root, "org", "desk")
    with patch("tools._studio_ecosystem.Exercises", return_value=exercise_logic(root)):
        return Lab(root, "org", "desk")
