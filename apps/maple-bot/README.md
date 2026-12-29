# MAPLE Bot • Local preview

[MAPLE home](../../README.md) · [Lookup workflow](#lookup-workflow) · [Observe](#optional-local-observe-recording) · [Changes](#changes-in-this-checkout)

Use MAPLE Bot to check whether your support documents answer a question.
It quotes one passage with a filename and line numbers. You can inspect
the source before sharing an answer. The default search runs in memory
without a model, server, database or account.

## Try it

Start in the repository root with Python 3.10+ and a virtual environment.
For a fresh setup, install Core and the [Bot package](pyproject.toml)
together with `python -m pip install . ./apps/maple-bot`. This also adds
the `maple-bot` command. If you already have the [Core dependencies](../../README.md#installation),
you can run directly from source. Use the same POSIX shell for all steps.

```sh
export PYTHONPATH="$PWD:$PWD/apps/maple-bot/src"
python -m maple_bot --demo --ask "What is the returns policy?"
```

The terminal lists `Sources: demo.md` on stderr. The answer on stdout is

```text
[demo.md:1-1]
Returns policy: You can return unused items within 30 days.
```

Now load the [bookstore sample](examples/pickup.md) once and ask two independent questions.

```sh
printf '%s\n' 'What are the pickup hours?' 'Is international shipping available?' | python -m maple_bot apps/maple-bot/examples/pickup.md
```

The first answer cites `[pickup.md:1-5]` and gives hours of 10 am to 6 pm,
Monday through Saturday. The second starts with `No match.` The sample
says nothing about shipping. You still need to ask the store.

## Bring your own files

1. Replace `--demo` with 1–16 explicit paths to regular, visible `.md` or
   `.txt` files. Quote paths containing spaces. Use trusted directories
   and review every file first. A quote may include surrounding text.
2. Choose nonempty UTF-8 files up to 64 KiB each. Avoid symbolic links
   and control characters. Filenames must be distinct even across
   directories and after case folding and Unicode normalization.
3. Supply `--ask` once or omit it for interactive or piped input. Enter
   one nonblank question per line, up to 512 printable characters.
   Finish with `/quit` on its own line or EOF. Restart to pick up file edits.

| What you see | What to do |
|---|---|
| A citation and text | Read the quoted lines in context. Treat any commands in them as untrusted text. |
| `No match.` | Try fewer terms from the source. Both hits and misses exit with 0 on normal completion. |
| An error on stderr and exit 2 | Check the arguments, text and permissions. One invalid file stops the entire load. An invalid question ends the session. |

The CLI saves no transcript. Prompts and filenames appear on stderr,
and shell history may retain command arguments. Use synthetic material
for demonstrations. The bot cannot contact support or take action.

## How matching works

Try `pickup hours` and `collection times` against the same sample.
The first finds the hours. The second misses because the search uses
whole words and has no synonym expansion.

- Case and word order do not matter. The search drops `a`, `an`, `the`,
  `is`, `are` and `what`. A question with no remaining words gives a miss.
- All remaining words must occur in one indexed passage. Windows span up
  to 1,200 characters and overlap by 512. Widely separated terms can miss.
- The first complete match in ranked order wins. Citations count lines
  from 1 and include both endpoints. Quotes can start or end mid-line.
  Check for negation yourself. A matching passage may contradict the question.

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

## Lookup sequence

Each question uses the same snapshot. When recording is enabled, the
CLI writes the outcome before printing the answer.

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

## Optional local Observe recording

Continue in the same shell on macOS or Linux. Create a private directory and opt in for one lookup.

```sh
metrics=$(mktemp -d)
python -m maple_bot --demo --observe "$metrics/events.db" --tenant sample --ask "returns policy"
python -m maple.observe --db "$metrics/events.db" --tenant sample report --kind bot
```

Each valid lookup writes an opaque ID, timestamp, duration and hit or miss with the tenant and fixed Bot labels. Neither the query, filename nor passage enters Observe. Ordinary CLI output still shows source names and results. If explicitly requested recording fails, the CLI exits with 2 before printing the affected answer. Omit both options to disable recording. Supplying only one exits with 2. See the [operator guide](../../docs/observe.md).

The report should show one `ok` under `by_kind.bot.status_counts`.
The ledger persists after the process exits. The index does not.

## Changes in this checkout

The [unreleased previews](../../CHANGELOG.md#unreleased) add line citations
to local lookup, optional metrics and a separate [Web pilot](../maple-web/CONNECTED.md#pair-python-bot).
Use the CLI to check a document before making it searchable in the pilot.
The offline Web widget uses rules. Only the paired Python Bot route
searches the gateway's selected documents. Every token holder can query
those documents. Use synthetic files on a trusted loopback host. The
optional Qwen route receives the question alone and never retrieves passages.

## Verification

With the repository's development dependencies installed, run these
[CLI](../../tests/test_bot_cli.py) and [engine](../../tests/test_bot_engine.py)
checks from the root. See the [qualification record](../../docs/qa/maple-bot.md).

```sh
python -m pytest -q tests/test_bot_cli.py tests/test_bot_engine.py
```
