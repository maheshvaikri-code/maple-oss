# MAPLE Web connected pilot

Use synthetic data in a dedicated browser profile on a trusted machine. One local operator holds a short-lived token. Anyone with the token and local access can use all enabled actions. This pilot has no tenant isolation. Never expose the gateway to a network, forward its port or run untrusted scripts on its origin.

## Pair Python Bot

Use Node 22+ and a Python 3.11+ environment with the repository's dependencies. From the repository root run the following in a POSIX shell.

```sh
cd apps/maple-web
npm ci --ignore-scripts
npm run build
export PYTHONPATH="$PWD:$PWD/../..:$PWD/../maple-bot/src"
pair_dir=$(mktemp -d)
echo "$pair_dir/token"
python3 pilot.py serve --pair-file "$pair_dir/token"
```

Open the printed loopback URL (normally http://127.0.0.1:4174/). Check for **Gateway enabled**. In **MAPLE Bot**, choose **Python Bot**. Open the private token file locally and paste only its contents into the session field. Keep it out of screenshots, logs, questions and URLs. Ask “returns policy” to find the 30-day demo policy. Use `--documents ./policy.md` at startup to replace the demo with approved local text. Every paired user can query these files. Never select confidential documents.

The gateway accepts exact-origin JSON requests with a bearer token for 15 minutes. Restart to pair again. Stop with Ctrl+C to remove the token file. After abnormal termination discard the stale file and use a fresh private directory. Each request is limited to 16 KiB, with four simultaneous dispatches and 60 authenticated calls per minute. The guide sends nothing. The other routes send the question you entered. The selectors show optional actions even when disabled. An unavailable route fails without switching providers.

## Optional inference

Start a trusted local Ollama server with an already installed `qwen3:8b` model on 127.0.0.1 port 11434. Add `--ollama` to the serve command and choose **Local Qwen** explicitly. The gateway uses the [Ollama chat endpoint](https://docs.ollama.com/api/chat). One request runs at a time. Only the question is sent, with no document context, tools or conversation history. Treat model output as unverified text. There is no model installer or cloud fallback. Use a trusted local service with cloud features disabled. Browser cancellation stops waiting and may leave server work running.

## Optional durable comparison

Use an isolated Core PostgreSQL database with the Core durable extra installed. Configure the Core database environment separately for the owner, submitter and worker. Use the [Core database settings](../../maple/durable/db.py) including `MAPLE_PG_USER`, `MAPLE_PG_DATABASE` and a private `MAPLE_PG_SOCKET` or authenticated TLS connection. For a new disposable installation with two existing separate login roles, run once as the database owner from this directory.

```python
from maple.durable import Database
from delegation import WORKFLOW, VERSION, plan

db = Database.from_env()
db.install()
db.define("webtrial", WORKFLOW, VERSION, plan())
db.grant("websender", "webtrial", "submitter")
db.grant("webprocessor", "webtrial", "worker", f"{WORKFLOW}@{VERSION}")
```

1. Run the gateway under the submitter login with `--workspace webtrial`. Never give the gateway owner credentials.
2. Run a comparison. Read and check the consent box, then choose **Send comparison**. The gateway receives a run ID, budget, deadline and ordered prices, days and approval flags. Supplier names stay local. Core stores the submitted data under its database retention policy. Even unnamed amounts can be sensitive.
3. Copy the receipt before leaving. Resending the same completed run under the same identity returns that receipt. Running the browser comparison again creates a new ID. If the response is lost, resend before editing or closing.
4. In a separate shell with the worker login and the same Python paths run `python3 pilot.py worker --workspace webtrial --agent-id webworker`. Each invocation handles at most one task. Only the fixed pure comparison runs. It performs no purchase or approval.
5. Reopen the gateway, pair, paste the receipt and select **Check status**. The offer number refers to the original submission order. The UI has no persistent receipt history. Closing the page or stopping the gateway does not erase Core records.

## Verify and roll back

From this directory with the environment above, run `python3 -m unittest discover -s tests`, `npm test`, `npm run browser` and `npm run connected`. Set PYTHON to your interpreter if needed. Use Google Chrome. To test the extension with Playwright's Chromium installed, start the offline demo on 4173, run `npm run extension` then `node tests/extension.mjs` in another terminal. The test uses an isolated profile.

Only against an empty disposable test database, set `MAPLE_TEST_WEB_PG=1` for the Python suite with the owner login. For the connected test, switch to a dedicated submitter and set `MAPLE_WEB_WORKSPACE=webtrial` and `MAPLE_WEB_WORKER=webprocessor` using a private test socket where both logins work. The test changes only the login name for the worker subprocess. Set `MAPLE_TEST_OLLAMA=1` to query the local model. Tests submit synthetic data.

Stop the gateway, worker and any test-only model service, unload the extension, clear the test profile and follow the database owner's disposal procedure. The original offline page needs none of these services.
