# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Export the exact statement bytes for an independent signing authority."""

import sys

from maple import __version__
from tools._evidence_signature import message
from tools.verify_evidence import collect


def main() -> int:
    try:
        revision, run = sys.argv[1:]
        data = message(__version__, revision, run, collect())
        sys.stdout.buffer.write(data)
    except Exception:
        sys.stderr.buffer.write(b"Evidence statement failed\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
