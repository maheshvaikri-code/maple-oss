"""Launch isolated multi-engine checks without granting site or production access."""

import json
import os
import subprocess

from fleet_lab import lab


def main() -> None:
    for engine in ("chromium", "firefox", "webkit"):
        with lab() as (origin, codes):
            subprocess.run(
                ["node", "tests/fleet.mjs"],
                input=json.dumps(dict(engine=engine, origin=origin, codes=codes)),
                text=True,
                env={
                    k: v
                    for k, v in os.environ.items()
                    if not k.startswith(("MAPLE_PG_", "TRIAL_"))
                },
                timeout=110,
                check=True,
            )


if __name__ == "__main__":
    main()
