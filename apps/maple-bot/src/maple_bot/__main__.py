"""Search approved local files once or interactively."""

import argparse
import sys
from io import TextIOWrapper
from pathlib import Path
from typing import NoReturn

from .engine import MAX_QUESTION_CHARS, Bot, BotError

_NO_MATCH = "No match. Try words from your sources or ask the document owner."


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse diagnostics can echo untrusted options and paths verbatim.
        super().error("Check the arguments. Run maple-bot --help for examples.")


def _chat(bot: Bot) -> None:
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
        print(bot.ask(question) or _NO_MATCH, flush=True)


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
    args = parser.parse_args()
    if args.demo == bool(args.files):
        parser.exit(2, "maple-bot: Choose either --demo or one or more source files.\n")
    if len(args.ask) > 1:
        parser.exit(2, "maple-bot: Use --ask once or pipe one question per line.\n")

    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    try:
        bot = Bot.load(args.files)
        print("Sources:", ", ".join(bot.sources), file=sys.stderr)
        if args.ask:
            print(bot.ask(args.ask[0]) or _NO_MATCH, flush=True)
        else:
            _chat(bot)
    except BotError as exc:
        parser.exit(2, f"maple-bot: {exc}\n")
    except UnicodeDecodeError:
        parser.exit(2, "maple-bot: Enter questions in UTF-8.\n")
    except OSError:
        parser.exit(2, "maple-bot: Check file access and terminal connections.\n")
    except KeyboardInterrupt:
        parser.exit(2, "\nmaple-bot: Interrupted.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
