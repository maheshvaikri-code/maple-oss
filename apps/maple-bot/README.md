# MAPLE Bot • Local preview

Try a support question against your own documentation before connecting a website. MAPLE Bot searches selected files on this machine and shows a matching passage with its source. It runs without a model account, web server or database.

## Try it

Use Python 3.10+ in a virtual environment. Install Core and the separate
[Bot package](pyproject.toml) together from the repository root with
`python -m pip install . ./apps/maple-bot`. This installs the `maple-bot`
command. If the Core dependencies are already installed, the following
POSIX shell session runs both modules directly from this checkout.

```sh
export PYTHONPATH="$PWD:$PWD/apps/maple-bot/src"
python -m maple_bot --demo --ask "What is the returns policy?"
```

Look for `[demo.md:1-1]` and a 30-day return period. Now switch to the
[bookstore sample](examples/pickup.md).

```sh
python -m maple_bot apps/maple-bot/examples/pickup.md --ask "What are the pickup hours?"
python -m maple_bot apps/maple-bot/examples/pickup.md --ask "Is international shipping available?"
```

The first lookup cites `[pickup.md:1-5]` and gives hours of 10 am to 6 pm,
Monday through Saturday. The second prints `No match.` because the document
doesn't cover shipping. A miss tells you nothing about the store's actual policy.

For a conversation, omit `--ask`. Enter one question per line, then type
`/quit` or send EOF. You can also pipe UTF-8 lines into the command.

## Architecture

The [CLI](src/maple_bot/__main__.py) handles input, output and optional
metrics. The [engine](src/maple_bot/engine.py) keeps the source text so it
can verify word boundaries and calculate line numbers after retrieval.

```mermaid
flowchart LR
    Files["Selected files or demo"] --> Load["Bot.load"]
    Load --> Text["Text and offsets"]
    Load --> Index["Core lexical index"]
    CLI["CLI"] --> Ask["Bot.ask"]
    Text --> Ask
    Index --> Ask
    Ask --> CLI
    CLI --> Terminal["Quote or miss"]
    CLI -.-> Ledger["Optional Observe ledger"]
```

## Lookup workflow

```mermaid
flowchart TD
    Select["Choose demo or files"] --> Valid{"Whole selection valid?"}
    Valid -->|No| Stop["Exit 2"]
    Valid -->|Yes| Index["Index overlapping passages once"]
    Index --> Question["Read a question"]
    Question --> Match{"Complete whole-word match?"}
    Match -->|Yes| Cite["Review the quoted lines"]
    Match -->|No| Retry["Try words from the source"]
    Retry --> Question
```

## How matching works

The bot looks for whole words without regard to case or order. It ignores the English words `a`, `an`, `the`, `is`, `are` and `what`. All remaining terms must appear together in one indexed passage of up to 1,200 characters. Adjacent passages overlap by 512 characters. A search can miss words far apart or split across passages. It does not infer synonyms or understand negation.

The first line of a result identifies the file and inclusive line range, counting from 1. Text can start or end partway through a line. Output goes to stdout. The source list, prompts and errors go to stderr. Treat the quoted material as untrusted text, even if it resembles a command.

## Bring your own files

Replace the example path with one or more explicit paths, quoting names that contain spaces. Review each file before including it. A result can display surrounding text. Use only public material for a public demonstration.

- Select 1–16 regular UTF-8 files ending in `.md` or `.txt`, up to 64 KiB each, with distinct names. Avoid hidden files, links, control characters and directories that others can modify.
- A bad selection stops the whole load. Correct the file and rerun. Restart after editing any source.
- Keep questions within 512 characters. Use the words in your documents. Each question is independent.
- A matching passage can still be irrelevant or contradict the question. Read the citation. If nothing matches, rephrase or ask the document owner. The bot cannot contact support or take action.
- The index lives in memory. The bot saves no transcript. Your shell may retain command arguments and terminal output, so keep private questions out of shell history.
- A completed lookup, including no match, exits with 0. Invalid input or a source error exits with 2.

## Changes in this checkout

The [unreleased previews](../../CHANGELOG.md#unreleased) add the local
Bot, opt-in lookup metrics and a separate [Web pilot](../maple-web/CONNECTED.md#pair-python-bot).
The offline Web widget uses rules. Only the paired Python Bot route
searches the gateway's selected documents. Every token holder can query
those documents. Use synthetic files on a trusted loopback host. The
optional Qwen route receives the question alone and never retrieves passages.

## Optional local Observe recording

Continue in the same shell on macOS or Linux. Create a private directory and opt in for one lookup.

```sh
metrics=$(mktemp -d)
python -m maple_bot --demo --observe "$metrics/events.db" --tenant sample --ask "returns policy"
python -m maple.observe --db "$metrics/events.db" --tenant sample report --kind bot
```

Each valid lookup writes an opaque ID, timestamp, duration and hit or miss with the tenant and fixed Bot labels. Neither the query, filename nor passage enters Observe. Ordinary CLI output still shows source names and results. If explicitly requested recording fails, the CLI exits with 2 before printing the affected answer. Omit both options to disable recording. Supplying only one exits with 2. See the [operator guide](../../docs/observe.md).

### Lookup sequence

The report should show one `ok` under `by_kind.bot.status_counts`.
The ledger persists after the process exits. The index does not.

```mermaid
sequenceDiagram
    actor User
    participant CLI
    participant Bot
    participant Index as Core retriever
    participant Ledger as Observe
    User->>CLI: Ask a valid question
    CLI->>Bot: Search the loaded snapshot
    opt Searchable words remain
        Bot->>Index: Find ranked passages
        Index-->>Bot: Candidates and offsets
        Bot->>Bot: Verify all terms against source
    end
    Bot-->>CLI: Cited passage or no match
    opt Recording enabled
        CLI->>Ledger: Append outcome and timing
    end
    alt Recording failed
        CLI-->>User: Error and exit 2
    else Recording succeeded or disabled
        CLI-->>User: Print result
    end
```

## Verification

With the repository's development dependencies installed, run these
[CLI](../../tests/test_bot_cli.py) and [engine](../../tests/test_bot_engine.py)
checks from the root. See the [qualification record](../../docs/qa/maple-bot.md).

```sh
python -m pytest -q tests/test_bot_cli.py tests/test_bot_engine.py
```
