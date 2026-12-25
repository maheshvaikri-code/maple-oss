"""Search approved local files once or interactively."""

import argparse
import sys
import time
from io import TextIOWrapper
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn
from uuid import uuid4

if TYPE_CHECKING:
    from maple.observe import Ledger

from .engine import MAX_QUESTION_CHARS, Bot, BotError

_NO_MATCH = "No match. Try words from your sources or ask the document owner."


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse diagnostics can echo untrusted options and paths verbatim.
        super().error("Check the arguments. Run maple-bot --help for examples.")


def _answer(bot: Bot, question: str, ledger: "Ledger | None") -> None:
    started = time.monotonic_ns()
    answer = bot.ask(question)
    if ledger is not None:
        from maple.observe import Event

        identity = uuid4().hex
        ledger.append(
            [
                Event(
                    ledger.tenant,
                    "maple-bot",
                    identity,
                    identity,
                    time.time_ns() // 1_000_000,
                    "bot",
                    "ok" if answer else "miss",
                    "local-bot",
                    (time.monotonic_ns() - started) // 1_000_000,
                )
            ]
        )
    print(answer or _NO_MATCH, flush=True)


def _chat(bot: Bot, ledger: "Ledger | None") -> None:
    tty = sys.stdin.isatty()
    if tty:
        print("Ask one question per line. Type /quit to finish.", file=sys.stderr)
    while True:
        if tty:
            print("Question> ", end="", flush=True, file=sys.stderr)
        # Allow up to four UTF-8 bytes per character plus a CRLF terminator.
        line = sys.stdin.buffer.readline(4 * MAX_QUESTION_CHARS + 2)
        if not line:
            return
        question = line.decode("utf-8").removesuffix("\r\n").removesuffix("\n")
        if question == "/quit":
            return
        _answer(bot, question, ledger)


def main() -> int:
    """Run the local search CLI. Return 2 for input or source errors."""
    parser = _Parser(
        prog="maple-bot",
        allow_abbrev=False,
        description="Search selected files offline. Choose --demo or supply files.",
        epilog='Try maple-bot --demo --ask "What is the returns policy?"',
    )
    parser.add_argument("--demo", action="store_true", help="use sample text")
    parser.add_argument("files", nargs="*", type=Path, help="local .md or .txt files")
    parser.add_argument(
        "--ask",
        metavar="TEXT",
        action="append",
        default=[],
        help="ask once and exit (otherwise read questions until /quit or EOF)",
    )
    parser.add_argument(
        "--observe",
        type=Path,
        help="record anonymous outcomes in a private Observe ledger",
    )
    parser.add_argument("--tenant", help="pseudonymous tenant ID for --observe")
    args = parser.parse_args()
    if (args.observe is None) != (args.tenant is None):
        parser.exit(2, "maple-bot: Supply --observe and --tenant together.\n")
    if args.demo == bool(args.files):
        parser.exit(2, "maple-bot: Choose either --demo or one or more source files.\n")
    if len(args.ask) > 1:
        parser.exit(2, "maple-bot: Use --ask once or pipe one question per line.\n")

    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    try:
        bot = Bot.load(args.files)
        ledger = None
        if args.observe is not None:
            from maple.observe import Ledger

            ledger = Ledger(args.observe, args.tenant)
        print("Sources:", ", ".join(bot.sources), file=sys.stderr)
        if args.ask:
            _answer(bot, args.ask[0], ledger)
        else:
            _chat(bot, ledger)
    except BotError as exc:
        parser.exit(2, f"maple-bot: {exc}\n")
    except UnicodeDecodeError:
        parser.exit(2, "maple-bot: Enter questions in UTF-8.\n")
    except (ImportError, ValueError):
        parser.exit(2, "maple-bot: Check Observe version, tenant and private ledger.\n")
    except OSError:
        parser.exit(2, "maple-bot: Check file access and terminal connections.\n")
    except KeyboardInterrupt:
        parser.exit(2, "\nmaple-bot: Interrupted.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
