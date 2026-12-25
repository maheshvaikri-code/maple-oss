# MAPLE Bot • Local preview

Try a support question against your own documentation before connecting a website. MAPLE Bot searches selected files on this machine and shows a matching passage with its source. It runs without a model account, web server or database.

## Try it

From the repository root, use Python 3.10 or newer in a virtual environment. Install both packages from this checkout.

```sh
python -m pip install . ./apps/maple-bot
maple-bot --demo --ask "What is the returns policy?"
```

Next, try the sample bookstore. Ask about a service the document covers, then one it leaves out.

```sh
maple-bot apps/maple-bot/examples/pickup.md --ask "What are the pickup hours?"
maple-bot apps/maple-bot/examples/pickup.md --ask "Is international shipping available?"
```

For a conversation, leave out `--ask`. Enter one question per line, then type `/quit` or send EOF. If the command is outside your PATH, use `python -m maple_bot` in the same environment.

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

This preview is a local CLI. Website embedding and authenticated system access are future work.

## Optional local Observe recording

With Core and Bot installed from the Observe checkout on macOS or Linux, create a private directory and opt in for a session.

```sh
mkdir -m 700 bot-metrics
maple-bot --demo --observe bot-metrics/events.db --tenant sample --ask "returns policy"
maple-observe --db bot-metrics/events.db --tenant sample report --kind bot
```

Each valid lookup writes an opaque ID, timestamp, duration and hit or miss with the tenant and fixed Bot labels. Neither the query, filename nor passage enters Observe. Ordinary CLI output still shows source names and results. If explicitly requested recording fails, the CLI exits with 2 before printing the affected answer. Without both options, recording is off. See the [operator guide](../../docs/observe.md).
